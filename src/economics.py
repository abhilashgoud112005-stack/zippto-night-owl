"""Phase 4: Comprehensive unit economics, store-night cost ledger, and sensitivity analysis."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import (
    FIGURES_DIR,
    OUTPUTS_DIR,
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
    df_to_markdown,
    ensure_directories,
    load_cost_sheet,
)
from src.metrics import compute_kpis, format_inr


def _summarize_group(
    orders_df: pd.DataFrame,
    group_cols: list[str],
    store_cal: pd.DataFrame | None = None,
    fixed_cost_mode: str = "none",
) -> pd.DataFrame:
    """Aggregate canonical unit economics across arbitrary group dimensions."""
    rows: list[dict[str, Any]] = []
    for keys, grp in orders_df.groupby(group_cols, sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        key_dict = dict(zip(group_cols, keys))

        fixed_cost = 0.0
        if store_cal is not None and fixed_cost_mode == "by_city":
            if "city" in key_dict and (
                "is_night" not in key_dict or bool(key_dict["is_night"])
            ):
                fixed_cost = float(
                    store_cal.loc[store_cal["city"] == key_dict["city"], "night_store_cost_inr"].sum()
                )
        elif store_cal is not None and fixed_cost_mode == "by_day_part":
            if key_dict.get("is_night", False):
                fixed_cost = float(store_cal["night_store_cost_inr"].sum())
        elif store_cal is not None and fixed_cost_mode == "by_week":
            if "week" in key_dict and (
                "is_night" not in key_dict or bool(key_dict["is_night"])
            ):
                fixed_cost = float(
                    store_cal.loc[store_cal["week"] == key_dict["week"], "night_store_cost_inr"].sum()
                )
        elif store_cal is not None and fixed_cost_mode == "by_store":
            if "store_id" in key_dict and (
                "is_night" not in key_dict or bool(key_dict["is_night"])
            ):
                fixed_cost = float(
                    store_cal.loc[
                        store_cal["store_id"] == key_dict["store_id"], "night_store_cost_inr"
                    ].sum()
                )
        elif store_cal is not None and fixed_cost_mode == "overall":
            fixed_cost = float(store_cal["night_store_cost_inr"].sum())

        kpis = compute_kpis(grp, night_store_cost_inr=fixed_cost)
        rows.append({**key_dict, **kpis})
    return pd.DataFrame(rows)


def compute_breakeven_table(
    post_night: pd.DataFrame,
    store_cal: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate break-even night orders per store-night by city and overall."""
    cost_sheet = load_cost_sheet()
    daily_fixed = cost_sheet.night_store_cost_per_store_per_night_inr

    rows: list[dict[str, Any]] = []
    for label, sub_orders, sub_cal in [
        ("Overall", post_night, store_cal),
        *[
            (
                city,
                post_night[post_night["city"] == city],
                store_cal[store_cal["city"] == city],
            )
            for city in sorted(post_night["city"].unique())
        ],
    ]:
        n_orders = len(sub_orders)
        n_store_nights = len(sub_cal)
        avg_var_cm = float(sub_orders["variable_margin_inr"].mean()) if n_orders else 0.0
        actual_orders_per_sn = n_orders / n_store_nights if n_store_nights else 0.0
        be_orders_per_sn = daily_fixed / avg_var_cm if avg_var_cm > 0 else np.nan
        gap_pct = (
            100.0 * (actual_orders_per_sn / be_orders_per_sn - 1.0)
            if pd.notna(be_orders_per_sn) and be_orders_per_sn > 0
            else np.nan
        )
        rows.append(
            {
                "scope": label,
                "eligible_store_nights": n_store_nights,
                "night_orders": n_orders,
                "actual_orders_per_store_night": round(actual_orders_per_sn, 2),
                "avg_variable_cm_per_order_inr": round(avg_var_cm, 2),
                "fixed_cost_per_store_night_inr": daily_fixed,
                "breakeven_orders_per_store_night": round(float(be_orders_per_sn), 2)
                if pd.notna(be_orders_per_sn)
                else None,
                "volume_gap_vs_breakeven_pct": round(float(gap_pct), 2)
                if pd.notna(gap_pct)
                else None,
            }
        )
    return pd.DataFrame(rows)


