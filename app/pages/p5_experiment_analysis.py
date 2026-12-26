"""Page 5 — Experiment Analysis."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.data_loader import load_output_csv
from app.components.filters import FilterState
from app.components.theme import NEGATIVE, NAVY, POSITIVE, TEAL, render_kpi_card
from src.metrics import format_inr


def render(state: FilterState) -> None:
    st.caption(
        "Note: Experiment metrics intentionally use the full unfiltered 42,000-user randomized assignment denominator "
        "(21,098 free_delivery vs 20,902 control) to preserve intention-to-treat validity."
    )

    summary_df = load_output_csv("experiment_summary.csv")
    weekly_df = load_output_csv("experiment_weekly.csv")
    balance_df = load_output_csv("experiment_balance.csv")

    conv = summary_df[summary_df["metric"] == "Night conversion rate (>=1 night order)"].iloc[0]
    ords = summary_df[summary_df["metric"] == "Night orders per assigned user"].iloc[0]
    aov = summary_df[summary_df["metric"] == "Night AOV per delivered order (INR, conditional)"].iloc[0]
    vcm_user = summary_df[summary_df["metric"] == "Night variable CM per assigned user (INR, pre-fixed)"].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night Orders / Assigned User", f"{ords['free_delivery']:.4f} vs {ords['control']:.4f}", f"Lift: +{ords['lift_pct']:.2f}% (p={ords['p_value']:.2e})", tone="positive")
    with c2:
        render_kpi_card("Night Conversion Rate", f"{conv['free_delivery']:.2f}% vs {conv['control']:.2f}%", f"+{conv['abs_diff']:.2f} pp (p={conv['p_value']:.3f})")
    with c3:
        render_kpi_card("Night AOV (Free vs Control)", f"{format_inr(aov['free_delivery'])} vs {format_inr(aov['control'])}", f"Diff: {format_inr(aov['abs_diff'])} (p={aov['p_value']:.3f})")
    with c4:
        render_kpi_card("Variable CM / Assigned User", f"{format_inr(vcm_user['free_delivery'])} vs {format_inr(vcm_user['control'])}", f"{format_inr(vcm_user['abs_diff'])}/user ({vcm_user['lift_pct']:.2f}%)", tone="negative")

    col1, col2 = st.columns(2)
    with col1:
        fig_lift = go.Figure()
        fig_lift.add_trace(
            go.Scatter(
                x=weekly_df["week"],
                y=weekly_df["orders_lift_pct"],
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=weekly_df["orders_lift_ci_high_pct"] - weekly_df["orders_lift_pct"],
                    arrayminus=weekly_df["orders_lift_pct"] - weekly_df["orders_lift_ci_low_pct"],
                ),
                mode="lines+markers",
                name="Weekly Lift (%)",
                line=dict(color=TEAL, width=2.5),
            )
        )
        fig_lift.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_lift.update_layout(
            title="Weekly Novelty Decay: Night Orders/User Lift (%) with 95% Bootstrap CI",
            xaxis_title="Week",
            yaxis_title="Lift vs Control (%)",
            template="plotly_white",
            height=350,
        )
        st.plotly_chart(fig_lift, use_container_width=True)

    with col2:
        fig_cm = go.Figure()
        fig_cm.add_trace(
            go.Scatter(
                x=weekly_df["week"],
                y=weekly_df["free_delivery_var_cm_per_user_inr"],
                mode="lines+markers",
                name="Free Delivery",
                line=dict(color=NEGATIVE, width=2.5),
            )
        )
        fig_cm.add_trace(
            go.Scatter(
                x=weekly_df["week"],
                y=weekly_df["control_var_cm_per_user_inr"],
                mode="lines+markers",
                name="Control",
                line=dict(color=NAVY, width=2.5),
            )
        )
        fig_cm.update_layout(
            title="Weekly Variable Contribution Margin per Assigned User (₹)",
            xaxis_title="Week",
            yaxis_title="₹ / Assigned User",
            template="plotly_white",
            height=350,
        )
        st.plotly_chart(fig_cm, use_container_width=True)

    frequency = summary_df.loc[summary_df.metric == "Night orders per assigned user"].iloc[0]
    economic = summary_df.loc[summary_df.metric.str.startswith("Night variable CM per assigned")].iloc[0]
    st.info(
        f"Orders per assigned user changed by {frequency.lift_pct:+.2f}% (p = {frequency.p_value:.3g}). "
        f"Weekly lift moved from {weekly_df.iloc[0].orders_lift_pct:+.2f}% to {weekly_df.iloc[-1].orders_lift_pct:+.2f}%. "
        f"Variable contribution changed by ₹{economic.abs_diff:.2f} per assigned user over the test. "
        "Longer-term effects remain unknown."
    )

    st.markdown('<div class="section-title">Full Experiment Summary (Primary, Secondary & Cluster-Bootstrapped Ratios)</div>', unsafe_allow_html=True)
    st.dataframe(summary_df, hide_index=True, use_container_width=True)

    with st.expander("Randomization Balance & SRM Checks (42,000 Assigned Users)"):
        st.dataframe(balance_df, hide_index=True, use_container_width=True)

    with st.expander("Weekly Experiment Breakdown (Weeks 9-16)"):
        st.dataframe(weekly_df, hide_index=True, use_container_width=True)
