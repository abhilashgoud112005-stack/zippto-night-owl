"""Enterprise visual theme, typography, KPI cards, and layout helpers for Zippto Analytics."""

from __future__ import annotations

import streamlit as st

NAVY = "#142338"
BG = "#F5F7FA"
SURFACE = "#FFFFFF"
TEAL = "#087F8C"
TEXT = "#172334"
MUTED = "#64748B"
POSITIVE = "#16845B"
NEGATIVE = "#C94A4A"
BORDER = "#E2E8F0"


def apply_enterprise_theme() -> None:
    """Inject clean corporate CSS styling for Zippto Analytics | Night Owl."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {TEXT};
        }}
        .stApp {{
            background-color: {BG};
        }}
        [data-testid="stMainBlockContainer"] {{
            max-width: 1440px;
            padding-top: 1.35rem;
            padding-bottom: 2rem;
        }}
        h1, h2, h3 {{
            color: {NAVY};
            letter-spacing: -0.025em;
        }}
        h3 {{ margin-bottom: 0.1rem; }}
        section[data-testid="stSidebar"] {{
            background-color: {NAVY};
            color: #F8FAFC;
        }}
        section[data-testid="stSidebar"] > div {{
            padding-top: 1.3rem;
        }}
        section[data-testid="stSidebar"] * {{
            color: #F8FAFC;
        }}
        .brand-wordmark {{
            color: #FFFFFF;
            font-size: 1.55rem;
            font-weight: 750;
            letter-spacing: -0.06em;
            line-height: 1.1;
        }}
        .brand-caption {{
            color: #AEBFD0;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.1em;
            margin: 0.35rem 0 1.2rem;
        }}
        .filter-label {{
            color: {MUTED};
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            margin: 0.15rem 0 0.25rem;
        }}
        .reset-spacer {{ height: 1.75rem; }}
        div[data-testid="stRadio"] label {{
            border-radius: 6px;
            padding: 0.12rem 0.15rem;
        }}
        div[data-testid="stRadio"] label:hover {{
            background: rgba(255,255,255,0.08);
        }}
        div[data-baseweb="select"] > div {{
            border-color: {BORDER};
            border-radius: 7px;
            min-height: 2.45rem;
        }}
        div[data-testid="stSlider"] {{
            padding: 0 0.4rem;
        }}
        section[data-testid="stSidebar"] div[data-testid="stRadio"] [aria-checked="true"] {{
            background: #29455D;
        }}
        section[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] *,
        section[data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] * {{
            color: {TEXT};
        }}
        section[data-testid="stSidebar"] button {{
            background-color: {TEAL};
            color: #FFFFFF !important;
            border: none;
        }}
        .kpi-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 9px;
            padding: 13px 15px;
            margin-bottom: 8px;
            min-height: 92px;
            box-shadow: 0 1px 2px rgba(20,35,56,0.025);
        }}
        .kpi-label {{
            font-size: 0.82rem;
            font-weight: 600;
            color: {MUTED};
            letter-spacing: 0;
            margin-bottom: 4px;
        }}
        .kpi-value {{
            font-size: 1.4rem;
            font-weight: 700;
            color: {TEXT};
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            color: {MUTED};
            margin-top: 4px;
        }}
        .kpi-pos {{ color: {POSITIVE}; font-weight: 600; }}
        .kpi-neg {{ color: {NEGATIVE}; font-weight: 600; }}
        .banner-bar {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-left: 4px solid {TEAL};
            border-radius: 6px;
            padding: 10px 14px;
            margin-bottom: 16px;
            font-size: 0.88rem;
            color: {TEXT};
        }}
        .section-title {{
            font-size: 1.05rem;
            font-weight: 600;
            color: {NAVY};
            margin-top: 6px;
            margin-bottom: 7px;
        }}
        div[data-testid="stPlotlyChart"] {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 9px;
            padding: 4px 8px;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid {BORDER};
            border-radius: 8px;
            overflow: hidden;
        }}
        @media (max-width: 800px) {{
            [data-testid="stMainBlockContainer"] {{ padding: 1rem 0.8rem; }}
            .kpi-value {{ font-size: 1.2rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    tone: str = "neutral",
) -> None:
    """Render a uniform KPI card with optional positive/negative semantic tone."""
    tone_cls = ""
    if tone == "positive":
        tone_cls = "kpi-pos"
    elif tone == "negative":
        tone_cls = "kpi-neg"

    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value {tone_cls}">{value}</div>
            <div class="kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, period_text: str) -> None:
    """Render consistent page title and active reporting period banner."""
    st.markdown(f"### {title}")
    st.caption(subtitle)
    st.markdown(
        f'<div class="banner-bar"><strong>Active Reporting Period:</strong> {period_text}</div>',
        unsafe_allow_html=True,
    )