def compute_refund_sensitivity(post_orders: pd.DataFrame, store_cal: pd.DataFrame) -> pd.DataFrame:
    """Compare official contribution margin against a refund-adjusted gross margin sensitivity."""
    cost_sheet = load_cost_sheet()
    total_night_fixed = float(store_cal["night_store_cost_inr"].sum())
    rows = []
    for is_night, grp in post_orders.groupby("is_night"):
        day_part = "Night (00:00-04:00 IST)" if is_night else "Day (04:00-24:00 IST)"
        fixed = total_night_fixed if is_night else 0.0
        official = compute_kpis(grp, night_store_cost_inr=fixed)

        # Sensitivity: 22% margin earned only on non-refunded portion (net_gmv - discount)
        adj_gm_rev = float(
            (cost_sheet.gross_margin_on_goods * (grp["net_gmv"] - grp["discount"]).clip(lower=0)).sum()
        )
        adj_net_rev = adj_gm_rev + float(grp["delivery_fee"].sum())
        adj_cm = adj_net_rev - float(grp["rider_cost_inr"].sum()) - float(grp["packaging_cost_inr"].sum()) - fixed
        rows.append(
            {
                "day_part": day_part,
                "delivered_orders": len(grp),
                "official_cm_inr": round(official["contribution_margin_inr"], 2),
                "official_cm_per_order_inr": round(official["cm_per_order_inr"], 2),
                "sensitivity_refund_adj_cm_inr": round(adj_cm, 2),
                "sensitivity_refund_adj_cm_per_order_inr": round(adj_cm / len(grp), 2),
                "difference_per_order_inr": round((adj_cm - official["contribution_margin_inr"]) / len(grp), 2),
            }
        )
    return pd.DataFrame(rows)


