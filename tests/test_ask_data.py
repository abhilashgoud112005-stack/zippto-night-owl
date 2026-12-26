"""Phase 7 tests for Ask the Data deterministic routing and SQL safety guards."""

from __future__ import annotations

import pytest

from src.ask_data import answer_question, execute_safe_sql, validate_safe_sql


def test_ask_data_deterministic_questions() -> None:
    for prompt in [
        "Are night orders profitable?",
        "Which city has the worst night margin?",
        "What is the night repeat rate?",
        "How much does night store operation cost?",
        "Did free delivery increase orders?",
        "What is the forecast for next week?",
        "Which stores should management investigate?",
    ]:
        resp = answer_question(prompt)
        assert resp["answer"]
        assert resp["mode"] == "Deterministic Metric Router"
        assert not resp["data"].empty


def test_safe_sql_allows_select_and_blocks_unsafe_queries() -> None:
    df = execute_safe_sql(
        "SELECT city, SUM(delivered_orders) AS n "
        "FROM delivered_orders_summary_safe GROUP BY city ORDER BY n DESC"
    )
    assert len(df) == 4
    total = execute_safe_sql("SELECT SUM(delivered_orders) AS n FROM delivered_orders_summary_safe")
    assert int(total.iloc[0]["n"]) == 316_981
    columns = execute_safe_sql("SELECT * FROM delivered_orders_summary_safe LIMIT 1").columns
    assert not {"order_id", "customer_id", "rider_id", "store_id"}.intersection(columns)
    cte = validate_safe_sql(
        "WITH city_summary AS (SELECT city, SUM(delivered_orders) AS n "
        "FROM delivered_orders_summary_safe GROUP BY city) SELECT * FROM city_summary"
    )
    assert "city_summary" in cte

    for bad_sql in [
        "DROP TABLE stores",
        "DELETE FROM stores",
        "SELECT * FROM stores; SELECT * FROM cost_sheet",
        "SELECT * FROM read_csv_auto('data/raw/orders.csv')",
        "SELECT read_text('data/raw/customers.csv')",
        "SELECT * FROM parquet_scan('data/processed/*.parquet')",
        "SELECT * FROM private_orders LIMIT 5",
        "SELECT * FROM duckdb_tables() LIMIT 5",
        "SELECT * FROM stores s, cost_sheet c",
        "SELECT * FROM stores -- explain internals",
        "SELECT customer_id FROM delivered_orders_summary_safe LIMIT 5",
    ]:
        with pytest.raises(ValueError):
            validate_safe_sql(bad_sql)
