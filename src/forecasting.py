"""Phase 7 (Bonus 2): Time-aware 4-week night demand forecasting and model comparison."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import (
    FIGURES_DIR,
    OUTPUTS_DIR,
    PROCESSED_DATA_DIR,
    df_to_markdown,
    ensure_directories,
)

HOLDOUT_DAYS = 14
FORECAST_DAYS = 28
CV_FOLD_DAYS = 7
CV_START_DAYS = (21, 28, 35)


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    denom = float(np.sum(np.abs(y_true)))
    wape = float(100.0 * np.sum(np.abs(err)) / denom) if denom > 0 else np.nan
    return {"mae_daily": round(mae, 2), "rmse_daily": round(rmse, 2), "wape_pct": round(wape, 2)}


def _fit_predict_models(train_df: pd.DataFrame, horizon: int) -> dict[str, np.ndarray]:
    """Generate out-of-sample forecasts for horizon days from train_df only."""
    y = train_df["night_orders"].to_numpy(dtype=float)
    n = len(y)

    # 1. Seasonal Naive (weekly 7-day cycle)
    last_week = y[-7:]
    seasonal_naive = np.resize(last_week, horizon)

    # 2. 7-Day Moving Average baseline
    ma7_val = float(np.mean(y[-7:]))
    ma7 = np.full(horizon, ma7_val, dtype=float)

    # 3. Simple Exponential Smoothing (no trend overfit)
    ses_fit = ExponentialSmoothing(y, trend=None, seasonal=None, initialization_method="estimated").fit(optimized=True)
    ses_pred = np.asarray(ses_fit.forecast(horizon), dtype=float)

    # 4. Ridge regression with time index + day-of-week one-hot
    train_x = pd.get_dummies(train_df["dow"], drop_first=True, dtype=float)
    train_x["t"] = np.arange(n, dtype=float)
    model = Ridge(alpha=5.0)
    model.fit(train_x, y)

    future_dates = pd.date_range(
        pd.Timestamp(train_df["order_date_ist"].iloc[-1]) + pd.Timedelta(days=1),
        periods=horizon,
        freq="D",
    )
    fut_df = pd.DataFrame({"dow": future_dates.day_name()})
    fut_x = pd.get_dummies(fut_df["dow"], drop_first=True, dtype=float).reindex(
        columns=[c for c in train_x.columns if c != "t"], fill_value=0.0
    )
    fut_x["t"] = np.arange(n, n + horizon, dtype=float)
    fut_x = fut_x[train_x.columns]
    ridge_pred = np.asarray(model.predict(fut_x), dtype=float)

    return {
        "Seasonal Naive (7-day lag)": seasonal_naive,
        "7-Day Moving Average": ma7,
        "Simple Exponential Smoothing": ses_pred,
        "Ridge (Trend + Day-of-Week)": ridge_pred,
    }


def run_demand_forecast() -> dict[str, pd.DataFrame]:
    """Evaluate models chronologically and produce 4-week night demand forecast."""
    ensure_directories()
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    post_night = delivered[delivered["is_post_launch"] & delivered["is_night"]].copy()

    date_idx = pd.date_range("2026-09-28", "2026-11-22", freq="D")
    daily = (
        post_night.groupby("order_date_ist")
        .size()
        .reindex(date_idx.date, fill_value=0)
        .rename("night_orders")
        .reset_index()
    )
    daily.columns = ["order_date_ist", "night_orders"]
    daily["dow"] = pd.to_datetime(daily["order_date_ist"]).dt.day_name()
    daily["week"] = (((pd.to_datetime(daily["order_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1).astype(int)

    final_train = daily.iloc[:-HOLDOUT_DAYS].copy()
    final_test = daily.iloc[-HOLDOUT_DAYS:].copy()

    # Select the forecasting method using rolling, chronological folds that
    # end before the untouched final 14-day test window.
    cv_actual: list[float] = []
    cv_predictions: dict[str, list[float]] = {}
    for fold_start in CV_START_DAYS:
        fold_train = daily.iloc[:fold_start].copy()
        fold_valid = daily.iloc[fold_start : fold_start + CV_FOLD_DAYS].copy()
        fold_preds = _fit_predict_models(fold_train, CV_FOLD_DAYS)
        cv_actual.extend(fold_valid["night_orders"].to_numpy(dtype=float).tolist())
        for name, pred in fold_preds.items():
            cv_predictions.setdefault(name, []).extend(pred.tolist())

    test_preds = _fit_predict_models(final_train, HOLDOUT_DAYS)
    eval_rows: list[dict[str, Any]] = []
    cv_y = np.asarray(cv_actual, dtype=float)
    test_y = final_test["night_orders"].to_numpy(dtype=float)
    for name, pred in test_preds.items():
        metrics = _regression_metrics(test_y, pred)
        cv_metrics = _regression_metrics(cv_y, np.asarray(cv_predictions[name], dtype=float))
        # Also compute 2-week aggregated weekly WAPE
        pred_w1 = float(pred[:7].sum())
        pred_w2 = float(pred[7:14].sum())
        act_w1 = float(final_test["night_orders"].iloc[:7].sum())
        act_w2 = float(final_test["night_orders"].iloc[7:14].sum())
        weekly_wape = 100.0 * (abs(pred_w1 - act_w1) + abs(pred_w2 - act_w2)) / (act_w1 + act_w2)
        eval_rows.append(
            {
                "model": name,
                "train_days": len(final_train),
                "holdout_days": len(final_test),
                "cv_folds": len(CV_START_DAYS),
                "cv_days": len(cv_y),
                "cv_rmse_daily": cv_metrics["rmse_daily"],
                "cv_wape_pct": cv_metrics["wape_pct"],
                **metrics,
                "weekly_wape_pct": round(weekly_wape, 2),
            }
        )
    eval_df = pd.DataFrame(eval_rows).sort_values(["cv_rmse_daily", "cv_wape_pct"]).reset_index(drop=True)
    best_model = str(eval_df.iloc[0]["model"])

    # Fit selected model + baseline on full 56-day history
    full_preds = _fit_predict_models(daily, FORECAST_DAYS)
    selected_daily_pred = np.clip(full_preds[best_model], a_min=0.0, a_max=None)
    baseline_daily_pred = np.clip(full_preds["7-Day Moving Average"], a_min=0.0, a_max=None)

    # Estimate empirical daily residual std from holdout for prediction intervals
    holdout_resid = test_y - test_preds[best_model]
    daily_sigma = float(np.std(holdout_resid, ddof=1))

    future_dates = pd.date_range("2026-11-23", periods=FORECAST_DAYS, freq="D")
    daily_fc = pd.DataFrame(
        {
            "order_date_ist": future_dates.date,
            "week": (((future_dates - pd.Timestamp("2026-08-03")).days // 7) + 1).astype(int),
            "model": best_model,
            "forecast_orders": np.round(selected_daily_pred, 2),
            "baseline_ma7_orders": np.round(baseline_daily_pred, 2),
            "pi_80_low": np.round(np.clip(selected_daily_pred - 1.2816 * daily_sigma, 0, None), 2),
            "pi_80_high": np.round(selected_daily_pred + 1.2816 * daily_sigma, 2),
            "pi_95_low": np.round(np.clip(selected_daily_pred - 1.96 * daily_sigma, 0, None), 2),
            "pi_95_high": np.round(selected_daily_pred + 1.96 * daily_sigma, 2),
        }
    )

    # Aggregate into 4 weekly forecast periods (uncertainty scales by sqrt(7) assuming daily independence)
    weekly_sigma = daily_sigma * np.sqrt(7.0)
    weekly_fc = (
        daily_fc.groupby("week", as_index=False)
        .agg(
            week_start=("order_date_ist", "min"),
            week_end=("order_date_ist", "max"),
            forecast_orders=("forecast_orders", "sum"),
            baseline_ma7_orders=("baseline_ma7_orders", "sum"),
        )
    )
    weekly_fc["model"] = best_model
    weekly_fc["pi_80_low"] = np.round(np.clip(weekly_fc["forecast_orders"] - 1.2816 * weekly_sigma, 0, None), 1)
    weekly_fc["pi_80_high"] = np.round(weekly_fc["forecast_orders"] + 1.2816 * weekly_sigma, 1)
    weekly_fc["pi_95_low"] = np.round(np.clip(weekly_fc["forecast_orders"] - 1.96 * weekly_sigma, 0, None), 1)
    weekly_fc["pi_95_high"] = np.round(weekly_fc["forecast_orders"] + 1.96 * weekly_sigma, 1)
    weekly_fc["forecast_orders"] = np.round(weekly_fc["forecast_orders"], 1)
    weekly_fc["baseline_ma7_orders"] = np.round(weekly_fc["baseline_ma7_orders"], 1)

    hist_weekly = (
        daily.groupby("week", as_index=False)
        .agg(
            week_start=("order_date_ist", "min"),
            week_end=("order_date_ist", "max"),
            actual_orders=("night_orders", "sum"),
        )
    )

    eval_df.to_csv(OUTPUTS_DIR / "forecast_model_evaluation.csv", index=False)
    daily_fc.to_csv(OUTPUTS_DIR / "demand_forecast_daily.csv", index=False)
    weekly_fc.to_csv(OUTPUTS_DIR / "demand_forecast.csv", index=False)
    hist_weekly.to_csv(OUTPUTS_DIR / "night_demand_weekly_history.csv", index=False)

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist_weekly["week"],
            y=hist_weekly["actual_orders"],
            mode="lines+markers",
            name="Historical Night Orders (Weeks 9-16)",
            line={"color": "#142338", "width": 2.5},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=weekly_fc["week"],
            y=weekly_fc["forecast_orders"],
            mode="lines+markers",
            name=f"Forecast ({best_model})",
            line={"color": "#087F8C", "width": 2.5},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=list(weekly_fc["week"]) + list(weekly_fc["week"])[::-1],
            y=list(weekly_fc["pi_95_high"]) + list(weekly_fc["pi_95_low"])[::-1],
            fill="toself",
            fillcolor="rgba(8, 127, 140, 0.15)",
            line={"color": "rgba(255,255,255,0)"},
            name="95% Prediction Interval",
        )
    )
    fig.update_layout(
        title="Four-Week Night Demand Forecast (Weeks 17–20) vs Historical Demand",
        xaxis_title="Week",
        yaxis_title="Weekly Night Delivered Orders",
        template="plotly_white",
    )
    fig.write_html(FIGURES_DIR / "p7_night_demand_forecast.html", include_plotlyjs="cdn")

    return {
        "evaluation": eval_df,
        "weekly_forecast": weekly_fc,
        "daily_forecast": daily_fc,
        "weekly_history": hist_weekly,
    }


if __name__ == "__main__":
    out = run_demand_forecast()
    print("Evaluation:\n", out["evaluation"].to_string(index=False))
    print("\n4-Week Forecast:\n", out["weekly_forecast"].to_string(index=False))