def generate_unit_economics_figures(
    day_night_df: pd.DataFrame,
    city_night_df: pd.DataFrame,
    hour_df: pd.DataFrame,
) -> None:
    """Save Phase 4 Plotly charts to reports/figures/."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    night_row = day_night_df[day_night_df["is_night"]].iloc[0]

    # 1. Night order contribution margin waterfall (per order INR)
    n = night_row["delivered_orders"]
    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "relative", "total"],
            x=[
                "Gross Margin (22%)",
                "Delivery Fee",
                "Rider Cost",
                "Packaging Cost",
                "Night Store Fixed",
                "Contribution Margin",
            ],
            y=[
                night_row["gross_margin_revenue_inr"] / n,
                night_row["delivery_fee_inr"] / n,
                -night_row["rider_cost_inr"] / n,
                -night_row["packaging_cost_inr"] / n,
                -night_row["night_store_cost_inr"] / n,
                0,
            ],
            increasing={"marker": {"color": "#16845B"}},
            decreasing={"marker": {"color": "#C94A4A"}},
            totals={"marker": {"color": "#142338"}},
        )
    )
    fig_wf.update_layout(
        title="Night Order Contribution Margin Bridge (₹ per Order, Post-Launch)",
        yaxis_title="₹ per Order",
        template="plotly_white",
    )
    fig_wf.write_html(FIGURES_DIR / "p4_night_margin_waterfall.html", include_plotlyjs="cdn")

    # 2. City night contribution margin per order
    fig_city = px.bar(
        city_night_df.sort_values("cm_per_order_inr"),
        x="city",
        y="cm_per_order_inr",
        color="cm_per_order_inr",
        color_continuous_scale=["#C94A4A", "#E2E8F0", "#16845B"],
        title="Post-Launch Night Contribution Margin per Order by City (₹)",
    )
    fig_city.update_layout(template="plotly_white", yaxis_title="₹ per Night Order")
    fig_city.write_html(FIGURES_DIR / "p4_city_night_cm.html", include_plotlyjs="cdn")

    # 3. Hourly variable contribution margin per order
    fig_hr = px.bar(
        hour_df,
        x="order_hour_ist",
        y="variable_cm_per_order_inr",
        color="is_night",
        color_discrete_map={True: "#C94A4A", False: "#087F8C"},
        title="Post-Launch Variable Margin per Order by IST Hour (Before Fixed Store Costs)",
    )
    fig_hr.update_layout(template="plotly_white", xaxis_title="IST Hour", yaxis_title="₹ per Order")
    fig_hr.write_html(FIGURES_DIR / "p4_hourly_variable_margin.html", include_plotlyjs="cdn")


def run_economics() -> dict[str, pd.DataFrame]:
    """Compute all Phase 4 unit economics tables and write CSV/Parquet/Markdown outputs."""
    ensure_directories()
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")

    post = delivered[delivered["is_post_launch"]].copy()
    post_night = post[post["is_night"]].copy()

    # Day vs Night (post-launch)
    day_night_df = _summarize_group(post, ["is_night"], store_cal=store_cal, fixed_cost_mode="by_day_part")
    day_night_df["segment_type"] = "day_part"
    day_night_df["segment_value"] = np.where(
        day_night_df["is_night"], "Night (00:00-04:00 IST)", "Day (04:00-24:00 IST)"
    )

    overall_post = pd.DataFrame(
        [
            {
                "segment_type": "overall_post_launch",
                "segment_value": "All Post-Launch (Weeks 9-16)",
                **compute_kpis(post, night_store_cost_inr=float(store_cal["night_store_cost_inr"].sum())),
            }
        ]
    )

    hour_band_df = _summarize_group(post, ["hour_band"], store_cal=None, fixed_cost_mode="none")
    # Attach full store-night fixed cost specifically to the night hour band row
    night_fixed_total = float(store_cal["night_store_cost_inr"].sum())
    mask_night_band = hour_band_df["hour_band"] == "00:00-04:00 (Night)"
    hour_band_df.loc[mask_night_band, "night_store_cost_inr"] = night_fixed_total
    hour_band_df.loc[mask_night_band, "contribution_margin_inr"] = (
        hour_band_df.loc[mask_night_band, "variable_margin_inr"] - night_fixed_total
    )
    hour_band_df.loc[mask_night_band, "cm_per_order_inr"] = (
        hour_band_df.loc[mask_night_band, "contribution_margin_inr"]
        / hour_band_df.loc[mask_night_band, "delivered_orders"]
    )
    hour_band_df["segment_type"] = "hour_band"
    hour_band_df["segment_value"] = hour_band_df["hour_band"]

    unit_economics_df = pd.concat(
        [overall_post, day_night_df, hour_band_df], ignore_index=True
    )
    unit_economics_df.to_csv(OUTPUTS_DIR / "unit_economics.csv", index=False)

    # City performance (overall post-launch, day, night)
    city_all = _summarize_group(post, ["city"], store_cal=store_cal, fixed_cost_mode="by_city")
    city_all["day_part"] = "All Post-Launch"
    city_night_day = _summarize_group(
        post, ["city", "is_night"], store_cal=store_cal, fixed_cost_mode="by_city"
    )
    city_night_day["day_part"] = np.where(
        city_night_day["is_night"], "Night (00:00-04:00 IST)", "Day (04:00-24:00 IST)"
    )
    city_perf_df = pd.concat([city_all, city_night_day], ignore_index=True)
    city_perf_df.to_csv(OUTPUTS_DIR / "city_performance.csv", index=False)

    # Weekly & store-level profitability
    weekly_df = _summarize_group(
        post, ["week", "is_night"], store_cal=store_cal, fixed_cost_mode="by_week"
    )
    weekly_df.to_csv(OUTPUTS_DIR / "weekly_unit_economics.csv", index=False)

    store_df = _summarize_group(
        post, ["store_id", "city", "night_enabled", "is_night"], store_cal=store_cal, fixed_cost_mode="by_store"
    )
    store_df.to_csv(OUTPUTS_DIR / "store_unit_economics.csv", index=False)

    hour_df = _summarize_group(post, ["order_hour_ist", "is_night"], store_cal=None, fixed_cost_mode="none")
    hour_df.to_csv(OUTPUTS_DIR / "hourly_unit_economics.csv", index=False)

    breakeven_df = compute_breakeven_table(post_night, store_cal)
    breakeven_df.to_csv(OUTPUTS_DIR / "breakeven_analysis.csv", index=False)

    sensitivity_df = compute_refund_sensitivity(post, store_cal)
    sensitivity_df.to_csv(OUTPUTS_DIR / "refund_margin_sensitivity.csv", index=False)

    # Store-night cost ledger parquet
    store_cal.to_parquet(OUTPUTS_DIR / "store_night_costs.parquet", index=False)

    city_night_only = city_night_day[city_night_day["is_night"]].copy()
    generate_unit_economics_figures(day_night_df, city_night_only, hour_df)

    night_row = day_night_df[day_night_df["is_night"]].iloc[0]
    day_row = day_night_df[~day_night_df["is_night"]].iloc[0]
    zero_sn = int(store_cal["has_zero_orders"].sum())

    report_md = f"""# Phase 4 Unit Economics Report — Zippto Night Owl

