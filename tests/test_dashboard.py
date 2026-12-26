"""Phase 6 & 9 tests verifying all 6 main pages, filters, empty states, and metric consistency."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from app.components.filters import ALL_CITIES, ALL_EXP_GROUPS, ALL_HOUR_BANDS, FilterState, apply_order_filters, compute_applicable_night_store_cost
import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, PROJECT_ROOT
from src.metrics import compute_kpis


def test_all_6_dashboard_pages_render_without_errors(monkeypatch) -> None:
    monkeypatch.setenv("ZIPPTO_AUTH_DISABLED", "true")
    monkeypatch.setenv("ZIPPTO_ENV", "test")
    pages = [
        "Executive Overview",
        "Profitability",
        "Customer Insights",
        "Experiment Analysis",
        "Forecast & Ask the Data",
        "Data Quality and Methodology",
    ]
    at = AppTest.from_file(PROJECT_ROOT / "app" / "main.py", default_timeout=30)
    at.run()
    assert not at.exception, f"Initial dashboard load failed: {at.exception}"

    for page_name in pages:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Page '{page_name}' raised exception: {at.exception}"


def test_dashboard_empty_filter_state_and_kpi_reconciliation() -> None:
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")

    # Default post-launch state must match Q03/Q06/Q02 totals
    post_state = FilterState(
        cities=ALL_CITIES,
        hour_bands=ALL_HOUR_BANDS,
        week_range=(9, 16),
        exp_groups=ALL_EXP_GROUPS,
        period_label="Weeks 9-16",
        is_full_exp_selected=True,
        includes_night_band=True,
    )
    filtered = apply_order_filters(delivered, post_state)
    fixed_cost, _ = compute_applicable_night_store_cost(store_cal, post_state)
    kpis = compute_kpis(filtered, night_store_cost_inr=fixed_cost)

    ue = pd.read_csv(OUTPUTS_DIR / "unit_economics.csv")
    overall = ue[ue["segment_type"] == "overall_post_launch"].iloc[0]
    assert int(kpis["delivered_orders"]) == int(overall["delivered_orders"])
    assert abs(kpis["contribution_margin_inr"] - float(overall["contribution_margin_inr"])) < 1e-4

    # An explicit unmatched city produces an empty result; an empty selection means All.
    empty_state = FilterState(
        cities=["No matching city"],
        hour_bands=ALL_HOUR_BANDS,
        week_range=(9, 16),
        exp_groups=ALL_EXP_GROUPS,
        period_label="Empty",
        is_full_exp_selected=True,
        includes_night_band=True,
    )
    assert apply_order_filters(delivered, empty_state).empty
    all_state = FilterState(
        cities=[], hour_bands=[], week_range=(9, 16), exp_groups=[],
        period_label="All", is_full_exp_selected=True, includes_night_band=True,
    )
    assert len(apply_order_filters(delivered, all_state)) == int(overall["delivered_orders"])
