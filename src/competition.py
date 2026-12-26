"""Prepare a private server-side dataset. Never commit or publish this file."""
from src.build_database import DATABASE_PATH
from src.config import load_cost_sheet
import duckdb
import secrets

TABLES = """
store_night_calendar stores breakeven_analysis refund_margin_sensitivity
customer_behaviour customer_night_tiers customer_behaviour_tests experiment_summary
experiment_weekly experiment_balance night_demand_weekly_history demand_forecast
forecast_model_evaluation cleaning_audit data_quality_issues city_normalization_mapping
timestamp_profile refund_profile business_answers unit_economics city_performance
store_unit_economics
""".split()


def build(target=DATABASE_PATH.with_name("competition.duckdb")):
    temp = target.with_suffix(".building.duckdb")
    source = DATABASE_PATH.as_posix().replace("'", "''")
    with duckdb.connect(str(temp)) as con:
        con.execute(f"ATTACH '{source}' AS original (READ_ONLY)")
        for table in TABLES:
            fields = "* EXCLUDE (sample_raw_timestamp)" if table == "timestamp_profile" else "*"
            con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT {fields} FROM original.{table}")
        # Preserve repeat counts without retaining original order or customer IDs.
        con.execute("""
            CREATE OR REPLACE TABLE delivered_orders AS
            SELECT row_number() OVER () AS order_id,
                   dense_rank() OVER (ORDER BY user_token) AS customer_id,
                   city, store_id, week, hour_band, order_hour_ist, is_night,
                   is_post_launch, experiment_group, gmv, net_gmv, discount,
                   delivery_fee, gross_margin_revenue_inr, net_revenue_inr,
                   refund_amount_inr, rider_cost_inr, packaging_cost_inr,
                   variable_margin_inr, is_on_time, night_enabled
            FROM original.delivered_orders
            JOIN (SELECT DISTINCT customer_id, hash(customer_id, ?) AS user_token
                  FROM original.delivered_orders) USING (customer_id)
        """, [secrets.token_hex(16)])
        cs = load_cost_sheet()
        con.execute("""CREATE OR REPLACE TABLE cost_parameters AS SELECT
                    ? AS gross_margin_on_goods, ? AS packaging_cost_per_order,
                    ? AS night_store_cost_per_store_per_night_inr""",
                    [cs.gross_margin_on_goods, cs.packaging_cost_per_order,
                     cs.night_store_cost_per_store_per_night_inr])
        for schema in ("original.", ""):
            row = con.execute(f"SELECT count(*), count(distinct customer_id), round(sum(variable_margin_inr),2) FROM {schema}delivered_orders").fetchone()
            if schema:
                expected = row
            elif row != expected:
                raise ValueError("Competition snapshot does not reconcile")
    temp.replace(target)
    print("Private snapshot prepared", target.name, target.stat().st_size)


if __name__ == "__main__":
    build()
