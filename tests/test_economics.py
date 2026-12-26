"""Phase 4 tests validating unit economics formulas, store-night calendar, and reconciliation."""

from __future__ import annotations

import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, load_cost_sheet
from src.economics import run_economics
from src.metrics import compute_kpis, format_inr


def test_format_inr_indian_numbering() -> None:
    assert format_inr(1234567.89) == "₹12,34,567.89"
    assert format_inr(-4500.5) == "-₹4,500.50"
    assert format_inr(999.0, decimals=0) == "₹999"


def test_economics_reconciles_full_cost_ledger() -> None:
    res = run_economics()
    ue = res["unit_economics"]
    city_perf = res["city_performance"]

    assert (OUTPUTS_DIR / "unit_economics.csv").exists()
    assert (OUTPUTS_DIR / "city_performance.csv").exists()
    assert (OUTPUTS_DIR / "store_night_costs.parquet").exists()

    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")
    post = delivered[delivered["is_post_launch"]]
    cost_sheet = load_cost_sheet()

    overall = ue[ue["segment_type"] == "overall_post_launch"].iloc[0]
    day_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(False))].iloc[0]
    night_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(True))].iloc[0]

    # Day + Night must reconcile to Overall
    assert int(day_row["delivered_orders"] + night_row["delivered_orders"]) == int(overall["delivered_orders"])
    assert abs((day_row["net_gmv_inr"] + night_row["net_gmv_inr"]) - overall["net_gmv_inr"]) < 1e-4
    assert abs((day_row["contribution_margin_inr"] + night_row["contribution_margin_inr"]) - overall["contribution_margin_inr"]) < 1e-4

    # Full 896 store-nights * 2300 included in night store cost
    expected_fixed = 896 * cost_sheet.night_store_cost_per_store_per_night_inr
    assert abs(float(night_row["night_store_cost_inr"]) - expected_fixed) < 1e-6

    # City totals reconcile to overall post-launch totals
    city_all = city_perf[city_perf["day_part"] == "All Post-Launch"]
    assert int(city_all["delivered_orders"].sum()) == int(overall["delivered_orders"])
    assert abs(float(city_all["net_gmv_inr"].sum()) - float(overall["net_gmv_inr"])) < 1e-4
    assert abs(float(city_all["contribution_margin_inr"].sum()) - float(overall["contribution_margin_inr"])) < 1e-4

    # Independent compute_kpis check matches economics table
    direct = compute_kpis(post, night_store_cost_inr=float(store_cal["night_store_cost_inr"].sum()))
    assert abs(direct["contribution_margin_inr"] - float(overall["contribution_margin_inr"])) < 1e-6
