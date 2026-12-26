"""Phase 7 (Bonus 3): Grounded Ask-the-Data assistant with deterministic routing & safe read-only SQL."""

from __future__ import annotations

import re
from typing import Any

import duckdb
import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, RAW_FILES, load_cost_sheet
from src.metrics import format_inr

ALLOWED_VIEWS = {
    "delivered_orders_summary_safe",
    "store_night_calendar",
    "stores",
    "cost_rider_by_hour",
    "cost_sheet",
    "business_answers",
    "unit_economics",
    "city_performance",
    "experiment_summary",
    "experiment_weekly",
    "demand_forecast",
}

FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL|LOAD|INSTALL|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)

FORBIDDEN_FUNCTIONS = re.compile(
    r"\b(read_[A-Za-z0-9_]+|(?:parquet|csv|json)_scan|glob|http_[A-Za-z0-9_]+|getenv|query_table)\b",
    re.IGNORECASE,
)


def validate_safe_sql(query: str) -> str:
    """Validate that a user-supplied SQL query is a single read-only SELECT/WITH over allowed views."""
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")

    # Reject multiple statements (only allow an optional trailing semicolon)
    stripped_trailing = cleaned.rstrip(";").strip()
    if ";" in stripped_trailing:
        raise ValueError("Multiple SQL statements are not permitted.")
    if "--" in stripped_trailing or "/*" in stripped_trailing or "*/" in stripped_trailing:
        raise ValueError("SQL comments are not permitted.")

    if not re.match(r"^(SELECT|WITH)\b", stripped_trailing, re.IGNORECASE):
        raise ValueError("Only read-only SELECT or WITH queries are permitted.")

    if FORBIDDEN_SQL_KEYWORDS.search(stripped_trailing):
        raise ValueError("Query contains forbidden SQL modification or system commands.")

    if FORBIDDEN_FUNCTIONS.search(stripped_trailing):
        raise ValueError("Direct file-system or external reader functions are not permitted.")

    if re.search(r"\bcustomer_id\b", stripped_trailing, re.IGNORECASE):
        raise ValueError("Customer-level identifiers (customer_id) are restricted for privacy.")

    # Mask string literals before checking SQL structure so text inside a
    # string cannot imitate a relation or hide SQL syntax.
    structural_sql = re.sub(r"'(?:''|[^'])*'", "''", stripped_trailing)
    cte_names = {
        match.group(1).casefold()
        for match in re.finditer(
            r"(?:\bWITH\b|,)\s*(?:RECURSIVE\s+)?([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(",
            structural_sql,
            re.IGNORECASE,
        )
    }
    allowed_relations = {name.casefold() for name in ALLOWED_VIEWS} | cte_names
    relation_refs = re.findall(
        r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)\b",
        structural_sql,
        re.IGNORECASE,
    )
    unknown_relations = sorted({name for name in relation_refs if name.casefold() not in allowed_relations})
    if unknown_relations:
        raise ValueError(f"Query references a relation outside the approved views: {', '.join(unknown_relations)}.")
    if re.search(r"\b(?:FROM|JOIN)\s+[A-Za-z_][A-Za-z0-9_]*\s*\.", structural_sql, re.IGNORECASE):
        raise ValueError("Schema-qualified relations are not permitted.")
    if re.search(
        r"\bFROM\s+[A-Za-z_][A-Za-z0-9_]*(?:\s+(?:AS\s+)?[A-Za-z_][A-Za-z0-9_]*)?\s*,",
        structural_sql,
        re.IGNORECASE,
    ):
        raise ValueError("Comma-separated relations are not permitted; use an approved JOIN instead.")

    # Enforce row limit if not already specified
    if not re.search(r"\bLIMIT\s+\d+\b", stripped_trailing, re.IGNORECASE):
        stripped_trailing = f"{stripped_trailing} LIMIT 50"

    return stripped_trailing


