"""Checks that the pipeline creates its persistent DuckDB analytics store."""

from __future__ import annotations

import duckdb
import pandas as pd

from src.build_database import DATABASE_PATH
from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR


def test_persistent_database_contains_processed_and_answer_tables() -> None:
    assert DATABASE_PATH.is_file()
    con = duckdb.connect(str(DATABASE_PATH), read_only=True)
    try:
        delivered = int(con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0])
        answers = int(con.execute("SELECT COUNT(*) FROM business_answers").fetchone()[0])
    finally:
        con.close()

    expected_delivered = len(pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet"))
    expected_answers = len(pd.read_csv(OUTPUTS_DIR / "business_answers.csv"))
    assert delivered == expected_delivered == 316_981
    assert answers == expected_answers == 12
