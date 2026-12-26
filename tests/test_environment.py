"""Phase 1 smoke tests verifying raw dataset integrity and environment setup."""

from __future__ import annotations

import importlib

from src.config import EXPECTED_RAW_ROW_COUNTS, RAW_FILES, load_cost_sheet


def test_required_packages_importable() -> None:
    """Verify all required analytics and dashboard packages can be imported."""
    required_modules = [
        "pandas",
        "numpy",
        "duckdb",
        "pyarrow",
        "streamlit",
        "supabase",
        "plotly",
        "scipy",
        "statsmodels",
        "sklearn",
        "pytest",
    ]
    for module_name in required_modules:
        importlib.import_module(module_name)


def test_raw_files_exist() -> None:
    """Verify all nine official competition files exist in data/raw/."""
    for name, path in RAW_FILES.items():
        assert path.exists(), f"Missing official file '{name}' at {path}"


def test_raw_row_counts_match_specification() -> None:
    """Verify raw CSV row counts match the official dataset sizes."""
    for key, expected_rows in EXPECTED_RAW_ROW_COUNTS.items():
        path = RAW_FILES[key]
        with path.open("r", encoding="utf-8") as f:
            actual_rows = sum(1 for _ in f) - 1  # exclude header
        assert actual_rows == expected_rows, (
            f"{key}: expected {expected_rows} rows, found {actual_rows}"
        )


def test_cost_sheet_loads_official_values() -> None:
    """Verify cost_sheet.json loads expected official parameters."""
    cost_sheet = load_cost_sheet()
    assert cost_sheet.gross_margin_on_goods == 0.22
    assert cost_sheet.packaging_cost_per_order == 7.0
    assert cost_sheet.night_store_cost_per_store_per_night_inr == 2300.0
