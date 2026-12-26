"""Page 3 — City and Store Performance (with interactive City -> Store drill-down)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from app.components.data_loader import load_delivered_orders, load_store_night_calendar
from app.components.filters import (
    FilterState,
    apply_order_filters,
    compute_applicable_night_store_cost,
)
from app.components.theme import NEGATIVE, NAVY, POSITIVE, TEAL
from src.metrics import compute_kpis


def render(state: FilterState) -> None:
    orders_all = load_delivered_orders()
    store_cal = load_store_night_calendar()
    filtered = apply_order_filters(orders_all, state)

    if filtered.empty:
        st.warning("No orders match the active filters.")
        return

    city_rows = []
    for city, grp in filtered.groupby("city"):
        fc = 0.0
        if state.includes_night_band and state.is_full_exp_selected and state.week_range[1] >= 9:
            fc = float(
                store_cal.loc[
                    (store_cal["city"] == city)
                    & (store_cal["week"] >= max(9, state.week_range[0]))
                    & (store_cal["week"] <= state.week_range[1]),
                    "night_store_cost_inr",
                ].sum()
            )
        m = compute_kpis(grp, night_store_cost_inr=fc)
        city_rows.append(
            {
                "City": city,
                "Orders": int(m["delivered_orders"]),
                "Net GMV (₹)": round(m["net_gmv_inr"], 2),
                "AOV (₹)": round(m["aov_gross_inr"], 2),
                "On-Time %": round(m["on_time_pct"], 2),
                "Refund Rate %": round(m["refund_rate_gmv_pct"], 2),
                "Store Fixed Cost (₹)": round(fc, 2),
                "Total CM (₹)": round(m["contribution_margin_inr"], 2),
                "CM / Order (₹)": round(m["cm_per_order_inr"], 2),
            }
        )
    city_df = pd.DataFrame(city_rows).sort_values("Net GMV (₹)", ascending=False).reset_index(drop=True)
    city_df.insert(0, "Rank", range(1, len(city_df) + 1))

    st.dataframe(city_df, hide_index=True, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_gmv = px.bar(
            city_df,
            x="City",
            y="Net GMV (₹)",
            color="City",
            title="Net GMV by City (₹)",
            color_discrete_sequence=[NAVY, TEAL, "#2D6A4F", "#64748B"],
        )
        fig_gmv.update_layout(template="plotly_white", showlegend=False, height=340)
        st.plotly_chart(fig_gmv, use_container_width=True)

    with c2:
        fig_cm = px.bar(
            city_df.sort_values("CM / Order (₹)"),
            x="City",
            y="CM / Order (₹)",
            color=city_df.sort_values("CM / Order (₹)")["CM / Order (₹)"] >= 0,
            color_discrete_map={True: POSITIVE, False: NEGATIVE},
            title="Contribution Margin per Order by City (₹)",
        )
        fig_cm.update_layout(template="plotly_white", showlegend=False, height=340)
        st.plotly_chart(fig_cm, use_container_width=True)

    # Interactive City -> Store Drill-down
    st.markdown('<div class="section-title">City to Store Drill-Down</div>', unsafe_allow_html=True)
    selected_city = st.selectbox("Select City to Inspect Stores", options=sorted(filtered["city"].unique()))
    city_sub = filtered[filtered["city"] == selected_city]

    store_rows = []
    for (sid, ne), grp in city_sub.groupby(["store_id", "night_enabled"]):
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
                "Night Enabled": bool(ne),
                "Orders": int(m["delivered_orders"]),
                "Night Orders": int(grp["is_night"].sum()),
                "Net GMV (₹)": round(m["net_gmv_inr"], 2),
                "On-Time %": round(m["on_time_pct"], 2),
                "Refund Rate %": round(m["refund_rate_gmv_pct"], 2),
                "Store Fixed Cost (₹)": round(fc, 2),
                "Contribution Margin (₹)": round(m["contribution_margin_inr"], 2),
                "CM / Order (₹)": round(m["cm_per_order_inr"], 2),
            }
        )
    store_df = pd.DataFrame(store_rows).sort_values("Contribution Margin (₹)", ascending=False)
    st.dataframe(store_df, hide_index=True, use_container_width=True)

    selected_store = st.selectbox("Drill Down to Store Weekly Trend", options=store_df["Store ID"].tolist())
    st_wk = (
        city_sub[city_sub["store_id"] == selected_store]
        .groupby(["week", "is_night"], as_index=False)
        .agg(orders=("order_id", "count"), variable_cm=("variable_margin_inr", "sum"))
    )
    st_wk["Window"] = st_wk["is_night"].map({True: "Night", False: "Day"})
    fig_st = px.bar(
        st_wk,
        x="week",
        y="orders",
        color="Window",
        barmode="group",
        title=f"Store {selected_store} ({selected_city}) Weekly Orders",
        color_discrete_map={"Day": NAVY, "Night": TEAL},
    )
    fig_st.update_layout(template="plotly_white", height=300)
    st.plotly_chart(fig_st, use_container_width=True)

    st.download_button(
        "Download City Rankings (CSV)",
        data=city_df.to_csv(index=False).encode("utf-8"),
        file_name="zippto_city_performance.csv",
        mime="text/csv",
    )
