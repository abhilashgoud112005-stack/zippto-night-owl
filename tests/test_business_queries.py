"""Phase 4 tests executing all 12 SQL queries and cross-checking against Python."""

from __future__ import annotations

import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, RAW_FILES, load_cost_sheet
from src.run_queries import run_all_business_queries


def test_all_12_sql_queries_execute_and_cross_check_python() -> None:
    answers_df, results = run_all_business_queries()
    assert len(answers_df) == 12
    assert (OUTPUTS_DIR / "business_answers.csv").exists()

    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    exp = pd.read_parquet(PROCESSED_DATA_DIR / "experiment_assignments.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")
    cost_sheet = load_cost_sheet()

    # Cross-check Q01
    assert int(results["Q01"].iloc[0]["delivered_orders_all_16_weeks"]) == len(delivered)

    # Cross-check Q02
    post = delivered[delivered["is_post_launch"]]
    py_city_gmv = post.groupby("city")["net_gmv"].sum().to_dict()
    for _, r in results["Q02"].iterrows():
        assert abs(float(r["net_gmv_inr"]) - py_city_gmv[r["city"]]) < 0.05

    # Cross-check Q03
    py_night_share = 100.0 * post["is_night"].mean()
    assert abs(float(results["Q03"].iloc[0]["night_order_share_pct"]) - py_night_share) < 1e-3

    # Cross-check Q04: gross GMV average by IST day part
    py_aov = post.groupby("is_night")["gmv"].mean()
    for _, row in results["Q04"].iterrows():
        is_night = row["day_part"].startswith("Night")
        assert abs(float(row["aov_gross_gmv_inr"]) - float(py_aov.loc[is_night])) < 0.01

    # Cross-check Q05: on-time rate from delivered and promised minutes
    py_on_time = post.assign(on_time=post["delivered_minutes"] <= post["promised_minutes"])
    py_on_time = py_on_time.groupby("is_night")["on_time"].mean() * 100.0
    for _, row in results["Q05"].iterrows():
        is_night = row["day_part"].startswith("Night")
        assert abs(float(row["on_time_pct"]) - float(py_on_time.loc[is_night])) < 0.01

    # Cross-check Q06
    night_post = post[post["is_night"]]
    py_night_cm = (
        night_post["variable_margin_inr"].sum() - store_cal["night_store_cost_inr"].sum()
    ) / len(night_post)
    sql_night_cm = float(
        results["Q06"].loc[results["Q06"]["day_part"].str.startswith("Night"), "contribution_margin_per_order_inr"].iloc[0]
    )
    assert abs(sql_night_cm - py_night_cm) < 0.05

    # Cross-check Q07: city CM includes the separate fixed-cost calendar
    city_cost = store_cal.groupby("city")["night_store_cost_inr"].sum()
    city_orders = night_post.groupby("city").agg(
        variable_margin=("variable_margin_inr", "sum"), order_count=("order_id", "count")
    )
    city_orders["python_cm_per_order"] = (
        city_orders["variable_margin"] - city_cost
    ) / city_orders["order_count"]
    for _, row in results["Q07"].iterrows():
        assert abs(float(row["cm_per_night_order_inr"]) - float(city_orders.loc[row["city"], "python_cm_per_order"])) < 0.05

    # Cross-check Q08: repeat denominator is customers with >=1 night order
    customer_night_counts = night_post.groupby("customer_id").size()
    py_repeat_rate = 100.0 * (customer_night_counts >= 2).mean()
    assert abs(float(results["Q08"].iloc[0]["night_repeat_rate_pct"]) - py_repeat_rate) < 0.01

    # Cross-check Q09: linked refund GMV divided by gross GMV
    refund_totals = post.groupby("is_night")[["refund_amount_inr", "gmv"]].sum()
    py_refund_rate = 100.0 * refund_totals["refund_amount_inr"] / refund_totals["gmv"]
    for _, row in results["Q09"].iterrows():
        is_night = row["day_part"].startswith("Night")
        assert abs(float(row["refund_rate_gmv_pct"]) - float(py_refund_rate.loc[is_night])) < 0.01

    # Cross-check Q10 independently from raw rows and status-specific IDs
    raw_all = pd.read_csv(RAW_FILES["orders"], usecols=["order_id", "status"])
    py_dupes_by_status = raw_all.groupby("status").size() - raw_all.groupby("status")["order_id"].nunique()
    assert int(results["Q10"].iloc[0]["total_duplicate_rows_removed"]) == int(py_dupes_by_status.sum())
    assert int(results["Q10"].iloc[0]["non_refund_duplicate_rows_removed"]) == int(py_dupes_by_status.drop("REFUNDED").sum())
    assert int(results["Q10"].iloc[0]["refund_duplicate_rows_removed"]) == int(py_dupes_by_status.loc["REFUNDED"])

    # Cross-check Q11
    raw_orders = pd.read_csv(RAW_FILES["orders"], usecols=["created_at"])
    assert int(results["Q11"].iloc[0]["utc_stamped_rows"]) == int(raw_orders["created_at"].str.endswith("Z").sum())

    # Cross-check Q12
    night_counts = night_post.groupby("customer_id").size().rename("n_orders")
    itt = exp.merge(night_counts, on="customer_id", how="left").fillna({"n_orders": 0})
    py_rates = itt.groupby("experiment_group")["n_orders"].mean()
    sql_q12 = results["Q12"].set_index("experiment_group")
    assert abs(float(sql_q12.loc["free_delivery", "night_orders_per_assigned_user"]) - py_rates["free_delivery"]) < 1e-5
    assert abs(float(sql_q12.loc["control", "night_orders_per_assigned_user"]) - py_rates["control"]) < 1e-5
    assert cost_sheet.packaging_cost_per_order == 7.0
