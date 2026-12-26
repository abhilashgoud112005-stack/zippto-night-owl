"""Phase 2 tests for dataset profiling and data quality register."""

from __future__ import annotations

import pandas as pd

from src.config import OUTPUTS_DIR
from src.profiling import run_profiling


def test_profiling_generates_expected_outputs() -> None:
    results = run_profiling()

    expected_files = [
        "dataset_summary.csv",
        "column_profile.csv",
        "data_quality_issues.csv",
        "relationship_validation.csv",
        "city_normalization_mapping.csv",
        "timestamp_profile.csv",
        "refund_profile.csv",
    ]
    for filename in expected_files:
        assert (OUTPUTS_DIR / filename).exists(), f"Missing output {filename}"

    summary = results["dataset_summary"].set_index("dataset")
    assert int(summary.loc["orders", "row_count"]) == 340_249
    assert int(summary.loc["customers", "row_count"]) == 42_000
    assert int(summary.loc["stores", "row_count"]) == 28

    city_map = results["city_normalization_mapping"]
    assert city_map["canonical_city"].isna().sum() == 0
    assert set(city_map["canonical_city"].unique()) == {
        "Bengaluru",
        "Gurugram",
        "Hyderabad",
        "Mumbai",
    }

    ts = results["timestamp_profile"].set_index("source_system")
    assert int(ts.loc["legacy_pos", "endswith_z_count"]) == int(ts.loc["legacy_pos", "row_count"])
    assert int(ts.loc["app", "endswith_z_count"]) == 0

    ref = results["refund_profile"].set_index("metric")["value"]
    assert int(ref["orphan_refunds"]) == 0
    assert int(ref["multiple_refunds_per_original_order"]) == 0
    assert int(ref["refunds_exceeding_original_gmv"]) == 0
