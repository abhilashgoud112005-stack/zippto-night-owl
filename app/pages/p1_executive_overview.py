"""Page 1 — Executive Overview."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.data_loader import load_delivered_orders, load_store_night_calendar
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
        st.warning("No delivered orders match the selected filters. Adjust or reset filters in the sidebar.")
        return

    night_fixed_cost, cost_note = compute_applicable_night_store_cost(store_cal, state)
    kpis = compute_kpis(filtered, night_store_cost_inr=night_fixed_cost)

    # Four primary KPIs, matching the compact reference layout.
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total orders", f"{kpis['delivered_orders']:,}", f"{state.period_label.split('|')[0].strip()}")
    with c2:
        render_kpi_card("Net GMV", format_inr(kpis["net_gmv_inr"], 0), f"Gross AOV {format_inr(kpis['aov_gross_inr'])}")
    with c3:
        cm_tone = "positive" if kpis["cm_per_order_inr"] >= 0 else "negative"
        render_kpi_card("Contribution margin / order", format_inr(kpis["cm_per_order_inr"]), f"Total {format_inr(kpis['contribution_margin_inr'], 0)}", cm_tone)
    with c4:
        render_kpi_card("On-time rate", f"{kpis['on_time_pct']:.2f}%", "Delivered within promised minutes")

    st.caption(
        f"Additional context: AOV {format_inr(kpis['aov_gross_inr'])} · "
        f"repeat customers {kpis['repeat_rate_pct']:.2f}% · "
        f"night order share {kpis['night_order_share_pct']:.2f}% · "
        f"{cost_note}"
    )

    # Weekly volume trend, split into night and day while retaining the total.
    weekly = (
        filtered.groupby(["week", "is_night"], as_index=False)
        .agg(orders=("order_id", "count"))
    )
    weekly["Window"] = weekly["is_night"].map({True: "Night", False: "Day"})
    fig_week = go.Figure()
    for label, color in (("Total", NAVY), ("Night", TEAL)):
        if label == "Total":
            series = filtered.groupby("week").size().rename("orders").reset_index()
        else:
            series = weekly[weekly["Window"] == "Night"]
        fig_week.add_trace(
            go.Scatter(
                x=series["week"], y=series["orders"], name=label,
                mode="lines+markers", line={"color": color, "width": 2.5},
                marker={"size": 6},
            )
        )
    fig_week.update_layout(
        title="Weekly order trends",
        xaxis_title="Week",
        yaxis_title="Delivered orders",
        template="plotly_white",
        height=300,
        margin={"l": 18, "r": 18, "t": 48, "b": 18},
        legend={"orientation": "h", "y": 1.12, "x": 0},
    )
    st.plotly_chart(fig_week, use_container_width=True)

    # City bars use total contribution after applicable fixed night costs.
    city_rows = []
    for city, city_orders in filtered.groupby("city"):
        fixed_cost = 0.0
        if state.includes_night_band and state.is_full_exp_selected and state.week_range[1] >= 9:
            calendar_slice = store_cal[
                (store_cal["city"] == city)
                & (store_cal["week"] >= max(9, state.week_range[0]))
                & (store_cal["week"] <= state.week_range[1])
            ]
            fixed_cost = float(calendar_slice["night_store_cost_inr"].sum())
        city_metrics = compute_kpis(city_orders, night_store_cost_inr=fixed_cost)
        city_rows.append(
            {
                "City": city,
                "Orders": int(city_metrics["delivered_orders"]),
                "Net GMV": float(city_metrics["net_gmv_inr"]),
                "Contribution": float(city_metrics["contribution_margin_inr"]),
                "CM / order": float(city_metrics["cm_per_order_inr"]),
                "On-time": float(city_metrics["on_time_pct"]),
            }
        )
    city_df = pd.DataFrame(city_rows).sort_values("Contribution")
    fig_city = go.Figure(
        go.Bar(
            x=city_df["Contribution"],
            y=city_df["City"],
            orientation="h",
            marker_color=[POSITIVE if value >= 0 else NEGATIVE for value in city_df["Contribution"]],
            customdata=city_df[["Orders", "CM / order"]],
            hovertemplate="%{y}<br>Contribution: ₹%{x:,.0f}<br>Orders: %{customdata[0]:,}<br>CM/order: ₹%{customdata[1]:,.2f}<extra></extra>",
        )
    )
    fig_city.add_vline(x=0, line_color="#94A3B8", line_width=1)
    fig_city.update_layout(
        title="City profitability (contribution after eligible fixed costs)",
        xaxis_title="Contribution margin (₹)",
        yaxis_title="",
        template="plotly_white",
        height=270,
        margin={"l": 18, "r": 24, "t": 48, "b": 18},
    )
    st.plotly_chart(fig_city, use_container_width=True)

    # Include the requested day/night and customer context without crowding the chart area.
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown('<div class="section-title">Day vs night performance</div>', unsafe_allow_html=True)
        day_night_rows = []
        for is_night, group in filtered.groupby("is_night"):
            group_kpis = compute_kpis(group, night_store_cost_inr=night_fixed_cost if is_night else 0.0)
            day_night_rows.append({
                "Window": "Night · 00:00–04:00" if is_night else "Day · all other hours",
                "Orders": f"{group_kpis['delivered_orders']:,}",
                "AOV": format_inr(group_kpis["aov_gross_inr"]),
                "On-time": f"{group_kpis['on_time_pct']:.2f}%",
                "CM / order": format_inr(group_kpis["cm_per_order_inr"]),
            })
        st.dataframe(pd.DataFrame(day_night_rows), hide_index=True, use_container_width=True)
    with right:
        st.markdown('<div class="section-title">Business takeaway</div>', unsafe_allow_html=True)
        st.info(
            "Night delivery has positive variable margin but negative contribution after eligible store costs in the full study. "
            "Do not expand as-is; test paid pricing in a limited pilot and track store-level break-even."
        )

    st.download_button(
        "Download filtered city results (CSV)",
        data=city_df.to_csv(index=False).encode("utf-8"),
        file_name="zippto_filtered_city_summary.csv",
        mime="text/csv",
    )
