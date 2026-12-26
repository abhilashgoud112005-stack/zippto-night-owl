"""Central configuration and official analytical constants for Zippto Night Owl."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = DATA_DIR / "outputs"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
SQL_DIR = PROJECT_ROOT / "sql" / "business_questions"


def df_to_markdown(df: "pd.DataFrame") -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without extra dependencies."""
    if df.empty:
        return "_No rows_"
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body_lines = []
    for row in df.itertuples(index=False, name=None):
        cells = [str(v).replace("|", "\\|").replace("\n", " ") for v in row]
        body_lines.append("| " + " | ".join(cells) + " |")
    return "\n".join([header, sep, *body_lines])


def ensure_directories() -> None:
    """Create derived output directories if they do not yet exist."""
    for path in (PROCESSED_DATA_DIR, OUTPUTS_DIR, REPORTS_DIR, FIGURES_DIR, SQL_DIR):
        path.mkdir(parents=True, exist_ok=True)

RAW_FILES = {
    "orders": RAW_DATA_DIR / "orders.csv",
    "customers": RAW_DATA_DIR / "customers.csv",
    "experiment_assignment": RAW_DATA_DIR / "experiment_assignment.csv",
    "stores": RAW_DATA_DIR / "stores.csv",
    "riders": RAW_DATA_DIR / "riders.csv",
    "cost_rider_by_hour": RAW_DATA_DIR / "cost_rider_by_hour.csv",
    "cost_sheet": RAW_DATA_DIR / "cost_sheet.json",
    "questions": RAW_DATA_DIR / "questions.md",
    "readme": RAW_DATA_DIR / "README.md",
}

EXPECTED_RAW_ROW_COUNTS = {
    "orders": 340_249,
    "customers": 42_000,
    "experiment_assignment": 42_000,
    "stores": 28,
    "riders": 240,
    "cost_rider_by_hour": 24,
}

# Official time and launch boundaries (IST = UTC+05:30)
IST_TIMEZONE = "Asia/Kolkata"
NIGHT_START_HOUR = 0  # inclusive (00:00 IST)
NIGHT_END_HOUR = 4    # exclusive (04:00 IST)
LAUNCH_DATE_IST = "2026-09-28 00:00:00+05:30"


@dataclass(frozen=True)
class CostSheet:
    """Official unit-economics parameters loaded from data/raw/cost_sheet.json."""

    gross_margin_on_goods: float
    packaging_cost_per_order: float
    night_store_cost_per_store_per_night_inr: float
    notes: str


def load_cost_sheet(path: Path = RAW_FILES["cost_sheet"]) -> CostSheet:
    """Load the official cost parameters from cost_sheet.json."""
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return CostSheet(
        gross_margin_on_goods=float(payload["gross_margin_on_goods"]),
        packaging_cost_per_order=float(payload["packaging_cost_per_order"]),
        night_store_cost_per_store_per_night_inr=float(
            payload["night_store_cost_per_store_per_night_inr"]
        ),
        notes=str(payload.get("notes", "")),
    )