def get_safe_readonly_connection() -> duckdb.DuckDBPyConnection:
    """Open an in-memory DuckDB connection exposing only aggregate-safe / non-PII tables."""
    con = duckdb.connect()
    # Aggregate order metrics so the SQL interface never exposes order-level rows or IDs.
    deliv_path = (PROCESSED_DATA_DIR / "delivered_orders.parquet").as_posix()
    con.execute(
        f"""
        CREATE OR REPLACE VIEW delivered_orders_summary_safe AS
        SELECT
            city, week, hour_band, is_night, is_post_launch, experiment_group,
            COUNT(*) AS delivered_orders,
            SUM(gmv) AS gross_gmv_inr,
            SUM(net_gmv) AS net_gmv_inr,
            SUM(discount) AS discount_inr,
            SUM(delivery_fee) AS delivery_fee_inr,
            SUM(refund_amount_inr) AS refund_amount_inr,
            SUM(net_revenue_inr) AS net_revenue_inr,
            SUM(rider_cost_inr) AS rider_cost_inr,
            SUM(packaging_cost_inr) AS packaging_cost_inr,
            SUM(variable_margin_inr) AS variable_margin_inr,
            SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders
        FROM read_parquet('{deliv_path}')
        GROUP BY city, week, hour_band, is_night, is_post_launch, experiment_group
        """
    )

    cal_path = (PROCESSED_DATA_DIR / "store_night_calendar.parquet").as_posix()
    stores_path = (PROCESSED_DATA_DIR / "stores.parquet").as_posix()
    con.execute(f"CREATE OR REPLACE VIEW store_night_calendar AS SELECT * FROM read_parquet('{cal_path}')")
    con.execute(f"CREATE OR REPLACE VIEW stores AS SELECT * FROM read_parquet('{stores_path}')")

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

    for name in (
        "business_answers",
        "unit_economics",
        "city_performance",
        "experiment_summary",
        "experiment_weekly",
        "demand_forecast",
    ):
        csv_path = OUTPUTS_DIR / f"{name}.csv"
        if csv_path.exists():
            con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_csv_auto('{csv_path.as_posix()}')")

    return con


def execute_safe_sql(query: str) -> pd.DataFrame:
    """Validate and execute a safe read-only SQL query against allowed non-PII views."""
    safe_sql = validate_safe_sql(query)
    con = get_safe_readonly_connection()
    return con.execute(safe_sql).df()


