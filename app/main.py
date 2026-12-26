"""Main Streamlit entry point for Zippto Analytics | Night Owl BI Dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is importable on Streamlit Community Cloud and local runs
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.components.filters import render_global_filters
from app.components.auth import render_auth_gate
from app.components.data_loader import PUBLIC, DATABASE_PATH, load_output_csv, setting
from app.components.snapshot import install
from app.components.theme import apply_enterprise_theme
from app.pages import (
    p1_executive_overview,
    p2_profitability,
    p4_customer_behaviour,
    p5_experiment_analysis,
    p5_forecast_and_ask,
    p8_data_quality,
)

st.set_page_config(
    page_title="Zippto Analytics | Night Owl",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_enterprise_theme()

st.sidebar.markdown(
    "<div class='brand-wordmark'>zippto.</div><div class='brand-caption'>NIGHT OWL</div>",
    unsafe_allow_html=True,
)

if not PUBLIC and not render_auth_gate():
    st.stop()

PAGE_MAP = {
    "Executive Overview": p1_executive_overview,
    "Profitability": p2_profitability,
    "Customer Insights": p4_customer_behaviour,
    "Experiment Analysis": p5_experiment_analysis,
    "Forecast & Ask the Data": p5_forecast_and_ask,
    "Data Quality and Methodology": p8_data_quality,
}

selected_page = st.sidebar.radio("Navigation", options=list(PAGE_MAP.keys()))
if PUBLIC and not DATABASE_PATH.is_file() and setting("ZIPPTO_SNAPSHOT_URL"):
    try:
        install(DATABASE_PATH, setting("ZIPPTO_SNAPSHOT_URL"), setting("ZIPPTO_SNAPSHOT_SHA256"))
    except Exception:
        st.error("The private data snapshot could not be verified. Contact the dashboard owner.")
        st.stop()
if not DATABASE_PATH.is_file():
    st.error("Missing analytics database. Restore the authorized inputs and run python run_pipeline.py.")
    st.stop()

PAGE_SUBTITLES = {
    "Executive Overview": "Night delivery performance",
    "Profitability": "Revenue, variable costs, fixed store costs, and break-even analysis",
    "Customer Insights": "Repeat ordering, frequency, refunds, and daytime behaviour",
    "Experiment Analysis": "Free-delivery offer vs control · full 42,000-user intention-to-treat analysis",
    "Forecast & Ask the Data": "Demand projection, validation, and verified metric questions",
    "Data Quality and Methodology": "Cleaning audit, source reconciliation, and analytical definitions",
}
display_title = "Business overview" if selected_page == "Executive Overview" else selected_page
st.markdown(f"### {display_title}")
st.caption(PAGE_SUBTITLES[selected_page])
filter_state = render_global_filters()
st.caption(f"Active selection · {filter_state.period_label}")

PAGE_MAP[selected_page].render(filter_state)

with st.sidebar.expander("Report, CFO memo and SQL"):
    st.caption("These files cover the full study, regardless of the filters above.")
    for name, label in (("final_report", "Full report"), ("cfo_memo", "One-page CFO memo")):
        pdf = ROOT_DIR / "reports" / (name + ".pdf")
        html = pdf.with_suffix(".html")
        if pdf.is_file() and (not html.exists() or pdf.stat().st_mtime >= html.stat().st_mtime):
            st.download_button(label, pdf.read_bytes(), pdf.name, "application/pdf")
        elif html.is_file():
            st.download_button(label, html.read_bytes(), html.name, "text/html")
    answers = ROOT_DIR / "data/outputs/business_answers.csv"
    if PUBLIC:
        st.download_button("12 answers with SQL", load_output_csv(answers.name).to_csv(index=False), answers.name, "text/csv")
    elif answers.is_file():
        st.download_button("12 answers with SQL", answers.read_bytes(), answers.name, "text/csv")
