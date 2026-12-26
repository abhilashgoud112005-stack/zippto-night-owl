# AGENTS.md — Zippto Night Owl Project Rules & Workflow

## Project Scope
- **Project**: Zippto Night Owl: Profitability & Customer Growth Analysis (India AI Open Round 2, Data Analyst).
- **Objective**: Determine whether midnight-to-4 AM grocery delivery across four cities should continue, be modified, or be discontinued using reproducible data analysis and statistical evidence.

## Immutable Source-of-Truth Rules
1. Never modify files inside `data/raw/`. Treat `data/raw/README.md`, `data/raw/questions.md`, `data/raw/cost_sheet.json`, and `data/raw/cost_rider_by_hour.csv` as the canonical specification.
2. Never fabricate metrics, test results, business conclusions, AI mistakes, or Git history.
3. Never hardcode answers to the 12 business questions; compute every answer from reproducible code and DuckDB SQL queries.
4. Keep raw datasets untouched and write all cleaned/derived artifacts to `data/processed/` or `data/outputs/`.
5. Never expose credentials or API keys in code, configs, or logs.

## Official Analytical Definitions
- **Night window**: `00:00` inclusive to `04:00` exclusive IST. Everything else is **day**.
- **Launch boundary**: `28 September 2026, 00:00 IST` (night delivery launched in Week 9; raw data spans 16 weeks starting `3 August 2026`).
- **Eligible orders**: Use cleaned, **delivered** orders for business metrics. Remove duplicates, fix city spellings, exclude test orders, and normalize mixed UTC/IST timestamps to IST.
- **Refunds**: Separate negative rows linked by `order_id` (`status = REFUNDED`). Do not drop valid refund rows as duplicates.
- **Net GMV**: Delivered GMV minus refunded GMV.
- **Net revenue**: `0.22 * (GMV - discount) + delivery_fee` (per `data/raw/cost_sheet.json`).
- **Packaging cost**: `₹7.0` per order.
- **Night store operating cost**: `₹2,300.0` per eligible night-enabled store-night (00:00–04:00 IST) since launch, including store-nights with zero orders.
- **Rider cost**: Read from `data/raw/cost_rider_by_hour.csv` by IST order hour.
- **Document ambiguities first**: Before implementing rules around refund treatment, experiment denominators, cost allocation, or observation-window boundaries, explicitly document them.

## Engineering & BI Standards
- Stack: Python, Pandas, NumPy, DuckDB SQL, Streamlit, Plotly, SciPy, Statsmodels, Scikit-learn, Pytest.
- Keep functions small, modular, and readable. Avoid unnecessary abstractions.
- Validate joins, duplicate removal, timezone conversions, refund linkage, cost reconciliation, and experiment denominators with automated checks and Pytest tests.
- Dashboard must run on Streamlit Community Cloud without requiring login, using a clean enterprise theme (white/soft-grey canvas, dark navy navigation, teal accents, red/green financial indicators, Indian currency formatting).

## 10-Phase Development Workflow
Do not proceed from one phase to the next without explicit user approval:
1. Phase 1: Project initialization
2. Phase 2: Dataset exploration and profiling
3. Phase 3: Data cleaning and validation
4. Phase 4: SQL business questions and unit economics
5. Phase 5: Experiment analysis
6. Phase 6: Interactive dashboard
7. Phase 7: Bonus analytics
8. Phase 8: Business report and CFO memo
9. Phase 9: AI judgment, testing and quality assurance
10. Phase 10: Deployment and submission preparation
