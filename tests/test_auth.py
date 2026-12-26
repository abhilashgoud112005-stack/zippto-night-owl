"""Security checks for fail-closed Supabase authentication configuration."""

from __future__ import annotations

from app.components.auth import _authentication_bypass_enabled, get_supabase_config
from streamlit.testing.v1 import AppTest
from src.config import PROJECT_ROOT


def test_supabase_config_reads_environment_without_exposing_values(monkeypatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    assert get_supabase_config() == ("https://example.supabase.co", "public-test-key")


def test_missing_supabase_config_is_not_an_auth_bypass(monkeypatch) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("ZIPPTO_AUTH_DISABLED", raising=False)
    assert get_supabase_config() is None
    assert not _authentication_bypass_enabled()


def test_test_bypass_is_never_available_in_production(monkeypatch) -> None:
    monkeypatch.setenv("ZIPPTO_AUTH_DISABLED", "true")
    monkeypatch.setenv("ZIPPTO_ENV", "production")
    assert not _authentication_bypass_enabled()


def test_test_bypass_is_disabled_in_development(monkeypatch) -> None:
    monkeypatch.setenv("ZIPPTO_AUTH_DISABLED", "true")
    monkeypatch.setenv("ZIPPTO_ENV", "development")
    assert not _authentication_bypass_enabled()


def test_test_bypass_requires_explicit_nonproduction_flag(monkeypatch) -> None:
    monkeypatch.setenv("ZIPPTO_AUTH_DISABLED", "true")
    monkeypatch.setenv("ZIPPTO_ENV", "test")
    assert _authentication_bypass_enabled()


def test_dashboard_requires_supabase_before_showing_metrics(monkeypatch) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("ZIPPTO_AUTH_DISABLED", raising=False)
    monkeypatch.delenv("ZIPPTO_ENV", raising=False)

    app = AppTest.from_file(PROJECT_ROOT / "app" / "main.py", default_timeout=20).run()
    assert not app.exception
    assert any("Sign in to Zippto Night Owl" in item.value for item in app.title)
    assert not app.radio
