"""Build printable reports from the same extracts used by the dashboard."""
from html import escape
from pathlib import Path
import pandas as pd
from src.metrics import format_inr as money

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"


def read(name):
    return pd.read_csv(ROOT / "data/outputs" / (name + ".csv"))


def sections():
    overall, day, n = [r for _, r in read("unit_economics").head(3).iterrows()]
    cities = read("city_performance").query("is_night == True").sort_values("cm_per_order_inr")
    stores = read("store_unit_economics").query("is_night").sort_values("contribution_margin_inr")
    e = read("experiment_summary").set_index("metric")
    volume = e.loc["Night orders per assigned user"]
    margin = e.loc["Night variable CM per assigned user (INR, pre-fixed)"]
    weeks = read("experiment_weekly")
    forecast = read("demand_forecast").iloc[0]
    qa = read("business_answers")
    audit = read("cleaning_audit")
    count = n.night_store_cost_inr / 2300
    memo = [
        "To the Chief Financial Officer, Zippto",
        "Subject • Night Owl delivery performance | 28 September – 22 November 2026",
        "Keep a smaller pilot and retain the paid fee. Freeze expansion until each retained store covers its overnight operating cost.",
        "## What the eight weeks show",
        f"1. The {n.delivered_orders:,} night deliveries lost {money(abs(n.contribution_margin_inr))} in total. Each contributed {money(n.variable_cm_per_order_inr)} before store costs, but lost {money(abs(n.cm_per_order_inr))} after them. Day deliveries earned {money(day.cm_per_order_inr)} each.",
        f"2. Only {(stores.contribution_margin_inr>0).sum()} of {len(stores)} stores earned a positive night contribution. Even the best, {stores.iloc[-1].store_id}, earned just {money(stores.iloc[-1].contribution_margin_inr)} over the full period.",
        f"3. Waiving delivery fees lifted orders per assigned user by {volume.lift_pct:.2f}% but reduced variable contribution by {money(-margin.abs_diff)} per assigned user. The extra orders did not pay for the waiver.",
        "## Next decision",
        f"Review {stores.iloc[0].store_id} first. Test consolidating nearby coverage for four weeks with matched comparison areas. Track total contribution across day and night, on-time rates and refunds. Stop the trial if service deteriorates.",
        "Savings depend on whether staffing costs can actually be avoided. Eight weeks cannot establish lifetime value or how many customers would move orders to daytime."
    ]
    yield "CFO memo", memo
    yield "Can midnight delivery pay for itself?", [
        f"Across four cities, night demand accounted for {n.night_order_share_pct:.2f}% of deliveries after launch. The service generated positive variable contribution in aggregate. Store staffing and operations absorbed more than it earned.",
        "## From sales to contribution",
        "Revenue equals 22% of delivered gross merchandise value (GMV) less discounts on that same base, plus delivery fees. Deduct hourly rider charges and ₹7 packaging per delivery, then charge ₹2,300 for each enabled store-night including idle nights.",
        " | ".join(["Post-launch", "Day", "Night"]),
        *[f"{label} | {money(day[key])} | {money(n[key])}" for label,key in [
            ("Net revenue","net_revenue_inr"),("Riders","rider_cost_inr"),("Packaging","packaging_cost_inr"),("Variable contribution","variable_margin_inr"),("Store operations","night_store_cost_inr"),("Contribution","contribution_margin_inr")]],
        "## How far from break-even?",
        f"Across {count:.0f} eligible store-nights, demand averaged {n.delivered_orders/count:.1f} deliveries. At the current mix, each store needs {2300/n.variable_cm_per_order_inr:.1f} deliveries per night on average to break even. This assumes unchanged rider costs and capacity.",
        f"Net GMV subtracts linked refunds. The official revenue formula uses gross GMV. Adjusting the goods margin for refunds would bring night contribution to {money(read('refund_margin_sensitivity').iloc[1].sensitivity_refund_adj_cm_per_order_inr)} per order.",
        f"Day and night together contributed {money(overall.contribution_margin_inr)}. This does not measure company profit or the incremental impact of launch."
    ]
    yield "Where losses concentrate", [
        "## Night loss per order • longer bars indicate larger losses",
        *[f"{r.city} | {money(r.cm_per_order_inr)} | "+'█'*round(22*abs(r.cm_per_order_inr)/cities.cm_per_order_inr.abs().max()) for r in cities.itertuples()],
        "## Store results • lowest total contribution first",
        "Store | City | Deliveries | Contribution | Per order",
        *[f"{r.store_id} | {r.city} | {r.delivered_orders:,} | {money(r.contribution_margin_inr)} | {money(r.cm_per_order_inr)}" for r in stores.itertuples()],
        "Prioritize avoidable losses. A closure that transfers demand to an overloaded store could increase delivery times and refunds."
    ]
    for start in (0, 6):
        rows = []
        for r in qa.iloc[start:start+6].itertuples():
            rows.extend(["## "+r.question_number+"   "+r.business_question, r.computed_answer, "SQL • "+r.sql_file])
        yield "Business questions "+str(start+1)+"–"+str(start+6), rows
    yield "Free delivery bought frequency", [
        f"The experiment assigned {weeks.iloc[0].free_delivery_assigned:,} users to free delivery and {weeks.iloc[0].control_assigned:,} to control. The intention-to-treat comparison keeps users with zero orders. Assignment balance checks found small differences in prior participation and signup tenure.",
        "## Free delivery minus control",
        "Outcome | Free | Paid | Difference | 95% interval",
        *[f"{label} | {r.free_delivery:.4f} | {r.control:.4f} | {r.abs_diff:+.4f} | {r.ci_95_low:.4f} to {r.ci_95_high:.4f}" for label,r in [("Conversion (%)",e.iloc[0]),("Orders/user",volume),("Variable ₹/user",margin)]],
        "Conversion differences use percentage points and a two-proportion test. The interval includes zero. For orders and contribution, user-level bootstrap intervals exclude zero and Welch tests give p < 0.001 for both.",
        "## Weekly lift in orders per assigned user",
        "Week | Lift | 95% interval",
        *[f"{r.week} | {r.orders_lift_pct:+.2f}% | {r.orders_lift_ci_low_pct:.2f}% to {r.orders_lift_ci_high_pct:.2f}%" for r in weeks.itertuples()],
        "The early lift faded by the last week. Novelty is one possible explanation. Weekly comparisons are exploratory.",
        f"Of {n.unique_customers:,} night buyers, {n.repeat_customers:,} returned at night. These buyers averaged {read('customer_behaviour').iloc[0].pre_day_orders_per_user:.2f} day orders before launch and {read('customer_behaviour').iloc[0].post_day_orders_per_user:.2f} after. Self-selection limits causal conclusions about substitution."
    ]
    yield "Evidence and reproducibility", [
        "## Data quality",
        f"The 16 weeks beginning 3 August 2026 cover orders, customers, stores, riders, assignment and costs. Start with {audit.iloc[0].records_in:,} rows. Separate refunds before deduplicating each stream by normalized ID. Remove {audit.iloc[4].records_removed_or_split:,} tests and {audit.iloc[5].records_removed_or_split:,} cancellations. Link negative refunds to their original delivery and standardize city spellings.",
        "Convert UTC timestamps to IST and localize unmarked local times before assigning dates. Night starts at midnight and excludes 04:00. Launch begins at midnight on 28 September. Use delivered orders unless measuring raw quality.",
        "## Staffing outlook",
        f"{forecast.model} projects {forecast.forecast_orders:,.0f} orders for {forecast.week_start} through {forecast.week_end} (approximate 95% range {forecast.pi_95_low:,.0f}–{forecast.pi_95_high:,.0f}). This historical projection assumes unchanged coverage.",
        "Model | Daily MAE | WAPE",
        *[f"{r.model} | {r.mae_daily:.2f} | {r.wape_pct:.2f}%" for r in read("forecast_model_evaluation").itertuples()],
        "The final 14 days form a short holdout. A change to delivery fees or coverage requires a new forecast.",
        "## Audit trail",
        "Install requirements.txt with pip, place the nine original files in data/raw and run python run_pipeline.py followed by python -m pytest. Run streamlit run app/main.py for interactive filters. Ask the Data uses deterministic routing to approved metrics.",
        "AI assisted with code and drafting. Check the SQL paths on the question pages, the reconciliation tests and docs/ai_usage_log.md. Confirm cost avoidability with operations before acting."
    ]


