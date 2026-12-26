"""Shared metric definitions, Indian currency formatting, and DuckDB connection helper."""

from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src.config import PROCESSED_DATA_DIR, RAW_FILES, load_cost_sheet


def format_inr(value: float | int | None, decimals: int = 2) -> str:
    """Format a numeric amount in Indian Rupee numbering (lakhs/crores grouping)."""
    if value is None or pd.isna(value):
        return "N/A"
    num = float(value)
    sign = "-" if num < 0 else ""
    num = abs(num)
    rounded = f"{num:.{decimals}f}"
    if "." in rounded:
        int_part, frac_part = rounded.split(".")
        frac_str = f".{frac_part}"
    else:
        int_part, frac_str = rounded, ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last3
    return f"{sign}₹{grouped}{frac_str}"


def get_duckdb_connection(include_raw_orders: bool = False) -> duckdb.DuckDBPyConnection:
    """Create an in-memory DuckDB connection with processed tables and cost configuration."""
    con = duckdb.connect()
    parquet_tables = [
        "delivered_orders",
        "refunds",
        "customers",
        "stores",
        "riders",
        "experiment_assignments",
        "store_night_calendar",
    ]
    for name in parquet_tables:
        path = (PROCESSED_DATA_DIR / f"{name}.parquet").as_posix()
        con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_parquet('{path}')")

    rider_path = RAW_FILES["cost_rider_by_hour"].as_posix()
    con.execute(f"CREATE OR REPLACE VIEW cost_rider_by_hour AS SELECT * FROM read_csv_auto('{rider_path}')")

    cs = load_cost_sheet()
    cost_df = pd.DataFrame(
        [
            {
                "gross_margin_on_goods": cs.gross_margin_on_goods,
                "packaging_cost_per_order": cs.packaging_cost_per_order,
                "night_store_cost_per_store_per_night_inr": cs.night_store_cost_per_store_per_night_inr,
            }
        ]
    )
    con.register("_cost_sheet_df", cost_df)
    con.execute("CREATE OR REPLACE VIEW cost_sheet AS SELECT * FROM _cost_sheet_df")

    if include_raw_orders:
        raw_path = RAW_FILES["orders"].as_posix()
        con.execute(
            f"CREATE OR REPLACE VIEW raw_orders AS "
            f"SELECT * FROM read_csv_auto('{raw_path}', types={{'created_at': 'VARCHAR'}})"
        )

    return con


def compute_kpis(
    orders_df: pd.DataFrame,
    night_store_cost_inr: float = 0.0,
) -> dict[str, float | int]:
    """Compute canonical financial and operational KPIs for any filtered delivered-order slice."""
    n_orders = int(len(orders_df))
    if n_orders == 0:
        return {
            "delivered_orders": 0,
            "unique_customers": 0,
            "repeat_customers": 0,
            "repeat_rate_pct": 0.0,
            "gross_gmv_inr": 0.0,
            "refunded_gmv_inr": 0.0,
            "net_gmv_inr": 0.0,
            "discounts_inr": 0.0,
            "delivery_fee_inr": 0.0,
            "gross_margin_revenue_inr": 0.0,
            "net_revenue_inr": 0.0,
            "rider_cost_inr": 0.0,
            "packaging_cost_inr": 0.0,
            "night_store_cost_inr": float(night_store_cost_inr),
            "variable_margin_inr": 0.0,
            "contribution_margin_inr": -float(night_store_cost_inr),
            "aov_gross_inr": 0.0,
            "aov_net_inr": 0.0,
            "cm_per_order_inr": 0.0,
            "variable_cm_per_order_inr": 0.0,
            "on_time_pct": 0.0,
            "refund_rate_gmv_pct": 0.0,
            "night_order_share_pct": 0.0,
        }

    cust_counts = orders_df.groupby("customer_id").size()
    unique_cust = int(len(cust_counts))
    repeat_cust = int((cust_counts >= 2).sum())

    gross_gmv = float(orders_df["gmv"].sum())
    refunded_gmv = float(orders_df["refund_amount_inr"].sum())
    net_gmv = float(orders_df["net_gmv"].sum())
    discounts = float(orders_df["discount"].sum())
    delivery_fee = float(orders_df["delivery_fee"].sum())
    gm_rev = float(orders_df["gross_margin_revenue_inr"].sum())
    net_rev = float(orders_df["net_revenue_inr"].sum())
    rider_cost = float(orders_df["rider_cost_inr"].sum())
    pkg_cost = float(orders_df["packaging_cost_inr"].sum())
    var_margin = float(orders_df["variable_margin_inr"].sum())
    total_cm = var_margin - float(night_store_cost_inr)

    return {
        "delivered_orders": n_orders,
        "unique_customers": unique_cust,
        "repeat_customers": repeat_cust,
        "repeat_rate_pct": (100.0 * repeat_cust / unique_cust) if unique_cust else 0.0,
        "gross_gmv_inr": gross_gmv,
        "refunded_gmv_inr": refunded_gmv,
        "net_gmv_inr": net_gmv,
        "discounts_inr": discounts,
        "delivery_fee_inr": delivery_fee,
        "gross_margin_revenue_inr": gm_rev,
        "net_revenue_inr": net_rev,
        "rider_cost_inr": rider_cost,
        "packaging_cost_inr": pkg_cost,
        "night_store_cost_inr": float(night_store_cost_inr),
        "variable_margin_inr": var_margin,
        "contribution_margin_inr": total_cm,
        "aov_gross_inr": gross_gmv / n_orders,
        "aov_net_inr": net_gmv / n_orders,
        "cm_per_order_inr": total_cm / n_orders,
        "variable_cm_per_order_inr": var_margin / n_orders,
        "on_time_pct": float(100.0 * orders_df["is_on_time"].mean()),
        "refund_rate_gmv_pct": (100.0 * refunded_gmv / gross_gmv) if gross_gmv > 0 else 0.0,
        "night_order_share_pct": float(100.0 * orders_df["is_night"].mean()),
    }