def answer_question(question: str, *, table_reader=None) -> dict[str, Any]:
    """Answer analytical questions deterministically from verified project outputs or safe SQL."""
    q = question.strip()
    q_low = q.lower()

    # Direct safe SQL mode if user starts with SQL: or SELECT / WITH
    if q_low.startswith("sql:") or re.match(r"^(select|with)\b", q_low):
        if table_reader is not None:
            raise ValueError("Custom SQL is unavailable in the public dashboard.")
        raw_sql = q[4:].strip() if q_low.startswith("sql:") else q
        df = execute_safe_sql(raw_sql)
        return {
            "mode": "Safe Read-Only SQL",
            "answer": f"Executed read-only query and returned {len(df)} row(s).",
            "evidence_sql": validate_safe_sql(raw_sql),
            "data": df,
        }

    def read(name):
        if table_reader is not None:
            return table_reader(name)
        if name == "store_night_calendar":
            return pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")
        return pd.read_csv(OUTPUTS_DIR / f"{name}.csv")

    answers = read("business_answers")
    ue = read("unit_economics")
    city_perf = read("city_performance")
    exp_sum = read("experiment_summary")
    exp_wk = read("experiment_weekly")

    if "profitable" in q_low or "margin" in q_low and "city" not in q_low and "worst" not in q_low:
        night_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(True))].iloc[0]
        day_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(False))].iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"**No — overall night orders are currently unprofitable after store fixed costs.** "
                f"Post-launch night orders generate positive variable margin of **{format_inr(night_row['variable_cm_per_order_inr'])}/order** "
                f"({format_inr(night_row['variable_margin_inr'])} total), but after deducting **{format_inr(night_row['night_store_cost_inr'])}** "
                f"in night store operating costs (`₹2,300` × 896 store-nights), net contribution margin is "
                f"**{format_inr(night_row['contribution_margin_inr'])}** (**{format_inr(night_row['cm_per_order_inr'])}/order**), "
                f"compared to **+{format_inr(day_row['cm_per_order_inr'])}/order** for daytime orders."
            ),
            "evidence_sql": "SELECT day_part, delivered_orders, contribution_margin_per_order_inr FROM Q06;",
            "data": ue[ue["segment_type"] == "day_part"][
                ["segment_value", "delivered_orders", "variable_cm_per_order_inr", "night_store_cost_inr", "cm_per_order_inr"]
            ],
        }

    if "worst" in q_low or ("which city" in q_low and ("margin" in q_low or "night" in q_low)):
        city_night = city_perf[city_perf["is_night"].eq(True)].sort_values("cm_per_order_inr")
        worst = city_night.iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"**{worst['city']}** has the most negative contribution margin per night order at "
                f"**{format_inr(worst['cm_per_order_inr'])}/order** (total night loss **{format_inr(worst['contribution_margin_inr'])}** "
                f"across **{int(worst['delivered_orders']):,}** orders), closely followed by Gurugram (`-₹50.65/order`). "
                f"By contrast, Bengaluru (`-₹1.77/order`) and Mumbai (`-₹9.41/order`) are close to break-even."
            ),
            "evidence_sql": "sql/business_questions/q07_worst_night_city.sql",
            "data": city_night[["city", "delivered_orders", "variable_cm_per_order_inr", "night_store_cost_inr", "cm_per_order_inr"]],
        }

    if "repeat" in q_low:
        q8 = answers[answers["question_number"] == "Q08"].iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": f"The post-launch night repeat rate is **{q8['computed_answer']}** — {q8['business_interpretation']}",
            "evidence_sql": q8["sql_query"],
            "data": answers[answers["question_number"] == "Q08"][["question_number", "computed_answer", "business_interpretation"]],
        }

    if "store operation" in q_low or "store cost" in q_low or "fixed cost" in q_low:
        night_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(True))].iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"Night store operations cost **₹2,300 per eligible store-night**, totaling "
                f"**{format_inr(night_row['night_store_cost_inr'])}** across **16 night-enabled stores × 56 nights (896 store-nights)** "
                f"post-launch, or **{format_inr(night_row['night_store_cost_inr'] / night_row['delivered_orders'])}/night order**."
            ),
            "evidence_sql": "SELECT COUNT(*) AS store_nights, SUM(night_store_cost_inr) AS total_cost FROM store_night_calendar;",
            "data": read("store_night_calendar")
            .groupby("city", as_index=False)
            .agg(eligible_store_nights=("store_id", "count"), night_orders=("night_delivered_orders", "sum"), total_store_cost_inr=("night_store_cost_inr", "sum")),
        }

    if "free delivery" in q_low or "experiment" in q_low or "lift" in q_low or "novelty" in q_low:
        ord_r = exp_sum[exp_sum["metric"] == "Night orders per assigned user"].iloc[0]
        vcm_r = exp_sum[exp_sum["metric"] == "Night variable CM per assigned user (INR, pre-fixed)"].iloc[0]
        w16 = exp_wk[exp_wk["week"] == 16].iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"**Yes on order volume (+{ord_r['lift_pct']:.2f}%), No on profitability ({vcm_r['lift_pct']:.2f}%) or sustained habit.** "
                f"Free delivery lifted 8-week night orders per assigned user from `{ord_r['control']:.4f}` to `{ord_r['free_delivery']:.4f}` "
                f"(p = `{ord_r['p_value']:.2e}`), but decayed from `+36.57%` in Week 9 to **`{w16['orders_lift_pct']:.2f}%` in Week 16** (p = `{w16['orders_p_value']:.3f}`), "
                f"while reducing variable CM per assigned user from `{format_inr(vcm_r['control'])}` to `{format_inr(vcm_r['free_delivery'])}`."
            ),
            "evidence_sql": "sql/business_questions/q12_experiment_lift.sql",
            "data": exp_wk[["week", "free_delivery_orders_per_user", "control_orders_per_user", "orders_lift_pct", "orders_p_value", "var_cm_per_user_diff_inr"]],
        }

    if "forecast" in q_low or "next week" in q_low or "demand" in q_low:
        fc_path = OUTPUTS_DIR / "demand_forecast.csv"
        if table_reader is None and not fc_path.exists():
            return {
                "mode": "Deterministic Metric Router",
                "answer": "Forecast data is not available yet. Run `src/forecasting.py` first.",
                "evidence_sql": "N/A",
                "data": pd.DataFrame(),
            }
        fc = read("demand_forecast")
        w17 = fc.iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"Using the selected **{w17['model']}** model, the historical Week 17 projection "
                f"(`{w17['week_start']}` to `{w17['week_end']}`) was **{w17['forecast_orders']:,.1f} night orders** "
                f"(95% PI: `{w17['pi_95_low']:,.1f}` to `{w17['pi_95_high']:,.1f}`), compared to the 7-day moving average baseline of `{w17['baseline_ma7_orders']:,.1f}`."
                " The source data end on 2026-11-22, so Weeks 17–20 are a historical projection, not a current forecast."
            ),
            "evidence_sql": "SELECT * FROM demand_forecast;",
            "data": fc,
        }

    if "investigate" in q_low or "which stores" in q_low or "store" in q_low:
        store_df = read("store_unit_economics")
        night_stores = store_df[(store_df["night_enabled"]) & (store_df["is_night"])].sort_values("contribution_margin_inr")
        worst3 = night_stores.head(3)
        names = ", ".join(f"{r['store_id']} ({r['city']}: {format_inr(r['contribution_margin_inr'])})" for _, r in worst3.iterrows())
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"Management should investigate the lowest-volume night-enabled stores where fixed costs overwhelm variable margin, "
                f"led by **{names}**."
            ),
            "evidence_sql": "SELECT store_id, city, delivered_orders, contribution_margin_inr, cm_per_order_inr FROM store_unit_economics WHERE is_night ORDER BY contribution_margin_inr;",
            "data": night_stores[["store_id", "city", "delivered_orders", "variable_cm_per_order_inr", "night_store_cost_inr", "contribution_margin_inr", "cm_per_order_inr"]],
        }

    if "daytime" in q_low or "halo" in q_low or "day order" in q_low:
        cb = read("customer_behaviour")
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                "Night adopters and non-night customers place virtually identical post-launch daytime orders per customer "
                f"(`{cb.iloc[0]['post_day_orders_per_user']:.4f}` vs `{cb.iloc[1]['post_day_orders_per_user']:.4f}`), "
                "and the randomized free-delivery experiment showed no statistically significant daytime difference "
                "(observed difference +0.0326 orders/user, p = 0.275; this does not prove the effect is exactly zero)."
            ),
            "evidence_sql": "data/outputs/customer_behaviour.csv",
            "data": cb,
        }

    if "duplicate" in q_low or "utc" in q_low or "quality" in q_low or "clean" in q_low:
        q10 = answers[answers["question_number"] == "Q10"].iloc[0]
        q11 = answers[answers["question_number"] == "Q11"].iloc[0]
        return {
            "mode": "Deterministic Metric Router",
            "answer": (
                f"Cleaning removed **{q10['computed_answer']}** duplicates and **900** unique test orders (`917` raw), "
                f"and converted **{q11['computed_answer']}** UTC-stamped `legacy_pos` rows to IST."
            ),
            "evidence_sql": "sql/business_questions/q10_duplicate_rows.sql & q11_utc_rows.sql",
            "data": read("cleaning_audit"),
        }

    # Fallback: return verified 12 business questions overview
    return {
        "mode": "Deterministic Metric Router",
        "answer": (
            "I can answer questions about **night profitability**, **worst cities/stores**, **repeat rates**, "
            "**store operating costs**, **free-delivery experiment & novelty decay**, **daytime halo behaviour**, "
            "**4-week demand forecast**, or **data quality**. You can also run a safe read-only SQL query prefixed with `SQL:`."
        ),
        "evidence_sql": "SELECT question_number, business_question, computed_answer FROM business_answers;",
        "data": answers[["question_number", "business_question", "computed_answer", "units"]],
    }
