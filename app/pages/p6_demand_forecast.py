"""Page 6 — Demand Forecast."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.data_loader import load_output_csv
from app.components.filters import FilterState
from app.components.theme import NAVY, TEAL, render_kpi_card


def render(state: FilterState) -> None:
    hist_df = load_output_csv("night_demand_weekly_history.csv")
    fc_df = load_output_csv("demand_forecast.csv")
    eval_df = load_output_csv("forecast_model_evaluation.csv")

    winner = eval_df.iloc[0]
    total_fc = float(fc_df["forecast_orders"].sum())
    actual_through = pd.to_datetime(hist_df["week_end"]).max().date()
    horizon_end = pd.to_datetime(fc_df["week_end"]).max().date()
    today_ist = pd.Timestamp.now(tz="Asia/Kolkata").date()
    if horizon_end < today_ist:
        st.warning(
            f"This forecast uses data through {actual_through} and covers {fc_df.iloc[0]['week_start']} "
            f"to {horizon_end}. That horizon has passed as of {today_ist}; it is a historical projection, "
            "not a current forward forecast. Refresh the source data before using it for live planning."
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Selected Model", str(winner["model"]), f"3-fold CV RMSE: {winner['cv_rmse_daily']:.2f}/day")
    with c2:
        render_kpi_card("4-Week Forecast Total", f"{total_fc:,.0f} orders", "Weeks 17-20 combined")
    with c3:
        render_kpi_card("Weekly Run-Rate", f"{fc_df.iloc[0]['forecast_orders']:,.1f} / wk", f"95% PI: [{fc_df.iloc[0]['pi_95_low']:,.0f}, {fc_df.iloc[0]['pi_95_high']:,.0f}]")
    with c4:
        render_kpi_card("Final Test RMSE", f"{winner['rmse_daily']:.2f} orders", f"MAE: {winner['mae_daily']:.2f}/day")

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist_df["week"],
            y=hist_df["actual_orders"],
            mode="lines+markers",
            name="Historical Night Orders (Weeks 9-16)",
            line=dict(color=NAVY, width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_df["week"],
            y=fc_df["forecast_orders"],
            mode="lines+markers",
            name=f"Forecast ({winner['model']})",
            line=dict(color=TEAL, width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_df["week"],
            y=fc_df["baseline_ma7_orders"],
            mode="lines+markers",
            name="Baseline (7-Day Moving Avg)",
            line=dict(color="#64748B", dash="dot"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=list(fc_df["week"]) + list(fc_df["week"])[::-1],
            y=list(fc_df["pi_95_high"]) + list(fc_df["pi_95_low"])[::-1],
            fill="toself",
            fillcolor="rgba(8, 127, 140, 0.14)",
            line=dict(color="rgba(255,255,255,0)"),
            name="95% Prediction Interval",
        )
    )
    fig.update_layout(
        title="Weekly Night Order History & 4-Week Forecast with 95% Prediction Interval",
        xaxis_title="Week",
        yaxis_title="Night Delivered Orders",
        template="plotly_white",
        height=390,
    )
    st.plotly_chart(fig, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="section-title">Four-Week Forecast Table</div>', unsafe_allow_html=True)
        st.dataframe(fc_df, hide_index=True, use_container_width=True)
    with col2:
        st.markdown('<div class="section-title">Rolling CV Selection & Final 14-Day Test</div>', unsafe_allow_html=True)
        st.dataframe(eval_df, hide_index=True, use_container_width=True)

    st.info(
        "**Forecasting Limitations:** Only 8 post-launch weeks (56 days) exist in historical data. "
        "Model selection uses rolling chronological validation; the final 14 days are held out for a separate accuracy check. "
        "Structural policy changes (such as discontinuing free delivery or pausing low-volume cities) are outside pure time-series extrapolation."
    )
