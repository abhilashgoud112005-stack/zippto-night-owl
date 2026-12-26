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
def report_view(page):
    """Use the published aggregate results while private storage is unavailable."""
    import pandas as pd
    from src.metrics import format_inr

    report = ROOT_DIR / "reports"
    lines = (report / "final_report.md").read_text(encoding="utf8").splitlines()
    tables = {}
    for i, line in enumerate(lines):
        if not line.startswith("| ---"):
            continue
        columns = [x.strip() for x in lines[i-1].strip("|").split("|")]
        rows = []
        for record in lines[i+1:]:
            if not record.startswith("|"):
                break
            rows.append([x.strip() for x in record.strip("|").split("|")])
        frame = pd.DataFrame(rows, columns=columns)
        for key in columns:
            converted = pd.to_numeric(frame[key], errors="coerce")
            if converted.notna().all():
                frame[key] = converted
        tables[columns[0], columns[1]] = frame

    def table(first):
        return next(df for (key, _), df in tables.items() if key == first)

    def show(df):
        st.dataframe(df.rename(columns=lambda x: x.replace("_", " ").capitalize()),
                     hide_index=True, width="stretch")

    for label, name in [("Business report", "final_report.pdf"), ("CFO memo", "cfo_memo.pdf")]:
        st.sidebar.download_button(label, (report / name).read_bytes(), name, "application/pdf")
    st.header(page)
    st.caption("Published results · 28 Sep – 22 Nov 2026 IST · Filters apply to individual tables. Combined order-level filters require the private database.")
    answers = table("question_number")
    segments = table("segment_type")
    if page == "Executive Overview":
        windows = segments[segments.segment_type != "hour_band"].set_index("segment_value")
        selected = st.selectbox("Delivery window", windows.index.tolist(), index=len(windows)-1)
        row = windows.loc[selected]
        for column, label, value in zip(st.columns(3), ["Delivered orders", "Gross GMV", "Contribution / order"],
                [f"{int(row.delivered_orders):,}", format_inr(row.gross_gmv_inr,0), format_inr(row.cm_per_order_inr)]):
            column.metric(label, value)
        st.subheader("Contribution per delivery by hour band (₹)")
        bands = segments[segments.segment_type == "hour_band"]
        st.bar_chart(bands, x="segment_value", y="cm_per_order_inr", horizontal=True, color="#087F8C")
        st.subheader("12 business questions")
        show(answers[["business_question","computed_answer"]])
    elif page == "Profitability":
        st.subheader("Night contribution per order by city (₹)")
        cities = tables["city","delivered_orders"]
        st.bar_chart(cities, x="city", y="cm_per_order_inr", color="#087F8C")
        city = st.selectbox("Explore stores in", sorted(cities.city.unique()))
        stores = table("store_id")
        show(stores[stores.city == city])
        band = st.selectbox("Hourly economics", segments.segment_value.tolist())
        show(segments[segments.segment_value == band])
    elif page == "Customer Insights":
        show(answers[answers.question_number.isin(["Q04","Q05","Q08","Q09"])][["business_question","computed_answer"]])
        st.subheader("Daytime orders before and after launch")
        cohort = table("cohort")
        st.bar_chart(cohort, x="cohort", y=["pre_day_orders_per_user","post_day_orders_per_user"], stack=False)
        show(cohort)
        show(table("comparison"))
    elif page == "Experiment Analysis":
        weekly = tables["week","free_delivery_assigned"]
        arm = st.selectbox("Experiment group", ["Both", "free_delivery", "control"])
        groups = ["free_delivery","control"] if arm == "Both" else [arm]
        lo, hi = st.slider("Weeks", int(weekly.week.min()), int(weekly.week.max()),
                          (int(weekly.week.min()),int(weekly.week.max())))
        subset = weekly[weekly.week.between(lo,hi)]
        st.line_chart(subset, x="week", y=[g+"_orders_per_user" for g in groups])
        show(subset)
        st.subheader("Full experiment · 95% intervals and significance")
        show(table("metric"))
        show(table("check_name"))
    elif page == "Forecast & Ask the Data":
        st.subheader("Four-week forecast at the end of the study")
        show(tables["week","week_start"])
        show(table("model"))
        st.subheader("Ask the Data")
        query = st.text_input("Search the verified questions", placeholder="Try margin, refunds or repeat")
        matches = answers[answers.business_question.str.contains(query, case=False, regex=False)]
        for item in matches.itertuples():
            with st.expander(item.business_question, expanded=len(matches)==1):
                st.write(item.computed_answer)
                st.code((ROOT_DIR / "sql/business_questions" / Path(item.sql_file).name).read_text(encoding="utf8"), language="sql")
        if matches.empty:
            st.info("Try a single keyword or clear the search to see every question.")
    else:
        st.caption("Audit scope includes all 16 weeks.")
        for key in ("dataset", "issue_id", "step"):
            show(table(key))


if PUBLIC and not DATABASE_PATH.is_file():
    report_view(selected_page)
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
