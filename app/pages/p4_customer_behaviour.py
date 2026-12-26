"""Page 4 — Customer Behaviour."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from app.components.data_loader import load_delivered_orders, load_output_csv
from app.components.filters import FilterState, apply_order_filters
from app.components.theme import NAVY, TEAL, render_kpi_card


def render(state: FilterState) -> None:
    orders_all = load_delivered_orders()
    filtered = apply_order_filters(orders_all, state)

    if filtered.empty:
        st.warning("No orders match the active filters.")
        return

    night_sub = filtered[filtered["is_night"]]
    day_sub = filtered[~filtered["is_night"]]

    n_cust_counts = night_sub.groupby("customer_id").size()
    n_cust = len(n_cust_counts)
    n_repeat_pct = (100.0 * (n_cust_counts >= 2).sum() / n_cust) if n_cust else 0.0
    n_freq = (len(night_sub) / n_cust) if n_cust else 0.0

    d_cust_counts = day_sub.groupby("customer_id").size()
    d_cust = len(d_cust_counts)
    d_repeat_pct = (100.0 * (d_cust_counts >= 2).sum() / d_cust) if d_cust else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Active Night Customers", f"{n_cust:,}", "Unique customers in filtered night slice")
    with c2:
        render_kpi_card("Night Repeat Rate", f"{n_repeat_pct:.2f}%", "Customers with 2+ night orders")
    with c3:
        render_kpi_card("Night Orders / Night Customer", f"{n_freq:.2f}", "Conditional on >=1 night order")
    with c4:
        render_kpi_card("Daytime Repeat Rate", f"{d_repeat_pct:.2f}%", f"{d_cust:,} active daytime customers")

    st.markdown('<div class="section-title">Daytime Halo Analysis (Full 42,000-Customer Cohort Comparison)</div>', unsafe_allow_html=True)
    st.caption(
        "Cohorts compare all 42,000 customers across comparable 8-week windows (Weeks 1-8 Pre-Launch vs Weeks 9-16 Post-Launch), "
        "independent of sidebar hour-band selection."
    )

    cohort_df = load_output_csv("customer_behaviour.csv")
    tier_df = load_output_csv("customer_night_tiers.csv")
    tests_df = load_output_csv("customer_behaviour_tests.csv")

    st.dataframe(cohort_df, hide_index=True, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        fig_tier = px.bar(
            tier_df,
            x="night_tier",
            y=["pre_day_orders_per_user", "post_day_orders_per_user"],
            barmode="group",
            title="Daytime Orders per Customer: Pre-Launch vs Post-Launch by Night Tier",
            color_discrete_sequence=["#64748B", TEAL],
        )
        fig_tier.update_layout(template="plotly_white", xaxis_title="Night Frequency Tier", yaxis_title="Daytime Orders / User", height=340)
        st.plotly_chart(fig_tier, use_container_width=True)

    with col2:
        st.markdown("**Hypothesis Tests (Observational & Causal ITT Spillover)**")
        st.dataframe(tests_df, hide_index=True, use_container_width=True)
        st.warning(
            "Adoption is self-selected. Use the randomized offer comparison to assess daytime spillover. "
            "A non-significant result leaves uncertainty about small effects."
        )