STYLE = """<meta charset="utf-8"><title>Zippto | Night Owl</title><style>
@page{size:A4;margin:0}body{background:#e7eff3;color:#172f47;margin:0;font:11pt/1.43 'Segoe UI',sans-serif}
section{max-width:210mm;box-sizing:border-box;background:white;margin:auto;padding:16mm;break-after:page}
section:last-child{break-after:auto}header,h2{color:#006c67}header{border-bottom:3px solid;padding-bottom:10px;letter-spacing:2px;font-weight:bold}
h1{font-size:23pt;line-height:1.15}h2{font-size:13pt;margin:17px 0 4px}p{margin:5px 0 11px}
small{color:#476379}table{width:100%;border-collapse:collapse;font-size:10pt}td{padding:4px;border-bottom:1px solid #cddde2}
tr:first-child{color:#006c67;font-weight:bold}tr:nth-child(even){background:#eff7f6}
@media print{body{background:white;print-color-adjust:exact}}</style>"""


def page(title, lines, index):
    html = f"<section><header>ZIPPTO &nbsp; / &nbsp; NIGHT OWL &nbsp; • &nbsp; {index:02}</header><h1>{escape(title)}</h1>"
    table = False
    for line in lines:
        cells = line.split(" | ")
        if len(cells) > 1 and not line.startswith("Subject"):
            if not table:
                html += "<table>"
            table = True
            html += "<tr>"+"".join("<td>"+escape(c)+"</td>" for c in cells)+"</tr>"
        else:
            if table:
                html += "</table>"
                table = False
            tag = "h2" if line.startswith("## ") else "small" if line.startswith("SQL") else "p"
            html += f"<{tag}>{escape(line.removeprefix('## '))}</{tag}>"
    return html + ("</table>" if table else "") + "</section>"


if __name__ == "__main__":
    md, html = [], []
    for i,(title,lines) in enumerate(sections(),1):
        md.append("# "+title+"\n\n"+"\n\n".join(lines))
        html.append(page(title,lines,i))
        if i == 1:
            (ROOT/"docs/cfo_memo.md").write_text(md[0],"utf8")
            (OUT/"cfo_memo.html").write_text(STYLE+html[0],"utf8")
    (OUT/"final_report.md").write_text("\n\n".join(md),"utf8")
    (OUT/"final_report.html").write_text(STYLE+"".join(html),"utf8")
