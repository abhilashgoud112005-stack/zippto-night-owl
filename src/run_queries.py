"""Phase 4: Execute all 12 official DuckDB SQL queries and export verified answers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from src.config import OUTPUTS_DIR, REPORTS_DIR, SQL_DIR, df_to_markdown, ensure_directories
from src.metrics import format_inr, get_duckdb_connection


@dataclass(frozen=True)
class BusinessQuestionSpec:
    number: str
    filename: str
    question: str
    filters_and_definitions: str


QUESTION_SPECS: list[BusinessQuestionSpec] = [
    BusinessQuestionSpec(
        "Q01",
        "q01_delivered_orders.sql",
        "How many delivered orders are there after cleaning (all 16 weeks)?",
        "Cleaned DELIVERED orders, duplicates & is_test=True excluded, all 16 weeks (2026-08-03 to 2026-11-22 IST).",
    ),
    BusinessQuestionSpec(
        "Q02",
        "q02_net_gmv_by_city.sql",
        "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
        "Post-launch (>= 2026-09-28 00:00 IST) delivered orders; Net GMV = delivered GMV - linked refunded GMV.",
    ),
    BusinessQuestionSpec(
        "Q03",
        "q03_night_order_share.sql",
        "What share of orders since launch are night orders (%)?",
        "Post-launch delivered orders; Night = 00:00 inclusive to 04:00 exclusive IST.",
    ),
    BusinessQuestionSpec(
        "Q04",
        "q04_average_order_value.sql",
        "What is the average order value (GMV) of night orders and of day orders since launch?",
        "Post-launch delivered orders; AOV = SUM(gmv) / COUNT(*) by day part.",
    ),
    BusinessQuestionSpec(
        "Q05",
        "q05_on_time_delivery.sql",
        "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?",
        "Post-launch delivered orders; on-time = delivered_minutes <= promised_minutes.",
    ),
    BusinessQuestionSpec(
        "Q06",
        "q06_contribution_margin.sql",
        "What is the contribution margin per order for night and for day orders since launch?",
        "Net revenue = 0.22*(GMV - discount) + delivery_fee; minus rider cost, ₹7 packaging, and full ₹2,300/store-night across all 896 eligible store-nights.",
    ),
    BusinessQuestionSpec(
        "Q07",
        "q07_worst_night_city.sql",
        "Which city has the most negative contribution margin per night order?",
        "Post-launch night delivered orders + full city store-night operating costs (4 night stores * 56 nights * ₹2,300 per city).",
    ),
    BusinessQuestionSpec(
        "Q08",
        "q08_night_repeat_rate.sql",
        "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?",
        "Post-launch night delivered orders grouped by customer_id.",
    ),
    BusinessQuestionSpec(
        "Q09",
        "q09_refund_rate.sql",
        "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?",
        "Post-launch delivered orders; refunded GMV attributed to original order's day/night window.",
    ),
    BusinessQuestionSpec(
        "Q10",
        "q10_duplicate_rows.sql",
        "How many duplicate order rows did you remove?",
        "Raw orders.csv duplicate order_id rows across all 340,249 rows (3,579 order duplicates + 123 refund duplicates = 3,702 total).",
    ),
    BusinessQuestionSpec(
        "Q11",
        "q11_utc_rows.sql",
        "How many raw rows have timestamps stamped in UTC?",
        "Raw orders.csv rows from legacy_pos (all end with 'Z').",
    ),
    BusinessQuestionSpec(
        "Q12",
        "q12_experiment_lift.sql",
        "Experiment: how many night orders per assigned user did free-delivery and control place since launch, and what is the % lift?",
        "Intention-to-treat across all 42,000 assigned users (including 0-order users); lift = (free_delivery / control - 1) * 100.",
    ),
]


def _format_answer_and_interpretation(q_num: str, df: pd.DataFrame) -> tuple[str, str, str]:
    """Extract concise computed answer, units, and grounded interpretation from SQL result."""
    if q_num == "Q01":
        r = df.iloc[0]
        ans = f"{int(r['delivered_orders_all_16_weeks']):,}"
        units = "delivered orders"
        interp = (
            f"{int(r['delivered_orders_pre_launch']):,} pre-launch (Weeks 1-8) and "
            f"{int(r['delivered_orders_post_launch']):,} post-launch (Weeks 9-16)."
        )
    elif q_num == "Q02":
        parts = [f"#{int(r['city_rank'])} {r['city']}: {format_inr(r['net_gmv_inr'])}" for _, r in df.iterrows()]
        ans = "; ".join(parts)
        units = "INR (ranked 1-4)"
        interp = f"{df.iloc[0]['city']} leads post-launch net GMV."
    elif q_num == "Q03":
        r = df.iloc[0]
        ans = f"{r['night_order_share_pct']:.2f}%"
        units = "percent of post-launch delivered orders"
        interp = f"{int(r['night_orders']):,} night orders out of {int(r['post_launch_delivered_orders']):,} post-launch delivered orders."
    elif q_num == "Q04":
        n_row = df[df["day_part"].str.startswith("Night")].iloc[0]
        d_row = df[df["day_part"].str.startswith("Day")].iloc[0]
        ans = f"Night: {format_inr(n_row['aov_gross_gmv_inr'])}; Day: {format_inr(d_row['aov_gross_gmv_inr'])}"
        units = "INR per delivered order (gross GMV)"
        diff = float(n_row["aov_gross_gmv_inr"]) - float(d_row["aov_gross_gmv_inr"])
        interp = f"Night baskets are {format_inr(abs(diff))} {'smaller' if diff < 0 else 'larger'} than daytime baskets on average."
    elif q_num == "Q05":
        n_row = df[df["day_part"].str.startswith("Night")].iloc[0]
        d_row = df[df["day_part"].str.startswith("Day")].iloc[0]
        ans = f"Night: {n_row['on_time_pct']:.2f}%; Day: {d_row['on_time_pct']:.2f}%"
        units = "percent delivered within promised minutes"
        interp = "On-time rates compare actual minutes with the promise for each order."
    elif q_num == "Q06":
        n_row = df[df["day_part"].str.startswith("Night")].iloc[0]
        d_row = df[df["day_part"].str.startswith("Day")].iloc[0]
        ans = f"Night: {format_inr(n_row['contribution_margin_per_order_inr'])}; Day: {format_inr(d_row['contribution_margin_per_order_inr'])}"
        units = "INR contribution margin per delivered order"
        interp = (
            f"Night loses {format_inr(abs(n_row['total_contribution_margin_inr']))} overall after ₹20.61L in store fixed costs, "
            f"while Day generates {format_inr(d_row['total_contribution_margin_inr'])}."
        )
    elif q_num == "Q07":
        r = df.iloc[0]
        ans = f"{r['city']} ({format_inr(r['cm_per_night_order_inr'])}/night order)"
        units = "city & INR per night order"
        interp = (
            f"{r['city']} has the lowest night order volume ({int(r['night_orders']):,}), "
            f"magnifying fixed store costs across {int(r['eligible_store_nights'])} store-nights."
        )
    elif q_num == "Q08":
        r = df.iloc[0]
        ans = f"{r['night_repeat_rate_pct']:.2f}%"
        units = "percent of night customers"
        interp = f"{int(r['repeat_night_customers']):,} of {int(r['night_customers']):,} night customers placed 2+ night orders post-launch."
    elif q_num == "Q09":
        n_row = df[df["day_part"].str.startswith("Night")].iloc[0]
        d_row = df[df["day_part"].str.startswith("Day")].iloc[0]
        ans = f"Night: {n_row['refund_rate_gmv_pct']:.2f}%; Day: {d_row['refund_rate_gmv_pct']:.2f}%"
        units = "percent of gross GMV refunded"
        interp = "Refund intensity is materially higher on night orders than daytime orders."
    elif q_num == "Q10":
        r = df.iloc[0]
        ans = f"{int(r['total_duplicate_rows_removed']):,} total ({int(r['non_refund_duplicate_rows_removed']):,} orders + {int(r['refund_duplicate_rows_removed']):,} refunds)"
        units = "duplicate rows"
        interp = "Count duplicate IDs separately within each stream."
    elif q_num == "Q11":
        r = df.iloc[0]
        ans = f"{int(r['utc_stamped_rows']):,}"
        units = "raw rows"
        interp = f"All legacy_pos records ({r['utc_share_pct']:.2f}% of raw rows) carry trailing 'Z' UTC timestamps."
    elif q_num == "Q12":
        fd = df[df["experiment_group"] == "free_delivery"].iloc[0]
        ct = df[df["experiment_group"] == "control"].iloc[0]
        ans = (
            f"free_delivery: {fd['night_orders_per_assigned_user']:.4f}; "
            f"control: {ct['night_orders_per_assigned_user']:.4f}; "
            f"lift: +{fd['lift_vs_control_pct']:.2f}%"
        )
        units = "night orders per assigned user & % lift"
        interp = "Free delivery increased night order frequency across the full 42,000-user ITT population."
    else:
        ans, units, interp = str(df.to_dict(orient="records")), "", ""
    return ans, units, interp


def run_all_business_queries() -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Execute all 12 official SQL files via DuckDB and export summary answers + markdown."""
    ensure_directories()
    con = get_duckdb_connection(include_raw_orders=True)
    answer_rows: list[dict[str, Any]] = []
    raw_results: dict[str, pd.DataFrame] = {}

    for spec in QUESTION_SPECS:
        sql_path = SQL_DIR / spec.filename
        sql_text = sql_path.read_text(encoding="utf-8")
        res_df = con.execute(sql_text).df()
        raw_results[spec.number] = res_df
        ans, units, interp = _format_answer_and_interpretation(spec.number, res_df)
        answer_rows.append(
            {
                "question_number": spec.number,
                "business_question": spec.question,
                "computed_answer": ans,
                "units": units,
                "sql_file": f"sql/business_questions/{spec.filename}",
                "filters_and_definitions": spec.filters_and_definitions,
                "business_interpretation": interp,
                "sql_query": sql_text.strip(),
            }
        )

    answers_df = pd.DataFrame(answer_rows)
    answers_df.to_csv(OUTPUTS_DIR / "business_answers.csv", index=False)

    sections = ["# Phase 4 Business Questions — Verified DuckDB Answers\n"]
    sections.append(
        df_to_markdown(
            answers_df[
                ["question_number", "business_question", "computed_answer", "units", "business_interpretation"]
            ]
        )
    )
    sections.append("\n---\n")
    for _, row in answers_df.iterrows():
        q_df = raw_results[row["question_number"]]
        sections.append(f"## {row['question_number']}: {row['business_question']}\n")
        sections.append(f"- **Answer:** {row['computed_answer']} ({row['units']})")
        sections.append(f"- **Filters & Definitions:** {row['filters_and_definitions']}")
        sections.append(f"- **Interpretation:** {row['business_interpretation']}")
        sections.append(f"- **SQL File:** `{row['sql_file']}`\n")
        sections.append(df_to_markdown(q_df))
        sections.append(f"\n```sql\n{row['sql_query']}\n```\n")

    (REPORTS_DIR / "business_answers.md").write_text("\n".join(sections), encoding="utf-8")
    return answers_df, raw_results


if __name__ == "__main__":
    df_ans, _ = run_all_business_queries()
    for _, r in df_ans.iterrows():
        print(f"{r['question_number']}: {r['computed_answer']}")
