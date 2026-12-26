"""Build a persistent local DuckDB database from the reproducible pipeline outputs."""

from __future__ import annotations

import re

import duckdb

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, ensure_directories

DATABASE_PATH = PROCESSED_DATA_DIR / "zippto_analytics.duckdb"


def _safe_table_name(name: str) -> str:
    """Normalize a local artifact name into a simple DuckDB table identifier."""
    table_name = re.sub(r"[^a-zA-Z0-9_]", "_", name).lower()
    if not table_name or not table_name[0].isalpha():
        table_name = "table_" + table_name
    return table_name


def build_database() -> int:
    """Materialize processed Parquet and analytical CSV artifacts into DuckDB tables."""
    ensure_directories()
    temporary_path = DATABASE_PATH.with_name("zippto_analytics.building.duckdb")
    if temporary_path.exists():
        temporary_path.unlink()

    con = duckdb.connect(str(temporary_path))
    loaded = 0
    try:
        for directory, pattern, reader in (
            (PROCESSED_DATA_DIR, "*.parquet", "read_parquet"),
            (OUTPUTS_DIR, "*.csv", "read_csv_auto"),
        ):
            for path in sorted(directory.glob(pattern)):
                table_name = _safe_table_name(path.stem)
                safe_path = path.resolve().as_posix().replace("'", "''")
                con.execute(
                    f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM {reader}('{safe_path}')"
                )
                loaded += 1
    finally:
        con.close()

    temporary_path.replace(DATABASE_PATH)

    print(f"Persistent DuckDB created: {DATABASE_PATH.name} ({loaded} tables)", flush=True)
    return loaded


if __name__ == "__main__":
    build_database()
