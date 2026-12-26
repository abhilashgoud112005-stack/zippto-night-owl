"""Page 2 — Unit Economics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.data_loader import (
    load_delivered_orders,
    load_output_csv,
    load_store_night_calendar,
)
from app.components.filters import (
    FilterState,
    apply_order_filters,
    compute_applicable_night_store_cost,
)
from app.components.theme import NEGATIVE, NAVY, POSITIVE, TEAL, render_kpi_card
from src.metrics import compute_kpis, format_inr


def render(state: FilterState) -> None:
    orders_all = load_delivered_orders()
    store_cal = load_store_night_calendar()
    filtered = apply_order_filters(orders_all, state)

    if filtered.empty:
        st.warning("No orders match the current filters.")
        return

    night_fixed_cost, cost_note = compute_applicable_night_store_cost(store_cal, state)
    kpis = compute_kpis(filtered, night_store_cost_inr=night_fixed_cost)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Net Revenue", format_inr(kpis["net_revenue_inr"], 0), f"Discounts: {format_inr(kpis['discounts_inr'], 0)}")
    with c2:
        render_kpi_card("Rider + Packaging Cost", format_inr(kpis["rider_cost_inr"] + kpis["packaging_cost_inr"], 0), f"Rider: {format_inr(kpis['rider_cost_inr'], 0)}")
    with c3:
        render_kpi_card("Night Store Fixed Cost", format_inr(night_fixed_cost, 0), cost_note)
    with c4:
        tone = "positive" if kpis["contribution_margin_inr"] >= 0 else "negative"
        render_kpi_card("Total Contribution Margin", format_inr(kpis["contribution_margin_inr"], 0), f"CM/Order: {format_inr(kpis['cm_per_order_inr'])}", tone=tone)

    # Contribution Margin Waterfall (per order INR)
    n = kpis["delivered_orders"]
    col1, col2 = st.columns(2)
    with col1:
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["relative", "relative", "relative", "relative", "relative", "total"],
                x=["Gross Margin (22%)", "Delivery Fee", "Rider Cost", "Packaging", "Store Fixed", "CM / Order"],
                y=[
                    kpis["gross_margin_revenue_inr"] / n,
                    kpis["delivery_fee_inr"] / n,
                    -kpis["rider_cost_inr"] / n,
                    -kpis["packaging_cost_inr"] / n,
                    -night_fixed_cost / n,
                    0,
                ],
                increasing={"marker": {"color": POSITIVE}},
                decreasing={"marker": {"color": NEGATIVE}},
                totals={"marker": {"color": NAVY}},
            )
        )
        fig_wf.update_layout(title="Unit Economics Waterfall (₹ per Order)", yaxis_title="₹ / Order", template="plotly_white", height=360)
        st.plotly_chart(fig_wf, use_container_width=True)

    with col2:
        hr_rows = []
        for hr, grp in filtered.groupby("order_hour_ist"):
            m = compute_kpis(grp, night_store_cost_inr=0.0)
            hr_rows.append(
                {
                    "IST Hour": int(hr),
                    "Window": "Night" if hr < 4 else "Day",
                    "Orders": int(m["delivered_orders"]),
                    "Variable CM / Order (₹)": round(m["variable_cm_per_order_inr"], 2),
                }
            )
        hr_df = pd.DataFrame(hr_rows)
        fig_hr = px.bar(
            hr_df,
            x="IST Hour",
            y="Variable CM / Order (₹)",
            color="Window",
            title="Variable Contribution Margin per Order by IST Hour (Pre-Fixed)",
            color_discrete_map={"Night": NEGATIVE, "Day": TEAL},
        )
        fig_hr.update_layout(template="plotly_white", height=360)
        st.plotly_chart(fig_hr, use_container_width=True)

    # Zero-order store-night ledger & Break-even analysis (unfiltered canonical post-launch benchmark noted)
    st.markdown('<div class="section-title">Break-Even Analysis & Store-Night Ledger (Canonical Post-Launch Weeks 9-16)</div>', unsafe_allow_html=True)
    st.caption("Break-even figures below use the full unfiltered night store-night ledger (896 eligible store-nights; 0 zero-order store-nights overall).")
    be_df = load_output_csv("breakeven_analysis.csv")
    sens_df = load_output_csv("refund_margin_sensitivity.csv")

    c_be, c_sens = st.columns(2)
    with c_be:
        st.dataframe(be_df, hide_index=True, use_container_width=True)
    with c_sens:
        st.markdown("**Refund Sensitivity (Official vs Net-GMV Margin Basis)**")
        st.dataframe(sens_df, hide_index=True, use_container_width=True)

    # Store-level profitability table
    st.markdown('<div class="section-title">Store-Level Profitability (Current Filter Slice)</div>', unsafe_allow_html=True)
    store_rows = []
    for (sid, city, ne), grp in filtered.groupby(["store_id", "city", "night_enabled"]):
        fc = 0.0
        if ne and state.includes_night_band and state.is_full_exp_selected and state.week_range[1] >= 9:
            fc = float(
                store_cal.loc[
                    (store_cal["store_id"] == sid)
                    & (store_cal["week"] >= max(9, state.week_range[0]))
                    & (store_cal["week"] <= state.week_range[1]),
                    "night_store_cost_inr",
                ].sum()
            )
        m = compute_kpis(grp, night_store_cost_inr=fc)
        store_rows.append(
            {
                "Store ID": sid,
                "City": city,
                "Night Enabled": bool(ne),
                "Orders": int(m["delivered_orders"]),
                "Net GMV (₹)": round(m["net_gmv_inr"], 2),
                "Variable CM (₹)": round(m["variable_margin_inr"], 2),
                "Store Fixed Cost (₹)": round(fc, 2),
                "Contribution Margin (₹)": round(m["contribution_margin_inr"], 2),
                "CM / Order (₹)": round(m["cm_per_order_inr"], 2),
            }
        )
    store_df = pd.DataFrame(store_rows).sort_values("Contribution Margin (₹)")
    st.dataframe(store_df, hide_index=True, use_container_width=True)
    st.download_button(
        "Download Store Economics (CSV)",
        data=store_df.to_csv(index=False).encode("utf-8"),
        file_name="zippto_store_unit_economics.csv",
        mime="text/csv",
    )
