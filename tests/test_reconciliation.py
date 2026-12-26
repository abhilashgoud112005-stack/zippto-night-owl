"""Phase 9 end-to-end reconciliation, report consistency, and security checks."""

from __future__ import annotations

import re

import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, PROJECT_ROOT, REPORTS_DIR, load_cost_sheet
from src.metrics import compute_kpis


def test_full_end_to_end_financial_and_experiment_reconciliation() -> None:
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    refunds = pd.read_parquet(PROCESSED_DATA_DIR / "refunds.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")
    exp = pd.read_parquet(PROCESSED_DATA_DIR / "experiment_assignments.parquet")

    ue = pd.read_csv(OUTPUTS_DIR / "unit_economics.csv")
    city_perf = pd.read_csv(OUTPUTS_DIR / "city_performance.csv")
    store_ue = pd.read_csv(OUTPUTS_DIR / "store_unit_economics.csv")
    weekly_ue = pd.read_csv(OUTPUTS_DIR / "weekly_unit_economics.csv")
    exp_sum = pd.read_csv(OUTPUTS_DIR / "experiment_summary.csv")
    exp_wk = pd.read_csv(OUTPUTS_DIR / "experiment_weekly.csv")

    post = delivered[delivered["is_post_launch"]]
    cs = load_cost_sheet()

    # 1. Refund totals reconcile across delivered_orders and refunds.parquet
    assert abs(delivered["refund_amount_inr"].sum() - refunds["refund_amount_inr"].sum()) < 1e-6

    # 2. Post-launch overall == Day + Night == City sum == Store sum == Weekly sum
    overall = ue[ue["segment_type"] == "overall_post_launch"].iloc[0]
    day_night = ue[ue["segment_type"] == "day_part"]
    assert int(day_night["delivered_orders"].sum()) == int(overall["delivered_orders"])
    assert abs(day_night["contribution_margin_inr"].sum() - float(overall["contribution_margin_inr"])) < 1e-3

    city_all = city_perf[city_perf["day_part"] == "All Post-Launch"]
    assert int(city_all["delivered_orders"].sum()) == int(overall["delivered_orders"])
    assert abs(city_all["contribution_margin_inr"].sum() - float(overall["contribution_margin_inr"])) < 1e-3

    assert int(store_ue["delivered_orders"].sum()) == int(overall["delivered_orders"])
    assert abs(store_ue["contribution_margin_inr"].sum() - float(overall["contribution_margin_inr"])) < 1e-3

    assert int(weekly_ue["delivered_orders"].sum()) == int(overall["delivered_orders"])
    assert abs(weekly_ue["contribution_margin_inr"].sum() - float(overall["contribution_margin_inr"])) < 1e-3

    # 3. Fixed night store costs match complete 896 store-night calendar
    expected_fixed = len(store_cal) * cs.night_store_cost_per_store_per_night_inr
    assert len(store_cal) == 896
    assert abs(float(overall["night_store_cost_inr"]) - expected_fixed) < 1e-6

    # 4. Experiment denominators reconcile to 42,000
    assert len(exp) == 42_000
    assert int(exp_wk["free_delivery_assigned"].iloc[0] + exp_wk["control_assigned"].iloc[0]) == 42_000
    ord_row = exp_sum[exp_sum["metric"] == "Night orders per assigned user"].iloc[0]
    assert int(exp_wk["free_delivery_orders"].sum() + exp_wk["control_orders"].sum()) == int(
        (post["is_night"]).sum()
    )
    assert abs(float(ord_row["lift_pct"]) - 14.855) < 0.05

    # 5. Final report and CFO memo exist and include core verified figures
    final_md = (REPORTS_DIR / "final_report.md").read_text(encoding="utf-8")
    cfo_md = (PROJECT_ROOT / "docs" / "cfo_memo.md").read_text(encoding="utf-8")
    assert "316,981" in final_md
    assert "-₹21.52" in final_md and "-₹21.52" in cfo_md
    assert "Hyderabad" in final_md and "Hyderabad" in cfo_md


def test_security_and_gitignore_hygiene() -> None:
    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    for required_pattern in (".venv/", ".env", "__pycache__/", ".streamlit/secrets.toml"):
        assert required_pattern in gitignore

    secret_pattern = re.compile(r"(sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{30,})")
    for folder in ("src", "app", "tests"):
        for py_file in (PROJECT_ROOT / folder).rglob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            assert not secret_pattern.search(content), f"Potential secret found in {py_file}"

    # Verify compute_kpis handles zero-order dataframe safely
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    empty_kpis = compute_kpis(delivered.iloc[0:0], night_store_cost_inr=2300.0)
    assert empty_kpis["delivered_orders"] == 0
    assert empty_kpis["contribution_margin_inr"] == -2300.0
