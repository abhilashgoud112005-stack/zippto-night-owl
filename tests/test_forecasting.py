"""Phase 7 tests for customer behaviour analysis and chronological demand forecasting."""

from __future__ import annotations

import pandas as pd

from src.config import OUTPUTS_DIR
from src.customer_behaviour import analyze_customer_behaviour
from src.forecasting import FORECAST_DAYS, HOLDOUT_DAYS, run_demand_forecast


def test_customer_behaviour_outputs() -> None:
    res = analyze_customer_behaviour()
    assert (OUTPUTS_DIR / "customer_behaviour.csv").exists()
    assert (OUTPUTS_DIR / "customer_behaviour_tests.csv").exists()
    cohorts = res["cohort_summary"]
    assert int(cohorts["customers"].sum()) == 42_000


def test_chronological_forecast_and_no_negative_predictions() -> None:
    res = run_demand_forecast()
    eval_df = res["evaluation"]
    weekly_fc = res["weekly_forecast"]
    daily_fc = res["daily_forecast"]

    assert (OUTPUTS_DIR / "demand_forecast.csv").exists()
    assert (OUTPUTS_DIR / "forecast_model_evaluation.csv").exists()
    assert (eval_df["holdout_days"] == HOLDOUT_DAYS).all()
    assert (eval_df["train_days"] == 56 - HOLDOUT_DAYS).all()
    assert (eval_df["cv_folds"] == 3).all()
    assert (eval_df["cv_days"] == 21).all()
    assert eval_df["cv_rmse_daily"].is_monotonic_increasing
    assert len(daily_fc) == FORECAST_DAYS
    assert len(weekly_fc) == 4
    assert list(weekly_fc["week"]) == [17, 18, 19, 20]
    assert (daily_fc["forecast_orders"] >= 0).all()
    assert (weekly_fc["pi_95_low"] <= weekly_fc["forecast_orders"]).all()
    assert (weekly_fc["forecast_orders"] <= weekly_fc["pi_95_high"]).all()
