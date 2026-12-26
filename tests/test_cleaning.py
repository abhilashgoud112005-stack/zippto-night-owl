"""Phase 3 tests validating data cleaning, boundary rules, refunds, and joins."""

from __future__ import annotations

import duckdb
import pandas as pd

from src.cleaning import assign_hour_band, run_cleaning
from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR


def test_cleaning_pipeline_outputs_and_reconciliation() -> None:
    res = run_cleaning()
    delivered = res["delivered_orders"]
    refunds = res["refunds"]
    cal = res["store_night_calendar"]

    for fname in [
        "delivered_orders.parquet",
        "refunds.parquet",
        "customers.parquet",
        "stores.parquet",
        "riders.parquet",
        "experiment_assignments.parquet",
        "store_night_calendar.parquet",
    ]:
        assert (PROCESSED_DATA_DIR / fname).exists(), f"Missing {fname}"
    assert (OUTPUTS_DIR / "cleaning_audit.csv").exists()

    # Uniqueness & test exclusion
    assert delivered["order_id"].is_unique
    assert refunds["refund_order_id"].is_unique
    assert refunds["orig_order_id"].is_unique
    assert not delivered["is_test"].any()
    assert (delivered["status"] == "DELIVERED").all()

    # Row reconciliation against 340,249 raw rows
    audit = res["cleaning_audit"]
    assert int(audit.iloc[0]["records_in"]) == 340_249
    assert len(delivered) == 316_981
    assert len(refunds) == 10_005

    # City normalization
    assert set(delivered["city"].unique()) == {"Bengaluru", "Gurugram", "Hyderabad", "Mumbai"}

    # Official time boundaries: Night = [00:00, 04:00) IST; Launch = 2026-09-28 00:00 IST
    assert ((delivered["order_hour_ist"] >= 0) & (delivered["order_hour_ist"] < 4)).equals(
        delivered["is_night"]
    )
    assert assign_hour_band(0) == "00:00-04:00 (Night)"
    assert assign_hour_band(3) == "00:00-04:00 (Night)"
    assert assign_hour_band(4) == "04:00-06:00 (Early Morning)"
    assert delivered.loc[~delivered["is_post_launch"], "is_night"].sum() == 0
    assert (delivered.loc[delivered["is_night"], "night_enabled"]).all()

    # Launch boundary exact check
    pre_max = delivered.loc[~delivered["is_post_launch"], "created_at_ist"].max()
    post_min = delivered.loc[delivered["is_post_launch"], "created_at_ist"].min()
    assert pre_max < pd.Timestamp("2026-09-28 00:00:00")
    assert post_min >= pd.Timestamp("2026-09-28 00:00:00")

    # Refund linkage & net GMV
    assert (delivered["net_gmv"] <= delivered["gmv"] + 1e-9).all()
    assert abs(delivered["refund_amount_inr"].sum() - refunds["refund_amount_inr"].sum()) < 1e-6

    # Store-night calendar completeness: 16 stores * 56 nights = 896
    assert len(cal) == 896
    assert int(cal["night_delivered_orders"].sum()) == int(
        (delivered["is_post_launch"] & delivered["is_night"]).sum()
    )
    assert abs(cal["night_store_cost_inr"].sum() - 896 * 2300.0) < 1e-6

    # DuckDB parquet read invariant check
    con = duckdb.connect()
    db_count = con.execute(
        f"SELECT COUNT(*), SUM(CASE WHEN is_night AND is_post_launch THEN 1 ELSE 0 END) "
        f"FROM read_parquet('{(PROCESSED_DATA_DIR / 'delivered_orders.parquet').as_posix()}')"
    ).fetchone()
    assert db_count == (316_981, 29_343)
