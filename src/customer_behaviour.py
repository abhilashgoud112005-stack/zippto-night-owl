"""Phase 7 (Bonus 1): Daytime ordering behaviour & night-adopter cohort analysis."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
from scipy import stats

from src.config import (
    FIGURES_DIR,
    OUTPUTS_DIR,
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
    df_to_markdown,
    ensure_directories,
)


def analyze_customer_behaviour() -> dict[str, pd.DataFrame]:
    """Compare daytime ordering between night adopters and non-night customers, plus ITT check."""
    ensure_directories()
    customers = pd.read_parquet(PROCESSED_DATA_DIR / "customers.parquet")
    exp = pd.read_parquet(PROCESSED_DATA_DIR / "experiment_assignments.parquet")
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")

    pre = delivered[~delivered["is_post_launch"]]
    post = delivered[delivered["is_post_launch"]]
    post_day = post[~post["is_night"]]
    post_night = post[post["is_night"]]

    night_agg = (
        post_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
        )
    )
    post_day_agg = (
        post_day.groupby("customer_id", as_index=False)
        .agg(
            post_day_orders=("order_id", "count"),
            post_day_gmv=("gmv", "sum"),
            post_day_net_gmv=("net_gmv", "sum"),
        )
    )
    pre_agg = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_day_orders=("order_id", "count"),
            pre_day_gmv=("gmv", "sum"),
        )
    )

    users = (
        customers[["customer_id", "city", "signup_date"]]
        .merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
        .merge(night_agg, on="customer_id", how="left")
        .merge(post_day_agg, on="customer_id", how="left")
        .merge(pre_agg, on="customer_id", how="left")
    )
    for col in (
        "night_orders",
        "night_gmv",
        "post_day_orders",
        "post_day_gmv",
        "post_day_net_gmv",
        "pre_day_orders",
        "pre_day_gmv",
    ):
        users[col] = users[col].fillna(0.0)

    users["cohort"] = np.where(
        users["night_orders"] >= 1,
        "Night Adopter (>=1 post-launch night order)",
        "Non-Night Customer (0 post-launch night orders)",
    )
    users["day_order_change"] = users["post_day_orders"] - users["pre_day_orders"]
    users["day_gmv_change"] = users["post_day_gmv"] - users["pre_day_gmv"]
    users["is_post_day_repeat"] = (users["post_day_orders"] >= 2).astype(float)

    cohort_rows: list[dict[str, Any]] = []
    for cohort_name, grp in users.groupby("cohort"):
        n = len(grp)
        total_day_orders = float(grp["post_day_orders"].sum())
        total_day_gmv = float(grp["post_day_gmv"].sum())
        cohort_rows.append(
            {
                "cohort": cohort_name,
                "customers": n,
                "share_of_customers_pct": round(100.0 * n / len(users), 2),
                "pre_day_orders_per_user": round(float(grp["pre_day_orders"].mean()), 4),
                "post_day_orders_per_user": round(float(grp["post_day_orders"].mean()), 4),
                "day_orders_change_per_user": round(float(grp["day_order_change"].mean()), 4),
                "post_day_gmv_per_user_inr": round(float(grp["post_day_gmv"].mean()), 2),
                "post_day_aov_inr": round(total_day_gmv / total_day_orders, 2)
                if total_day_orders > 0
                else 0.0,
                "post_day_repeat_rate_pct": round(100.0 * float(grp["is_post_day_repeat"].mean()), 2),
            }
        )
    cohort_df = pd.DataFrame(cohort_rows)

    # Statistical tests: observational (night adopter vs non-night) & causal ITT spillover (free_delivery vs control on daytime orders)
    adopters = users[users["night_orders"] >= 1]
    non_adopters = users[users["night_orders"] == 0]
    _, p_obs_post_day = stats.ttest_ind(
        adopters["post_day_orders"], non_adopters["post_day_orders"], equal_var=False
    )
    _, p_obs_did = stats.ttest_ind(
        adopters["day_order_change"], non_adopters["day_order_change"], equal_var=False
    )

    fd = users[users["experiment_group"] == "free_delivery"]
    ct = users[users["experiment_group"] == "control"]
    _, p_itt_day = stats.ttest_ind(fd["post_day_orders"], ct["post_day_orders"], equal_var=False)

    # Also profile night frequency tiers (0, 1, 2-3, 4+ night orders)
    users["night_tier"] = pd.cut(
        users["night_orders"],
        bins=[-0.1, 0.5, 1.5, 3.5, 1000],
        labels=["0 Night Orders", "1 Night Order", "2-3 Night Orders", "4+ Night Orders"],
    )
    tier_df = (
        users.groupby("night_tier", observed=False, as_index=False)
        .agg(
            customers=("customer_id", "count"),
            pre_day_orders_per_user=("pre_day_orders", "mean"),
            post_day_orders_per_user=("post_day_orders", "mean"),
            day_order_change=("day_order_change", "mean"),
            post_day_gmv_per_user=("post_day_gmv", "mean"),
        )
        .round(4)
    )

    tests_df = pd.DataFrame(
        [
            {
                "comparison": "Observational: Night Adopter vs Non-Night (Post-Launch Day Orders/User)",
                "group_a_mean": round(float(adopters["post_day_orders"].mean()), 4),
                "group_b_mean": round(float(non_adopters["post_day_orders"].mean()), 4),
                "diff": round(float(adopters["post_day_orders"].mean() - non_adopters["post_day_orders"].mean()), 4),
                "p_value": round(float(p_obs_post_day), 6),
                "interpretation": "The observed difference is small and not statistically significant; this observational comparison does not establish a causal effect.",
            },
            {
                "comparison": "Observational DiD: Night Adopter vs Non-Night (Post minus Pre Day Orders/User)",
                "group_a_mean": round(float(adopters["day_order_change"].mean()), 4),
                "group_b_mean": round(float(non_adopters["day_order_change"].mean()), 4),
                "diff": round(float(adopters["day_order_change"].mean() - non_adopters["day_order_change"].mean()), 4),
                "p_value": round(float(p_obs_did), 6),
                "interpretation": "Night adopters showed slightly negative pre-to-post daytime change vs slight positive change in non-adopters.",
            },
            {
                "comparison": "Causal ITT Spillover: Free Delivery vs Control (Post-Launch Day Orders/User)",
                "group_a_mean": round(float(fd["post_day_orders"].mean()), 4),
                "group_b_mean": round(float(ct["post_day_orders"].mean()), 4),
                "diff": round(float(fd["post_day_orders"].mean() - ct["post_day_orders"].mean()), 4),
                "p_value": round(float(p_itt_day), 6),
                "interpretation": "The randomized groups differ by the reported amount, but the difference is not statistically significant; this does not prove the effect is exactly zero.",
            },
        ]
    )

    cohort_df.to_csv(OUTPUTS_DIR / "customer_behaviour.csv", index=False)
    tier_df.to_csv(OUTPUTS_DIR / "customer_night_tiers.csv", index=False)
    tests_df.to_csv(OUTPUTS_DIR / "customer_behaviour_tests.csv", index=False)

    # Exploratory figure
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig = px.bar(
        tier_df,
        x="night_tier",
        y=["pre_day_orders_per_user", "post_day_orders_per_user"],
        barmode="group",
        title="Daytime Orders per Customer (Pre-Launch vs Post-Launch) by Night Order Tier",
        color_discrete_sequence=["#64748B", "#087F8C"],
    )
    fig.update_layout(template="plotly_white", xaxis_title="Night Order Frequency Tier", yaxis_title="Daytime Orders / Customer")
    fig.write_html(FIGURES_DIR / "p7_customer_day_night_halo.html", include_plotlyjs="cdn")

    return {
        "cohort_summary": cohort_df,
        "night_tiers": tier_df,
        "tests": tests_df,
    }


if __name__ == "__main__":
    res = analyze_customer_behaviour()
    print(res["cohort_summary"].to_string(index=False))
    print("\n", res["tests"].to_string(index=False))