## 1. Executive Summary (Post-Launch, Weeks 9–16)

- **Night Orders (`00:00–04:00 IST`)**: `{int(night_row['delivered_orders']):,}` delivered orders across `{len(store_cal):,}` eligible store-nights (`16` night-enabled stores × `56` nights; `{zero_sn}` store-nights with zero orders).
- **Night Variable Margin (before store fixed cost)**: `{format_inr(night_row['variable_margin_inr'])}` (`{format_inr(night_row['variable_cm_per_order_inr'])}`/order).
- **Night Store Operating Cost**: `{format_inr(night_row['night_store_cost_inr'])}` (`₹2,300` × `896` store-nights = `{format_inr(night_row['night_store_cost_inr'] / night_row['delivered_orders'])}`/order).
- **Night Contribution Margin (after store fixed cost)**: `{format_inr(night_row['contribution_margin_inr'])}` (`{format_inr(night_row['cm_per_order_inr'])}`/order).
- **Day Contribution Margin (`04:00–24:00 IST`)**: `{format_inr(day_row['contribution_margin_inr'])}` (`{format_inr(day_row['cm_per_order_inr'])}`/order across `{int(day_row['delivered_orders']):,}` orders).

## 2. Day vs Night & Hour-Band Unit Economics

{df_to_markdown(unit_economics_df[['segment_type', 'segment_value', 'delivered_orders', 'gross_gmv_inr', 'net_gmv_inr', 'net_revenue_inr', 'rider_cost_inr', 'packaging_cost_inr', 'night_store_cost_inr', 'variable_cm_per_order_inr', 'cm_per_order_inr']].round(2))}

## 3. City-Level Night Profitability

{df_to_markdown(city_night_only[['city', 'delivered_orders', 'net_gmv_inr', 'net_revenue_inr', 'rider_cost_inr', 'packaging_cost_inr', 'night_store_cost_inr', 'contribution_margin_inr', 'variable_cm_per_order_inr', 'cm_per_order_inr']].sort_values('cm_per_order_inr').round(2))}

## 4. Break-Even Volume Analysis (Night Store-Nights)

{df_to_markdown(breakeven_df)}

## 5. Refund Treatment Sensitivity Analysis

Official formula (`cost_sheet.json`): `Net Revenue = 0.22 * (GMV - discount) + delivery_fee`. Below compares official contribution margin against a sensitivity assuming 22% gross margin applies only to `(net_gmv - discount)` after refunds:

{df_to_markdown(sensitivity_df)}
"""
    (REPORTS_DIR / "unit_economics.md").write_text(report_md, encoding="utf-8")

    return {
        "unit_economics": unit_economics_df,
        "city_performance": city_perf_df,
        "weekly_unit_economics": weekly_df,
        "store_unit_economics": store_df,
        "breakeven_analysis": breakeven_df,
        "refund_sensitivity": sensitivity_df,
    }


if __name__ == "__main__":
    run_economics()
    print("Phase 4 unit economics completed successfully.")
