"""Supabase email/password authentication for the internal Zippto dashboard."""

from __future__ import annotations

import os
from typing import Any

import streamlit as st


def _get_setting(name: str) -> str:
    """Read a Supabase setting from environment or Streamlit secrets."""
    value = os.getenv(name, "").strip()
    if value:
        return value

    secret_key = "supabase_url" if name == "SUPABASE_URL" else "supabase_anon_key"
    try:
        return str(st.secrets.get(secret_key, "")).strip()
    except Exception:
        return ""


def get_supabase_config() -> tuple[str, str] | None:
    """Return the public project URL and anon key only when both are configured."""
    url = _get_setting("SUPABASE_URL")
    anon_key = _get_setting("SUPABASE_ANON_KEY")
    return (url, anon_key) if url and anon_key else None


def _authentication_bypass_enabled() -> bool:
    """Allow a test-only bypass; development and production always require auth."""
    return (
        os.getenv("ZIPPTO_AUTH_DISABLED", "").lower() == "true"
        and os.getenv("ZIPPTO_ENV", "").lower() == "test"
    )


def _new_supabase_client(url: str, anon_key: str) -> Any:
    """Create a per-session client so auth tokens cannot leak between users."""
    try:
        from supabase import create_client
    except ImportError as exc:
        raise RuntimeError("The Supabase client is missing. Install the project requirements.") from exc
    return create_client(url, anon_key)


def _restore_session(client: Any) -> Any | None:
    """Restore this browser session's Supabase tokens and return the verified user."""
    access_token = st.session_state.get("supabase_access_token")
    refresh_token = st.session_state.get("supabase_refresh_token")
    if not access_token or not refresh_token:
        return None

    try:
        client.auth.set_session(access_token, refresh_token)
        auth_user = client.auth.get_user()
        user = getattr(auth_user, "user", None)
        session = client.auth.get_session()
        current_session = getattr(session, "session", None)
        if user is None or current_session is None:
            return None
        st.session_state["supabase_access_token"] = current_session.access_token
        st.session_state["supabase_refresh_token"] = current_session.refresh_token
        return user
    except Exception:
        st.session_state.pop("supabase_access_token", None)
        st.session_state.pop("supabase_refresh_token", None)
        st.session_state.pop("supabase_user_email", None)
        st.session_state.pop("supabase_user_id", None)
        return None


def _save_session(session: Any, user: Any) -> None:
    """Keep the current user's short-lived tokens in their Streamlit session only."""
    st.session_state["supabase_access_token"] = session.access_token
    st.session_state["supabase_refresh_token"] = session.refresh_token
    st.session_state["supabase_user_email"] = user.email
    st.session_state["supabase_user_id"] = str(user.id)


def render_auth_gate() -> bool:
    """Render sign-in/sign-up and stop access until Supabase verifies the user."""
    if _authentication_bypass_enabled():
        st.session_state["supabase_user_email"] = "test-user@local.invalid"
        st.session_state["supabase_user_id"] = "test-user"
        return True

    config = get_supabase_config()
    if config is None:
        st.title("Sign in to Zippto Night Owl")
        st.error("Authentication is required, but Supabase is not configured. Follow the setup steps in README.md.")
        st.info("Create a Supabase project, then configure its project URL and anon key in Streamlit secrets. Do not put keys in source code or commit them.")
        st.stop()
        return False

    try:
        client = _new_supabase_client(*config)
    except RuntimeError as exc:
        st.error(str(exc))
        st.stop()
        return False

    user = _restore_session(client)
    if user is not None:
        st.session_state["supabase_user_email"] = user.email or ""
        st.session_state["supabase_user_id"] = str(user.id)
        st.sidebar.caption(f"Signed in · {user.email}")
        if st.sidebar.button("Sign out", use_container_width=True):
            try:
                client.auth.sign_out()
            finally:
                for key in (
                    "supabase_access_token",
                    "supabase_refresh_token",
                    "supabase_user_email",
                    "supabase_user_id",
                ):
                    st.session_state.pop(key, None)
                st.rerun()
        return True

    st.title("Sign in to Zippto Night Owl")
    sign_in_tab, sign_up_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("zippto_signin"):
            email = st.text_input("Work email", autocomplete="email")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            try:
                result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
                if result.session is None or result.user is None:
                    st.error("Sign-in was not completed. Check your credentials and email confirmation.")
                else:
                    _save_session(result.session, result.user)
                    st.rerun()
            except Exception:
                st.error("Sign-in failed. Check your email, password, and email-confirmation status.")

    with sign_up_tab:
        with st.form("zippto_signup"):
            new_email = st.text_input("Work email", key="signup_email", autocomplete="email")
            new_password = st.text_input("Password", key="signup_password", type="password", autocomplete="new-password")
            confirm_password = st.text_input("Confirm password", type="password", autocomplete="new-password")
            signup_submitted = st.form_submit_button("Create account", use_container_width=True)
        if signup_submitted:
            if not new_email.strip() or not new_password:
                st.error("Enter an email address and password.")
            elif len(new_password) < 12:
                st.error("Use a password with at least 12 characters.")
            elif new_password != confirm_password:
                st.error("The passwords do not match.")
            else:
                try:
                    result = client.auth.sign_up({"email": new_email.strip(), "password": new_password})
                    if result.session is not None and result.user is not None:
                        _save_session(result.session, result.user)
                        st.rerun()
                    st.success("Registration submitted. Check your email to confirm the account, then sign in.")
                except Exception:
                    st.error("Sign-up could not be completed. Check the email and Supabase Auth settings.")

    st.caption("Accounts are verified by Supabase Auth. Passwords are never stored by this dashboard.")
    return False
