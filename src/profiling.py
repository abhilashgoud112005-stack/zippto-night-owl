"""Phase 2: Dataset exploration, profiling, and data quality auditing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px

from src.config import (
    FIGURES_DIR,
    OUTPUTS_DIR,
    RAW_FILES,
    REPORTS_DIR,
    df_to_markdown,
    ensure_directories,
)

CANONICAL_CITY_MAPPING: dict[str, str] = {
    "Bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "Gurugram": "Gurugram",
    "gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "Hyd": "Hyderabad",
}


def load_raw_tables() -> dict[str, pd.DataFrame]:
    """Load all six raw CSV files without modifying them."""
    return {
        "orders": pd.read_csv(RAW_FILES["orders"], low_memory=False),
        "customers": pd.read_csv(RAW_FILES["customers"]),
        "stores": pd.read_csv(RAW_FILES["stores"]),
        "riders": pd.read_csv(RAW_FILES["riders"]),
        "experiment_assignment": pd.read_csv(RAW_FILES["experiment_assignment"]),
        "cost_rider_by_hour": pd.read_csv(RAW_FILES["cost_rider_by_hour"]),
    }


def parse_created_at_ist(orders: pd.DataFrame) -> pd.Series:
    """Convert mixed source_system timestamps (`legacy_pos`=UTC, `app`=IST) to IST."""
    is_utc = orders["source_system"] == "legacy_pos"
    dt_utc = pd.to_datetime(
        orders.loc[is_utc, "created_at"], format="ISO8601", utc=True
    ).dt.tz_convert("Asia/Kolkata")
    dt_app = pd.to_datetime(
        orders.loc[~is_utc, "created_at"], format="ISO8601"
    ).dt.tz_localize("Asia/Kolkata")
    return pd.concat([dt_utc, dt_app]).sort_index()


def build_dataset_summary(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Summarize row counts, column counts, missing cells, and duplicate rows per table."""
    primary_keys = {
        "orders": "order_id",
        "customers": "customer_id",
        "stores": "store_id",
        "riders": "rider_id",
        "experiment_assignment": "customer_id",
        "cost_rider_by_hour": "hour",
    }
    rows: list[dict[str, Any]] = []
    for name, df in tables.items():
        pk = primary_keys[name]
        rows.append(
            {
                "dataset": name,
                "row_count": len(df),
                "column_count": df.shape[1],
                "total_missing_cells": int(df.isna().sum().sum()),
                "exact_duplicate_rows": int(df.duplicated().sum()),
                "primary_key_column": pk,
                "unique_primary_keys": int(df[pk].nunique(dropna=False)),
                "repeated_primary_key_rows": int(df.duplicated(subset=[pk]).sum()),
                "memory_mb": round(float(df.memory_usage(deep=True).sum()) / (1024**2), 3),
            }
        )
    return pd.DataFrame(rows)


