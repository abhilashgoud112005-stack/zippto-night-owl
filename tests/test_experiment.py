"""Phase 5 tests validating ITT denominators, balance, CIs, and novelty outputs."""

from __future__ import annotations

import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR
from src.experiment import run_experiment_analysis


def test_experiment_analysis_outputs_and_denominators() -> None:
    res = run_experiment_analysis()
    balance = res["experiment_balance"]
    summary = res["experiment_summary"]
    weekly = res["experiment_weekly"]

    for fname in (
        "experiment_balance.csv",
        "experiment_summary.csv",
        "experiment_weekly.csv",
    ):
        assert (OUTPUTS_DIR / fname).exists(), f"Missing {fname}"

    # Verify full 42,000-user ITT denominator
    assert (weekly["free_delivery_assigned"] == 21_098).all()
    assert (weekly["control_assigned"] == 20_902).all()
    assert len(weekly) == 8

    # Verify total night orders across weekly table match 29,343
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    total_night = int((delivered["is_post_launch"] & delivered["is_night"]).sum())
    assert int(weekly["free_delivery_orders"].sum() + weekly["control_orders"].sum()) == total_night

    # Verify SRM and practical covariate balance (|SMD| < 0.05 for all covariates)
    assert bool(balance.loc[balance["check_name"].str.startswith("Sample Ratio"), "balanced_at_alpha_05"].iloc[0])
    assert bool(balance.loc[balance["check_name"].str.startswith("City distribution"), "balanced_at_alpha_05"].iloc[0])
    smd_rows = balance[balance["test_used"].str.contains("t-test")]
    assert (smd_rows["smd_or_diff"].abs() < 0.05).all()

    # Verify primary ITT orders/user lift matches Q12
    ord_row = summary[summary["metric"] == "Night orders per assigned user"].iloc[0]
    assert abs(float(ord_row["lift_pct"]) - 14.86) < 0.05
    assert float(ord_row["ci_95_low"]) < float(ord_row["abs_diff"]) < float(ord_row["ci_95_high"])

    ratio_rows = summary[summary["metric"].str.contains("per delivered order")]
    assert ratio_rows["method"].str.contains("delta-method").all()
    assert ratio_rows["p_value"].between(0.0, 1.0, inclusive="right").all()
    assert (ratio_rows["p_value"] > 0.0).all()
