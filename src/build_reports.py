"""Phase 8: Generate reproducible CFO memo and final competition report (MD, HTML, PDF)."""

from __future__ import annotations

import html
import re
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DATA_DIR, PROJECT_ROOT, REPORTS_DIR, df_to_markdown, ensure_directories
from src.metrics import format_inr


def _md_table_to_html(lines: list[str]) -> str:
    """Convert GitHub-style pipe table lines into a styled HTML table."""
    if len(lines) < 2:
        return ""
    headers = [c.strip() for c in lines[0].strip("|").split("|")]
    body_rows = []
    for row_line in lines[2:]:
        cells = [c.strip() for c in row_line.strip("|").split("|")]
        body_rows.append(cells)
    th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    trs = []
    for cells in body_rows:
        tds = "".join(f"<td>{html.escape(c)}</td>" for c in cells)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def markdown_to_styled_html(md_text: str, title: str, one_page: bool = False) -> str:
    """Convert structured Markdown report to clean, print-ready corporate HTML."""
    lines = md_text.splitlines()
    out_parts: list[str] = []
    i = 0
    in_code = False
    code_buf: list[str] = []
    in_ul = False

    def close_ul() -> None:
        nonlocal in_ul
        if in_ul:
            out_parts.append("</ul>")
            in_ul = False

    def format_inline(text: str) -> str:
        esc = html.escape(text)
        esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
        esc = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", esc)
        return esc

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            close_ul()
            if not in_code:
                in_code = True
                code_buf = []
            else:
                in_code = False
                out_parts.append(f"<pre><code>{html.escape(chr(10).join(code_buf))}</code></pre>")
            i += 1
            continue

        if in_code:
            code_buf.append(line)
            i += 1
            continue

        if line.strip().startswith("|") and i + 1 < len(lines) and "---" in lines[i + 1]:
            close_ul()
            tbl_lines = [line]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i])
                i += 1
            out_parts.append(_md_table_to_html(tbl_lines))
            continue

        stripped = line.strip()
        if not stripped:
            close_ul()
            i += 1
            continue

        if stripped == "---":
            close_ul()
            out_parts.append("<hr />")
        elif stripped.startswith("### "):
            close_ul()
            out_parts.append(f"<h3>{format_inline(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            close_ul()
            if stripped.startswith("## 15. "):
                out_parts.append('<section class="memo">')
            elif stripped.startswith("## 16. "):
                out_parts.append("</section>")
            out_parts.append(f"<h2>{format_inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            close_ul()
            out_parts.append(f"<h1>{format_inline(stripped[2:])}</h1>")
        elif stripped.startswith("- ") or re.match(r"^\d+\.\s+", stripped):
            if not in_ul:
                out_parts.append("<ul>")
                in_ul = True
            content = re.sub(r"^(-\s+|\d+\.\s+)", "", stripped)
            out_parts.append(f"<li>{format_inline(content)}</li>")
        else:
            close_ul()
            out_parts.append(f"<p>{format_inline(stripped)}</p>")
        i += 1

    close_ul()
    page_css = "@page { size: A4; margin: 14mm; }" if one_page else "@page { size: A4; margin: 18mm; }"
    body_html = "\n".join(out_parts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{html.escape(title)}</title>
<style>
{page_css}
body {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: #172334;
    background: #FFFFFF;
    max-width: 960px;
    margin: 0 auto;
    padding: 24px 28px;
    line-height: 1.5;
    font-size: {'11.5px' if one_page else '13.5px'};
}}
h1 {{ color: #142338; border-bottom: 2px solid #087F8C; padding-bottom: 6px; font-size: {'18px' if one_page else '24px'}; }}
h2 {{ color: #142338; margin-top: 20px; border-bottom: 1px solid #E2E8F0; padding-bottom: 4px; font-size: {'13.5px' if one_page else '17px'}; }}
h3 {{ color: #087F8C; margin-top: 14px; font-size: {'12px' if one_page else '14.5px'}; }}
table {{ width: 100%; border-collapse: collapse; margin: 10px 0 16px 0; font-size: {'10.5px' if one_page else '12px'}; }}
th {{ background: #142338; color: #FFFFFF; text-align: left; padding: 6px 8px; }}
td {{ border-bottom: 1px solid #E2E8F0; padding: 5px 8px; vertical-align: top; }}
tr:nth-child(even) td {{ background: #F8FAFC; }}
code {{ background: #F1F5F9; padding: 1px 4px; border-radius: 3px; font-size: 0.9em; }}
pre {{ background: #0F172A; color: #E2E8F0; padding: 10px 12px; border-radius: 6px; overflow-x: auto; font-size: 11px; }}
pre code {{ background: transparent; color: inherit; padding: 0; }}
hr {{ border: none; border-top: 1px solid #CBD5E1; margin: 16px 0; }}
ul {{ margin: 6px 0 10px 18px; }}
li {{ margin-bottom: 4px; }}
@media print {{
 body {{ padding:0; print-color-adjust:exact; overflow-wrap:anywhere }}
 pre {{ white-space:pre-wrap; overflow:visible }}
 th,td {{ padding:3px; font-size:10px }}
 tr {{ break-inside:avoid }}
 h1,h2,h3 {{ break-after:avoid }}
 .memo {{ break-before:page; break-after:page; font-size:10.8px; line-height:1.27 }}
 .memo p, .memo ul {{ margin:5px 0 }}
 .memo ul {{ padding-left:20px }}
 {'body {font-size:11px;line-height:1.28} h2 {margin-top:10px} p {margin:6px 0}' if one_page else ''}
 .memo h1 {{ font-size:18px }}
 .memo h2 {{ font-size:14px; margin-top:12px }}
}}
</style>
</head>
<body>
{body_html}
</body>
</html>"""


def export_pdf_via_browser(html_path: Path, pdf_path: Path) -> bool:
    """Attempt headless Edge or Chrome PDF export without extra Python dependencies."""
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    ]
    browser = next((p for p in reversed(candidates) if p.exists()), None)
    if browser is None:
        return False
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            cmd.insert(1, f"--user-data-dir={profile}")
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            return res.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_mtime >= html_path.stat().st_mtime
    except (subprocess.TimeoutExpired, OSError):
        return False


def build_all_reports() -> dict[str, Path]:
    """Build CFO memo and comprehensive competition final report from verified outputs."""
    ensure_directories()

    answers = pd.read_csv(OUTPUTS_DIR / "business_answers.csv")
    ue = pd.read_csv(OUTPUTS_DIR / "unit_economics.csv")
    city_perf = pd.read_csv(OUTPUTS_DIR / "city_performance.csv")
    store_ue = pd.read_csv(OUTPUTS_DIR / "store_unit_economics.csv")
    be_df = pd.read_csv(OUTPUTS_DIR / "breakeven_analysis.csv")
    sens_df = pd.read_csv(OUTPUTS_DIR / "refund_margin_sensitivity.csv")
    exp_sum = pd.read_csv(OUTPUTS_DIR / "experiment_summary.csv")
    exp_wk = pd.read_csv(OUTPUTS_DIR / "experiment_weekly.csv")
    exp_bal = pd.read_csv(OUTPUTS_DIR / "experiment_balance.csv")
    cb_df = pd.read_csv(OUTPUTS_DIR / "customer_behaviour.csv")
    cb_tests = pd.read_csv(OUTPUTS_DIR / "customer_behaviour_tests.csv")
    fc_eval = pd.read_csv(OUTPUTS_DIR / "forecast_model_evaluation.csv")
    fc_wk = pd.read_csv(OUTPUTS_DIR / "demand_forecast.csv")
    audit_df = pd.read_csv(OUTPUTS_DIR / "cleaning_audit.csv")
    dq_df = pd.read_csv(OUTPUTS_DIR / "data_quality_issues.csv")
    ds_sum = pd.read_csv(OUTPUTS_DIR / "dataset_summary.csv")

    night_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(True))].iloc[0]
    day_row = ue[(ue["segment_type"] == "day_part") & (ue["is_night"].eq(False))].iloc[0]
    city_night = city_perf[city_perf["is_night"].eq(True)].sort_values("cm_per_order_inr")

    ord_row = exp_sum[exp_sum["metric"] == "Night orders per assigned user"].iloc[0]
    vcm_user = exp_sum[exp_sum["metric"] == "Night variable CM per assigned user (INR, pre-fixed)"].iloc[0]
    vcm_ord = exp_sum[exp_sum["metric"] == "Night variable CM per delivered order (INR, pre-fixed, conditional)"].iloc[0]
    conv_row = exp_sum[exp_sum["metric"] == "Night conversion rate (>=1 night order)"].iloc[0]
    w9 = exp_wk[exp_wk["week"] == 9].iloc[0]
    w16 = exp_wk[exp_wk["week"] == 16].iloc[0]

    # One-Page CFO Memo
    cfo_md = f"""# Executive Decision Memo — Zippto Night Owl

**To:** Chief Financial Officer, Zippto  
**From:** Night Owl analyst  
**Subject:** Night Owl Delivery Financial Performance & Recommended Path Forward  
**Reporting Window:** Weeks 9–16 Post-Launch (`28 September 2026 – 22 November 2026 IST`, 8 weeks / 56 nights)

## Recommended Decision

**Do not expand Night Owl as currently operated. End the `₹0` delivery subsidy and run a time-bounded paid-fee pilot in Bengaluru and Mumbai, while pausing or consolidating Gurugram and Hyderabad unless store-level economics improve. The current data do not establish that either pilot city is profitable at the paid fee.**

## Three Quantified Pieces of Supporting Evidence

1. **Fixed store operating costs—not variable order economics—cause the `-₹6.32L` night loss, concentrated in two under-scale cities.**  
   Post-launch night orders (`{int(night_row['delivered_orders']):,}`, `16.89%` of orders) generate positive variable contribution margin of **`+{format_inr(night_row['variable_cm_per_order_inr'])}/order`** (`{format_inr(night_row['variable_margin_inr'])}` total), but **`{format_inr(night_row['night_store_cost_inr'])}`** in night store fixed costs (`₹2,300` × `896` store-nights) pull net contribution margin to **`{format_inr(night_row['contribution_margin_inr'])}`** (`{format_inr(night_row['cm_per_order_inr'])}/order`, vs `+{format_inr(day_row['cm_per_order_inr'])}/order` daytime). Bengaluru (`44.96` orders/store-night, `-₹1.77/order`) and Mumbai (`40.06`, `-₹9.41/order`) are close to break-even (`46.6–47.9`), whereas Hyderabad (`-₹52.14/order`) and Gurugram (`-₹50.65/order`) drive **`83.8%` (`-₹5.29L`)** of total night losses at `<50%` of break-even density.
2. **Free night delivery increased orders but reduced variable contribution; its Week 16 effect is uncertain.**  
    Across all `42,000` randomized users (ITT), waiving the `₹25` delivery fee raised 8-week night orders/user by `+14.86%` (`0.7467` vs `0.6501`, `p = 1.66e-10`) without significantly lifting conversion (`21.53%` vs `21.18%`, `p = 0.377`). Weekly lift declined from **`+{w9['orders_lift_pct']:.2f}%`** in Week 9 to **`{w16['orders_lift_pct']:.2f}%`** in Week 16 (95% CI `{w16['orders_lift_ci_low_pct']:.2f}%` to `{w16['orders_lift_ci_high_pct']:.2f}%`, `p = {w16['orders_p_value']:.3f}`); the final-week interval includes negative and positive effects, so it does not establish a zero effect. Variable CM/user was `{format_inr(vcm_user['control'])}` in control vs `{format_inr(vcm_user['free_delivery'])}` with free delivery (`{vcm_user['lift_pct']:.2f}%`). At control pricing, the break-even threshold falls to `37.1` orders/store-night; **this is a static-volume scenario**, not measured city-level paid-fee profitability, because actual demand may change when the fee changes.
3. **The study found no statistically significant daytime spillover, not proof of no halo.**  
    Night adopters (`8,968` users) averaged `3.4391` post-launch daytime orders vs `3.4373` for non-night customers (`p = 0.960`; this is observational). In the randomized comparison, the estimated daytime difference was `+0.0326` orders/user (`3.4539` vs `3.4213`, `p = 0.275`), which is not statistically significant.

## Key Financial & Operational Risks

- **Demand sensitivity to restoring ₹25 fee:** The experiment observed `14.86%` more night orders/user under free delivery than control, but that estimate does not guarantee a future response to fee changes. Measure paid-fee demand and contribution in the proposed pilot; use store-specific break-even thresholds for any consolidation decision.
- **Higher night refund intensity:** Night refund rate is `2.72%` of GMV vs `1.81%` daytime (`+50%` relative), indicating fulfillment/quality friction that needs operational root-cause review.
- **Short observation horizon:** Only 8 post-launch weeks exist; long-term retention (>8 weeks) and seasonal demand shifts remain unmeasured.

## Recommended Next Actions (Next 30 Days)

1. Stop offering `₹0` delivery as the default. Test the `₹25` fee in a controlled, time-bounded pilot and measure demand and contribution together.
2. Use Bengaluru and Mumbai as pilot candidates, not as proven profitable markets; monitor each store-night against its own break-even volume and measured paid-fee demand.
3. Pause or consolidate Gurugram and Hyderabad night coverage unless a measured store-level plan reaches positive contribution after fixed costs.
"""

    cfo_md_path = PROJECT_ROOT / "docs" / "cfo_memo.md"
    cfo_md_path.write_text(cfo_md, encoding="utf-8")
    cfo_html_path = REPORTS_DIR / "cfo_memo.html"
    cfo_html_path.write_text(markdown_to_styled_html(cfo_md, "Zippto Night Owl — CFO Decision Memo", one_page=True), encoding="utf-8")
    cfo_pdf_path = REPORTS_DIR / "cfo_memo.pdf"
    export_pdf_via_browser(cfo_html_path, cfo_pdf_path)

    # Full Business Report
    night_stores_tbl = store_ue[(store_ue["night_enabled"]) & (store_ue["is_night"])].sort_values("contribution_margin_inr")
    q_table = answers[["question_number", "business_question", "computed_answer", "units", "sql_file"]]
    sql_blocks = "\n".join(
        f"### {r['question_number']}: {r['business_question']}\n"
        f"- **Answer:** {r['computed_answer']} ({r['units']})\n"
        f"- **File:** `{r['sql_file']}`\n\n"
        f"```sql\n{r['sql_query']}\n```\n"
        for _, r in answers.iterrows()
    )

    final_md = f"""# Zippto Night Owl: Financial Viability and Customer Growth Assessment

## 1. Executive Summary

Zippto launched midnight-to-4 AM (`00:00–04:00 IST`) grocery delivery across 16 of its 28 dark stores in four cities on `28 September 2026`. Over the 8 post-launch weeks (`29,343` night orders), Night Owl delivered `80.31%` on-time performance and positive variable unit economics (`+₹48.71` per order), yet posted a net contribution loss of **`-₹6,31,513.43` (`-₹21.52` per order)** after **`₹20,60,800.00`** in fixed night store operating costs. A randomized experiment found more night orders but lower variable contribution under free delivery. Week 16's estimated order lift was `-0.03%` with a 95% interval spanning `-7.39%` to `+7.57%`; the data do not establish that the treatment effect was exactly zero. The randomized daytime difference was not statistically significant (`p = 0.275`), which is not proof of no halo. Zippto should **avoid expansion as-is, test the paid fee in a limited pilot, and pause or consolidate stores that cannot demonstrate positive contribution after fixed costs**.

## 2. Business Problem

Leadership faced two competing hypotheses: Finance suspected night delivery destroys unit profitability under ₹58/order rider costs and ₹2,300/store-night staffing overhead, while Growth hypothesized that night availability—and free night delivery—builds sticky multi-order customer habits across both night and daytime windows.

## 3. Dataset Overview

{df_to_markdown(ds_sum)}

## 4. Data Quality Findings

{df_to_markdown(dq_df)}

## 5. Cleaning Methodology & Raw-to-Processed Reconciliation

{df_to_markdown(audit_df)}

## 6. Analytical Definitions

- **Night Window:** `00:00` inclusive to `04:00` exclusive IST (`Asia/Kolkata`); all other hours are Day.
- **Launch Boundary:** `28 September 2026, 00:00 IST` (Week 9 of the 16-week span `2026-08-03` to `2026-11-22`).
- **Eligible Orders:** Cleaned, deduplicated `DELIVERED` non-test orders (`316,981` orders).
- **Refund Linkage:** `10,005` unique `REFUNDED` rows (`Oxxxxxxx-R`) linked 1:1 to delivered orders and attributed to the original order's city, hour band, and launch cohort.
- **Net GMV:** Delivered GMV minus linked refunded GMV.
- **Official Net Revenue & Contribution Margin:** `Net Revenue = 0.22 * (GMV - discount) + delivery_fee`; `Contribution Margin = Net Revenue - rider_cost - ₹7 packaging - ₹2,300/eligible store-night`.

## 7. Answers to All 12 Official Business Questions

{df_to_markdown(q_table)}

## 8. Executable DuckDB SQL Queries

{sql_blocks}

## 9. Unit Economics Analysis

{df_to_markdown(ue[['segment_type', 'segment_value', 'delivered_orders', 'gross_gmv_inr', 'net_gmv_inr', 'net_revenue_inr', 'rider_cost_inr', 'packaging_cost_inr', 'night_store_cost_inr', 'variable_cm_per_order_inr', 'cm_per_order_inr']].round(2))}

### Refund Treatment Sensitivity

{df_to_markdown(sens_df)}

### Store-Night Break-Even Analysis

{df_to_markdown(be_df)}

## 10. City and Store Profitability

### City-Level Night Performance

{df_to_markdown(city_night[['city', 'delivered_orders', 'net_gmv_inr', 'on_time_pct', 'refund_rate_gmv_pct', 'variable_cm_per_order_inr', 'night_store_cost_inr', 'contribution_margin_inr', 'cm_per_order_inr']].round(2))}

### Night-Enabled Store Profitability (`16` Stores)

{df_to_markdown(night_stores_tbl[['store_id', 'city', 'delivered_orders', 'net_gmv_inr', 'variable_cm_per_order_inr', 'night_store_cost_inr', 'contribution_margin_inr', 'cm_per_order_inr']].round(2))}

## 11. Experiment Methodology

- **Design:** Intention-to-treat (ITT) evaluation over the full `42,000` assigned users (`21,098` `free_delivery` paying `₹0` night delivery fee vs `20,902` `control` paying `₹25`).
- **Randomization Balance:** SRM (`50.23%` vs `49.77%`, `p = 0.339`), city mix (`p = 0.492`), pre-launch orders (`p = 0.826`), and pre-launch GMV (`p = 0.534`) are balanced; all covariate `|SMD| <= 0.0306`.
- **Inference:** Two-proportion z-tests for rates, user-level bootstrap (2,000 draws, seed 42) and Welch t-tests for user-level outcomes, and customer-cluster bootstrap for order-level ratio metrics (`AOV`, `CM/order`).

{df_to_markdown(exp_bal)}

## 12. Statistical Findings & Weekly Novelty Decay

{df_to_markdown(exp_sum)}

### Weekly Lift & Variable Margin Trajectory (Weeks 9–16)

{df_to_markdown(exp_wk)}

## 13. Customer Behaviour (Daytime Halo Investigation)

{df_to_markdown(cb_df)}

{df_to_markdown(cb_tests)}

## 14. Bonus Demand Forecast & Ask the Data Functionality

### Four-Week Night Demand Forecast (Rolling Validation + Final Test)

Model selection uses three rolling 7-day validation folds drawn from the first 42 days. The final 14 days are held out for a separate accuracy check. The forecast itself covers Weeks 17–20 (`2026-11-23` through `2026-12-20`); as of `2026-12-25` that period has passed, so it is a historical projection, not a current forward forecast. No later actual data were supplied.

{df_to_markdown(fc_eval)}

{df_to_markdown(fc_wk)}

### Ask the Data Assistant

Implemented in `src/ask_data.py` with a deterministic verified-metric router and a safe read-only DuckDB SQL mode (`SELECT`/`WITH` only, allowlisted relations, aggregate order view, customer/order identifiers excluded, `LIMIT 50`).

## 15. One-Page CFO Memo & Business Recommendations

{cfo_md}

## 16. Risks and Limitations

- **Observation horizon:** Only 8 post-launch weeks (`2026-09-28` to `2026-11-22`) exist; longer-term retention and seasonality are unobserved.
- **Refund-discount interaction:** `275` refunded orders had refund amounts exceeding `gmv - discount` (`0` exceeded gross `gmv`); sensitivity analysis (`-₹2.83/order` night impact) leaves conclusions unchanged.
- **Multiple testing:** Secondary endpoints are reported alongside primary ITT endpoints without multiplicity adjustment, though primary economic and order-frequency p-values (`< 1e-10`) remain robust.
- **Forecast structural assumptions:** The historical forecast does not model pricing changes, store closures, or city-level demand shifts. The final 14-day test is short, and the reported horizon is no longer future relative to the report date.

## 17. AI Assistance and Verification Summary

AI helped draft SQL, pipeline code and the dashboard. Python checks independently recomputed costs, refund matches and assignment rates against the analytical outputs. An AI-generated panel called the margin decline permanent. Only eight weeks were observed, so the revised panel limits the conclusion to that period. See `docs/ai_usage_log.md`.

## 18. Reproducibility Instructions

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python run_pipeline.py
pytest -v
streamlit run app/main.py
```
"""

    final_md_path = REPORTS_DIR / "final_report.md"
    final_md_path.write_text(final_md, encoding="utf-8")
    final_html_path = REPORTS_DIR / "final_report.html"
    final_html_path.write_text(
        markdown_to_styled_html(final_md, "Zippto Night Owl: Financial Viability and Customer Growth Assessment"),
        encoding="utf-8",
    )
    final_pdf_path = REPORTS_DIR / "final_report.pdf"
    export_pdf_via_browser(final_html_path, final_pdf_path)

    return {
        "cfo_memo_md": cfo_md_path,
        "cfo_memo_html": cfo_html_path,
        "cfo_memo_pdf": cfo_pdf_path,
        "final_report_md": final_md_path,
        "final_report_html": final_html_path,
        "final_report_pdf": final_pdf_path,
    }


if __name__ == "__main__":
    outs = build_all_reports()
    for k, p in outs.items():
        print(f"{k}: {p} (exists={p.exists()}, bytes={p.stat().st_size if p.exists() else 0})")