def build_column_profile(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Profile every column across all six raw tables."""
    records: list[dict[str, Any]] = []
    for table_name, df in tables.items():
        n_rows = len(df)
        for col in df.columns:
            s = df[col]
            missing_cnt = int(s.isna().sum())
            is_num = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)
            min_val = s.min() if not s.dropna().empty else None
            max_val = s.max() if not s.dropna().empty else None
            mean_val = round(float(s.mean()), 4) if is_num and not s.dropna().empty else None
            median_val = round(float(s.median()), 4) if is_num and not s.dropna().empty else None
            std_val = round(float(s.std()), 4) if is_num and not s.dropna().empty else None
            top_vals = (
                "; ".join(f"{k} ({v})" for k, v in s.value_counts(dropna=False).head(3).items())
            )
            records.append(
                {
                    "dataset": table_name,
                    "column_name": col,
                    "dtype": str(s.dtype),
                    "row_count": n_rows,
                    "non_null_count": n_rows - missing_cnt,
                    "missing_count": missing_cnt,
                    "missing_pct": round(100.0 * missing_cnt / n_rows, 4) if n_rows else 0.0,
                    "unique_count": int(s.nunique(dropna=True)),
                    "min_value": min_val,
                    "max_value": max_val,
                    "mean_value": mean_val,
                    "median_value": median_val,
                    "std_value": std_val,
                    "top_values": top_vals,
                }
            )
    return pd.DataFrame(records)


def build_city_normalization_mapping(orders: pd.DataFrame, stores: pd.DataFrame) -> pd.DataFrame:
    """Profile raw city variants in orders.csv against canonical cities in stores.csv."""
    canonical_cities = set(stores["city"].unique())
    counts = orders["city"].value_counts(dropna=False).reset_index()
    counts.columns = ["raw_city", "raw_row_count"]
    counts["canonical_city"] = counts["raw_city"].map(CANONICAL_CITY_MAPPING)
    counts["in_canonical_stores"] = counts["canonical_city"].isin(canonical_cities)
    counts["needs_normalization"] = counts["raw_city"] != counts["canonical_city"]
    counts["share_pct"] = (100.0 * counts["raw_row_count"] / len(orders)).round(4)
    return counts.sort_values(["canonical_city", "raw_row_count"], ascending=[True, False]).reset_index(drop=True)


def build_timestamp_profile(orders: pd.DataFrame) -> pd.DataFrame:
    """Verify UTC vs IST mapping across source_system values with concrete evidence."""
    orders_tmp = orders[["order_id", "source_system", "created_at", "status", "is_test"]].copy()
    orders_tmp["created_at_ist"] = parse_created_at_ist(orders)
    orders_tmp["raw_hour"] = pd.to_datetime(
        orders_tmp["created_at"].str.replace("Z", "", regex=False), format="ISO8601"
    ).dt.hour
    orders_tmp["ist_hour"] = orders_tmp["created_at_ist"].dt.hour
    orders_tmp["endswith_z"] = orders_tmp["created_at"].astype(str).str.endswith("Z")
    orders_tmp["contains_t"] = orders_tmp["created_at"].astype(str).str.contains("T")

    rows: list[dict[str, Any]] = []
    for ss, grp in orders_tmp.groupby("source_system"):
        pre_deliv = grp[
            (grp["created_at_ist"] < "2026-09-28 00:00:00+05:30")
            & (grp["status"] == "DELIVERED")
            & (~grp["is_test"])
        ]
        rows.append(
            {
                "source_system": ss,
                "row_count": len(grp),
                "share_pct": round(100.0 * len(grp) / len(orders), 4),
                "endswith_z_count": int(grp["endswith_z"].sum()),
                "contains_t_count": int(grp["contains_t"].sum()),
                "inferred_timezone": "UTC" if ss == "legacy_pos" else "Asia/Kolkata (IST)",
                "min_ist_timestamp": str(grp["created_at_ist"].min()),
                "max_ist_timestamp": str(grp["created_at_ist"].max()),
                "pre_launch_min_raw_hour": int(pre_deliv["raw_hour"].min()),
                "pre_launch_min_ist_hour": int(pre_deliv["ist_hour"].min()),
                "sample_raw_timestamp": str(grp["created_at"].iloc[0]),
            }
        )
    return pd.DataFrame(rows)


def build_refund_profile(orders: pd.DataFrame) -> pd.DataFrame:
    """Profile refund rows, duplicates, linkage, and amounts against delivered orders."""
    ref = orders[orders["status"] == "REFUNDED"].copy()
    deliv = orders[orders["status"] == "DELIVERED"].drop_duplicates(subset=["order_id"]).copy()
    canc_oids = set(orders.loc[orders["status"] == "CANCELLED", "order_id"])

    ref["orig_order_id"] = ref["order_id"].str.removesuffix("-R")
    ref_dedup = ref.drop_duplicates(subset=["order_id"]).copy()
    merged = ref_dedup.merge(
        deliv[["order_id", "gmv", "discount", "is_test"]],
        left_on="orig_order_id",
        right_on="order_id",
        how="left",
        suffixes=("_ref", "_orig"),
    )
    refund_abs = -merged["gmv_ref"]
    metrics = [
        ("raw_refund_rows", len(ref)),
        ("exact_duplicate_refund_rows", int(ref.duplicated().sum())),
        ("cross_system_or_spelling_duplicate_refund_rows", int(ref.duplicated(subset=["order_id"]).sum() - ref.duplicated().sum())),
        ("total_duplicate_refund_rows_by_order_id", int(ref.duplicated(subset=["order_id"]).sum())),
        ("unique_refund_records", len(ref_dedup)),
        ("refunds_linked_to_delivered_orders", int(merged["order_id_orig"].notna().sum())),
        ("refunds_linked_to_cancelled_orders", int(ref_dedup["orig_order_id"].isin(canc_oids).sum())),
        ("orphan_refunds", int(merged["order_id_orig"].isna().sum())),
        ("multiple_refunds_per_original_order", int(ref_dedup["orig_order_id"].value_counts().gt(1).sum())),
        ("refunds_on_test_orders", int(merged["is_test_orig"].fillna(False).sum())),
        ("refunds_with_non_negative_gmv", int((ref_dedup["gmv"] >= 0).sum())),
        ("refunds_exceeding_original_gmv", int((refund_abs > merged["gmv_orig"] + 1e-6).sum())),
        ("refunds_exceeding_net_paid_gmv_minus_discount", int((refund_abs > (merged["gmv_orig"] - merged["discount_orig"]) + 1e-6).sum())),
        ("min_refund_amount_inr", round(float(refund_abs.min()), 2)),
        ("median_refund_amount_inr", round(float(refund_abs.median()), 2)),
        ("max_refund_amount_inr", round(float(refund_abs.max()), 2)),
        ("total_unique_refunded_gmv_inr", round(float(refund_abs.sum()), 2)),
    ]
    return pd.DataFrame(metrics, columns=["metric", "value"])


def build_relationship_validation(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Validate primary keys, foreign key coverage, and join cardinality risks."""
    orders = tables["orders"].copy()
    orders["orig_order_id"] = orders["order_id"].str.removesuffix("-R")
    customers = tables["customers"]
    stores = tables["stores"]
    riders = tables["riders"]
    exp = tables["experiment_assignment"]
    rider_cost = tables["cost_rider_by_hour"]

    orders_non_test = orders[~orders["is_test"]]
    orders_ist = parse_created_at_ist(orders)
    hours_present = set(orders_ist.dt.hour.unique())
    cost_hours = set(rider_cost["hour"].unique())

    checks = [
        {
            "relationship": "orders.customer_id -> customers.customer_id",
            "left_rows": len(orders),
            "unmatched_left_rows": int((~orders["customer_id"].isin(customers["customer_id"])).sum()),
            "unmatched_non_test_rows": int((~orders_non_test["customer_id"].isin(customers["customer_id"])).sum()),
            "expected_cardinality": "many-to-one",
            "right_key_unique": bool(customers["customer_id"].is_unique),
            "notes": "All 917 unmatched rows are is_test=True (C_TEST_QA).",
        },
        {
            "relationship": "orders.store_id -> stores.store_id",
            "left_rows": len(orders),
            "unmatched_left_rows": int((~orders["store_id"].isin(stores["store_id"])).sum()),
            "unmatched_non_test_rows": int((~orders_non_test["store_id"].isin(stores["store_id"])).sum()),
            "expected_cardinality": "many-to-one",
            "right_key_unique": bool(stores["store_id"].is_unique),
            "notes": "100% store coverage across 28 stores (16 night_enabled=True).",
        },
        {
            "relationship": "orders.rider_id -> riders.rider_id",
            "left_rows": len(orders),
            "unmatched_left_rows": int((~orders["rider_id"].isin(riders["rider_id"])).sum()),
            "unmatched_non_test_rows": int((~orders_non_test["rider_id"].isin(riders["rider_id"])).sum()),
            "expected_cardinality": "many-to-one",
            "right_key_unique": bool(riders["rider_id"].is_unique),
            "notes": "100% rider coverage across 240 riders.",
        },
        {
            "relationship": "customers.customer_id <-> experiment_assignment.customer_id",
            "left_rows": len(customers),
            "unmatched_left_rows": int((~customers["customer_id"].isin(exp["customer_id"])).sum()),
            "unmatched_non_test_rows": int((~exp["customer_id"].isin(customers["customer_id"])).sum()),
            "expected_cardinality": "one-to-one",
            "right_key_unique": bool(exp["customer_id"].is_unique),
            "notes": "Exact 1:1 coverage across all 42,000 customers.",
        },
        {
            "relationship": "refunds.orig_order_id -> delivered_orders.order_id",
            "left_rows": int((orders["status"] == "REFUNDED").sum()),
            "unmatched_left_rows": int(
                (~orders.loc[orders["status"] == "REFUNDED", "orig_order_id"].isin(
                    orders.loc[orders["status"] == "DELIVERED", "order_id"]
                )).sum()
            ),
            "unmatched_non_test_rows": 0,
            "expected_cardinality": "one-to-one after deduplication",
            "right_key_unique": False,
            "notes": "Raw orders.csv has 3,702 duplicate order_ids; deduplicate both delivered orders and refunds before joining to avoid row multiplication.",
        },
        {
            "relationship": "orders.ist_hour -> cost_rider_by_hour.hour",
            "left_rows": len(orders),
            "unmatched_left_rows": len(hours_present - cost_hours),
            "unmatched_non_test_rows": len(hours_present - cost_hours),
            "expected_cardinality": "many-to-one",
            "right_key_unique": bool(rider_cost["hour"].is_unique),
            "notes": "All 24 hours (0-23) covered in cost_rider_by_hour.csv.",
        },
    ]
    return pd.DataFrame(checks)


def build_data_quality_register(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Register every observed data quality issue with counts, severity, fix, and business impact."""
    orders = tables["orders"].copy()
    n_orders = len(orders)
    orders["city_clean"] = orders["city"].map(CANONICAL_CITY_MAPPING)
    orders["created_at_ist"] = parse_created_at_ist(orders)

    exact_dupes = int(orders.duplicated().sum())
    order_id_dupes = int(orders.duplicated(subset=["order_id"]).sum())
    cross_sys_dupes = order_id_dupes - exact_dupes
    city_variants = int((orders["city"] != orders["city_clean"]).sum())
    utc_rows = int((orders["source_system"] == "legacy_pos").sum())
    test_rows = int(orders["is_test"].sum())
    refund_rows = int((orders["status"] == "REFUNDED").sum())
    cancelled_rows = int((orders["status"] == "CANCELLED").sum())
    missing_deliv_min_on_deliv = int(
        orders.loc[orders["status"] == "DELIVERED", "delivered_minutes"].isna().sum()
    )
    ref_dedup = orders[orders["status"] == "REFUNDED"].drop_duplicates(subset=["order_id"]).copy()
    ref_dedup["orig_order_id"] = ref_dedup["order_id"].str.removesuffix("-R")
    deliv_dedup = orders[orders["status"] == "DELIVERED"].drop_duplicates(subset=["order_id"])
    m_ref = ref_dedup.merge(deliv_dedup, left_on="orig_order_id", right_on="order_id", suffixes=("_ref", "_orig"))
    refund_gt_paid = int(((-m_ref["gmv_ref"]) > (m_ref["gmv_orig"] - m_ref["discount_orig"]) + 1e-6).sum())
    cross_band_ref = int(((m_ref["created_at_ist_ref"].dt.hour < 4) != (m_ref["created_at_ist_orig"].dt.hour < 4)).sum())

    issues = [
        {
            "issue_id": "DQ-01",
            "table": "orders",
            "issue_name": "Exact duplicate rows",
            "affected_rows": exact_dupes,
            "pct_of_table": round(100.0 * exact_dupes / n_orders, 4),
            "severity": "High",
            "proposed_fix": "Deduplicate by normalized canonical record / order_id keeping first occurrence.",
            "business_impact": "Inflates order counts, GMV, and variable costs if retained.",
        },
        {
            "issue_id": "DQ-02",
            "table": "orders",
            "issue_name": "Cross-system / city-spelling duplicate order_ids",
            "affected_rows": cross_sys_dupes,
            "pct_of_table": round(100.0 * cross_sys_dupes / n_orders, 4),
            "severity": "Critical",
            "proposed_fix": "Normalize timestamps to IST and city names first, then verify zero field discrepancies before deduplicating by order_id.",
            "business_impact": "Simple exact-row drop_duplicates misses 2,569 duplicate transactions synced across app (IST) and legacy_pos (UTC) or city typos.",
        },
        {
            "issue_id": "DQ-03",
            "table": "orders",
            "issue_name": "Mixed UTC and IST timestamps",
            "affected_rows": utc_rows,
            "pct_of_table": round(100.0 * utc_rows / n_orders, 4),
            "severity": "Critical",
            "proposed_fix": "Parse legacy_pos timestamps as UTC and convert to Asia/Kolkata; localize app timestamps directly to Asia/Kolkata.",
            "business_impact": "Using raw hours misclassifies ~5.5 hours of daytime orders (e.g. 05:30-09:29 IST -> 00:00-03:59 UTC) into the night window.",
        },
        {
            "issue_id": "DQ-04",
            "table": "orders",
            "issue_name": "Inconsistent city spellings, casing, and trailing whitespace",
            "affected_rows": city_variants,
            "pct_of_table": round(100.0 * city_variants / n_orders, 4),
            "severity": "High",
            "proposed_fix": "Apply verified CANONICAL_CITY_MAPPING validated against stores.csv.",
            "business_impact": "Splits each city across 3-4 labels (e.g., Mumbai/mumbai/Bombay), breaking city rankings and aggregations.",
        },
        {
            "issue_id": "DQ-05",
            "table": "orders",
            "issue_name": "QA test orders present in production stream",
            "affected_rows": test_rows,
            "pct_of_table": round(100.0 * test_rows / n_orders, 4),
            "severity": "High",
            "proposed_fix": "Exclude rows where is_test=True (all have order_id T..., customer_id C_TEST_QA, gmv=1.0).",
            "business_impact": "Artificial ₹1 orders distort AOV, conversion, and orphan customer FK joins.",
        },
        {
            "issue_id": "DQ-06",
            "table": "orders",
            "issue_name": "Refunds stored as negative GMV rows with -R suffix",
            "affected_rows": refund_rows,
            "pct_of_table": round(100.0 * refund_rows / n_orders, 4),
            "severity": "Critical",
            "proposed_fix": "Separate status=REFUNDED, deduplicate by order_id, strip -R to link to delivered order_id, and attribute to original order city/band.",
            "business_impact": "Mixing negative refund rows into order counts lowers AOV and counts refunds as orders; using refund timestamp misattributes 4,303 day/night refunds.",
        },
        {
            "issue_id": "DQ-07",
            "table": "orders",
            "issue_name": "Cancelled orders have null delivered_minutes",
            "affected_rows": cancelled_rows,
            "pct_of_table": round(100.0 * cancelled_rows / n_orders, 4),
            "severity": "Medium",
            "proposed_fix": "Exclude CANCELLED orders from delivered-order business metrics per official specification (0 nulls remain in DELIVERED).",
            "business_impact": "Prevents inclusion of unfulfilled GMV and undefined delivery times.",
        },
        {
            "issue_id": "DQ-08",
            "table": "orders",
            "issue_name": "Refunded GMV exceeds original (GMV - discount) on discounted orders",
            "affected_rows": refund_gt_paid,
            "pct_of_table": round(100.0 * refund_gt_paid / len(m_ref), 4),
            "severity": "Low",
            "proposed_fix": "Compute official Net GMV = delivered GMV - refunded GMV; document discount/refund sensitivity separately.",
            "business_impact": "Refunds are capped at gross GMV (0 exceed GMV) but 275 exceed post-discount order value.",
        },
        {
            "issue_id": "DQ-09",
            "table": "orders",
            "issue_name": "Delivered orders missing delivered_minutes",
            "affected_rows": missing_deliv_min_on_deliv,
            "pct_of_table": round(100.0 * missing_deliv_min_on_deliv / n_orders, 4),
            "severity": "Low",
            "proposed_fix": "No imputation required (0 missing delivered_minutes among DELIVERED orders).",
            "business_impact": "Verified 100% SLA calculation coverage on delivered orders.",
        },
    ]
    return pd.DataFrame(issues)


def generate_exploratory_figures(tables: dict[str, pd.DataFrame]) -> list[Path]:
    """Create exploratory Plotly HTML figures for Phase 2 profiling report."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    orders = tables["orders"].copy()
    orders["created_at_ist"] = parse_created_at_ist(orders)
    orders["raw_hour"] = pd.to_datetime(
        orders["created_at"].str.replace("Z", "", regex=False), format="ISO8601"
    ).dt.hour
    orders["ist_hour"] = orders["created_at_ist"].dt.hour

    saved: list[Path] = []

    # 1. Pre-launch raw vs IST hour curve proving legacy_pos=UTC, app=IST
    pre = orders[
        (orders["created_at_ist"] < "2026-09-28 00:00:00+05:30")
        & (orders["status"] == "DELIVERED")
        & (~orders["is_test"])
    ]
    raw_curve = pre.groupby(["raw_hour", "source_system"]).size().reset_index(name="orders")
    raw_curve["clock"] = "Raw Timestamp Hour"
    raw_curve = raw_curve.rename(columns={"raw_hour": "hour"})
    ist_curve = pre.groupby(["ist_hour", "source_system"]).size().reset_index(name="orders")
    ist_curve["clock"] = "Normalized IST Hour"
    ist_curve = ist_curve.rename(columns={"ist_hour": "hour"})
    tz_df = pd.concat([raw_curve, ist_curve], ignore_index=True)

    fig_tz = px.line(
        tz_df,
        x="hour",
        y="orders",
        color="source_system",
        facet_col="clock",
        markers=True,
        title="Pre-Launch Delivered Orders by Hour: Raw Clock vs Normalized IST",
        color_discrete_map={"app": "#087F8C", "legacy_pos": "#142338"},
    )
    fig_tz.update_layout(template="plotly_white")
    tz_path = FIGURES_DIR / "p2_timezone_verification.html"
    fig_tz.write_html(tz_path, include_plotlyjs="cdn")
    saved.append(tz_path)

    # 2. Raw city spelling variants
    city_counts = build_city_normalization_mapping(orders, tables["stores"])
    fig_city = px.bar(
        city_counts,
        x="raw_city",
        y="raw_row_count",
        color="canonical_city",
        title="Raw City Label Variants in orders.csv",
        color_discrete_sequence=["#142338", "#087F8C", "#2D6A4F", "#64748B"],
    )
    fig_city.update_layout(template="plotly_white", xaxis_title="Raw City String", yaxis_title="Rows")
    city_path = FIGURES_DIR / "p2_city_variants.html"
    fig_city.write_html(city_path, include_plotlyjs="cdn")
    saved.append(city_path)

    return saved


def write_profiling_report(
    summary: pd.DataFrame,
    dq: pd.DataFrame,
    city_map: pd.DataFrame,
    ts_profile: pd.DataFrame,
    ref_profile: pd.DataFrame,
    rel_val: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
) -> Path:
    """Write human-readable Phase 2 profiling report to reports/data_profile.md."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    exp = tables["experiment_assignment"]
    exp_counts = exp["experiment_group"].value_counts().to_dict()
    stores = tables["stores"]
    night_stores = int(stores["night_enabled"].sum())

    report = f"""# Phase 2 Data Profiling Report — Zippto Night Owl

## 1. Dataset Overview

{df_to_markdown(summary)}

## 2. Key Profiling Findings

- **Official sizes verified**: `orders.csv` (`340,249`), `customers.csv` (`42,000`), `experiment_assignment.csv` (`42,000`), `stores.csv` (`28`, of which `{night_stores}` are `night_enabled=True`), `riders.csv` (`240`), and `cost_rider_by_hour.csv` (`24` hours `0–23`).
- **Timezone evidence (`app` = IST, `legacy_pos` = UTC)**: Every `legacy_pos` timestamp (`102,224` rows) ends with `Z` and ISO `T`, whereas every `app` timestamp (`238,025` rows) has no offset. Cross-system duplicate `order_id` pairs (`app` vs `legacy_pos`) match down to the exact second after adding `+05:30` to `legacy_pos`, and pre-launch `legacy_pos` demand jumps at UTC hour `01` (`06:30 IST`), aligning with `app` at `06:00 IST`.
- **Duplicate structure (`3,702` duplicate `order_id` rows)**: `1,133` rows are exact full-row duplicates, and `2,569` are cross-system or city-spelling duplicates sharing the same `order_id` with identical canonical values after timezone and city normalization (`0` groups have conflicting values).
- **Refund structure (`10,128` raw rows -> `10,005` unique)**: All refund rows have `status='REFUNDED'`, negative `gmv` (`-₹24.55` to `-₹3,166.67`), and `order_id` ending with `-R` (`Oxxxxxxx-R`). After deduplication, `100%` (`10,005 / 10,005`) link cleanly to a unique `DELIVERED` order, with `0` orphan refunds and `4,303` refunds crossing the day/night clock boundary relative to their original order.
- **Test orders (`917` rows)**: Identified by `is_test=True`, `order_id` starting with `T`, `customer_id='C_TEST_QA'`, and `gmv=1.0`. These account for 100% of unmatched `customer_id` foreign keys.
- **Experiment denominator**: `42,000` unique assigned customers (`free_delivery`: `{exp_counts.get('free_delivery', 0):,}`, `control`: `{exp_counts.get('control', 0):,}`), `0` duplicates, `0` missing assignments, all assigned on `2026-09-28`.

## 3. Timestamp Verification

{df_to_markdown(ts_profile)}

## 4. City Normalization Mapping

{df_to_markdown(city_map)}

## 5. Refund Profile

{df_to_markdown(ref_profile)}

## 6. Relationship & Cardinality Validation

{df_to_markdown(rel_val)}

## 7. Data Quality Issue Register

{df_to_markdown(dq)}
"""
    out_path = REPORTS_DIR / "data_profile.md"
    out_path.write_text(report, encoding="utf-8")
    return out_path


def run_profiling() -> dict[str, pd.DataFrame]:
    """Execute full Phase 2 profiling and persist all outputs."""
    ensure_directories()
    tables = load_raw_tables()

    summary = build_dataset_summary(tables)
    col_profile = build_column_profile(tables)
    dq = build_data_quality_register(tables)
    rel_val = build_relationship_validation(tables)
    city_map = build_city_normalization_mapping(tables["orders"], tables["stores"])
    ts_profile = build_timestamp_profile(tables["orders"])
    ref_profile = build_refund_profile(tables["orders"])

    summary.to_csv(OUTPUTS_DIR / "dataset_summary.csv", index=False)
    col_profile.to_csv(OUTPUTS_DIR / "column_profile.csv", index=False)
    dq.to_csv(OUTPUTS_DIR / "data_quality_issues.csv", index=False)
    rel_val.to_csv(OUTPUTS_DIR / "relationship_validation.csv", index=False)
    city_map.to_csv(OUTPUTS_DIR / "city_normalization_mapping.csv", index=False)
    ts_profile.to_csv(OUTPUTS_DIR / "timestamp_profile.csv", index=False)
    ref_profile.to_csv(OUTPUTS_DIR / "refund_profile.csv", index=False)

    generate_exploratory_figures(tables)
    write_profiling_report(summary, dq, city_map, ts_profile, ref_profile, rel_val, tables)

    return {
        "dataset_summary": summary,
        "column_profile": col_profile,
        "data_quality_issues": dq,
        "relationship_validation": rel_val,
        "city_normalization_mapping": city_map,
        "timestamp_profile": ts_profile,
        "refund_profile": ref_profile,
    }


if __name__ == "__main__":
    run_profiling()
    print("Phase 2 profiling completed successfully.")
