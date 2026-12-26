# Zippto Night Owl: Profitability & Customer Growth Analysis

**Local launch on Windows**

Double-click Start-Zippto.cmd in Windows File Explorer. Keep the terminal open. The launcher checks the server and opens the default browser using the first available port from 8501 through 8511. If the browser does not open, copy the full address printed after "Zippto is ready" into Edge or Chrome. An older localhost bookmark may use a different port. Press Ctrl+C in the terminal to stop.

**Competition description**

Zippto Night Owl measures whether midnight grocery delivery pays for itself in four cities.  
Python and DuckDB reconcile sales and costs, while a Streamlit dashboard compares delivery fees across 42,000 assigned customers.  
Do not expand night operations as-is; stop default free delivery, test paid pricing in a limited pilot, and pause or consolidate stores without demonstrated positive contribution.

---

## Business Problem & Objectives

Zippto launched midnight-to-4 AM (`00:00–04:00 IST`) delivery across 16 of its 28 dark stores in Week 9 (`28 September 2026`). Finance suspected night operations lose money, while Growth believed night delivery and a `₹0` free-delivery promotion build long-term customer habits. This repository delivers reproducible cleaning, SQL reporting, unit-economics reconciliation, statistical experiment analysis, forecasting, and an interactive BI dashboard.

## Main Verified Findings

- **Data Quality:** Cleaned `340,249` raw rows to `316,981` delivered orders across `16` weeks (`3,702` duplicate `order_id`s removed, `900` unique QA test rows excluded, `102,224` UTC `legacy_pos` timestamps converted to IST, `10,005` `-R` refunds linked 1:1 to delivered orders, `13` city variants standardized to `4` cities).
- **Unit Economics:** Post-launch night orders (`29,343`, `16.89%` share) earn **`+₹48.71/order`** in variable margin, but **`₹20,60,800`** in store fixed costs (`₹2,300` × `896` store-nights) yield **`-₹21.52/order`** (`-₹6,31,513` total) vs **`+₹97.17/order`** daytime. Bengaluru (`-₹1.77/order`) and Mumbai (`-₹9.41/order`) are near break-even, while Hyderabad (`-₹52.14/order`) and Gurugram (`-₹50.65/order`) generate `83.8%` of losses.
- **Experiment:** Waiving the `₹25` delivery fee lifted eight-week night orders/user by `+14.86%` (`p = 1.66e-10`) while reducing variable contribution/user by `30.96%`. Week 16 lift was `-0.03%` (95% interval `-7.39%` to `+7.57%`), so the final-week effect is uncertain. Paid-fee break-even figures are static-volume scenarios, not measured city outcomes.
- **Daytime Halo & Forecast:** The randomized daytime difference was not statistically significant (`p = 0.275`), which does not prove a zero effect. The Weeks 17–20 forecast covers `23 November–20 December 2026`; as of `25 December 2026`, it is historical, not a current forecast.

## Dashboard Features (`app/main.py`)

6 main pages (`Executive Overview`, `Profitability`, `Customer Insights`, `Experiment Analysis`, `Forecast & Ask the Data`, `Data Quality and Methodology`). Profitability keeps unit economics and city/store drill-downs in tabs; Forecast & Ask combines the forecast with the deterministic assistant. Persistent global filters include city, hour band, week, and experiment group, with reset, downloads, and aggregate-only read-only SQL.

## Technology Stack

Python 3.13, Pandas, NumPy, DuckDB, PyArrow, Streamlit, Plotly, SciPy, Statsmodels, Scikit-learn, Pytest.

## Repository Structure

```text
├── app/                     # 6-page Streamlit BI dashboard with contextual tabs (main.py, components/, pages/)
├── data/
│   ├── raw/                 # Immutable competition CSV/JSON/MD inputs
│   ├── processed/           # Cleaned Parquet tables & store_night_calendar.parquet
│   └── outputs/             # Verified CSV/Parquet summaries & SQL answers
├── docs/                    # Data dictionary, CFO memo, AI log, testing, walkthrough & 40 interview Q&A
├── reports/                 # Final report & CFO memo (MD, HTML, PDF) + Plotly HTML figures
├── sql/business_questions/  # 12 executable DuckDB SQL files (q01..q12)
├── src/                     # Modular analytics pipeline
├── tests/                   # 28 automated Pytest checks
├── .streamlit/config.toml   # Enterprise light theme & headless server config
├── run_pipeline.py          # Single reproducible pipeline entry point
└── requirements.txt         # Compatible Python dependencies
```

## Quickstart & Reproducible Commands

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_pipeline.py
pytest -v
streamlit run app/main.py
```

### Public judge dashboard

Use the [deployment checklist](docs/submission.md) to enable the no-login competition view with a separately hosted, checksum-verified private snapshot. Public mode uses the six dashboard pages and preset analytical queries. The public source tree must never contain the database.

### Internal sign-up, authentication and database

The dashboard is protected by Supabase email/password authentication. New users register from **Create account**; if email confirmation is enabled in Supabase Auth, they confirm the message before signing in. The dashboard does not store passwords. Apply [supabase/schema.sql](supabase/schema.sql) in the Supabase SQL Editor to create a minimal user-profile table protected by row-level security.

For local use, copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml`, then set the Supabase project URL and **publishable/anon key** from your Supabase project. Never put a service-role key in the app, commit real secrets, or send keys in chat. For Streamlit Community Cloud, add these values under the app's **Secrets** settings instead of adding a secrets file to Git.

`python run_pipeline.py` also builds `data/processed/zippto_analytics.duckdb`, a persistent local DuckDB database containing the processed analytics and output tables. The dashboard reads from that database. The database and source records remain excluded from Git by `.gitignore`; no external dataset upload is performed by this project.

**Vercel note:** this repository is a Streamlit server, not a Vercel-supported ASGI/WSGI application or frontend. Vercel's Python runtime serves functions and does not provide the persistent Streamlit server/WebSocket lifecycle this dashboard requires. Use Streamlit Community Cloud (after reviewing data and access permissions) or request a frontend/API re-platform for Vercel. Do not deploy the current app to Vercel expecting it to run.

Individual modules can also be run directly (`python -m src.profiling`, `src.cleaning`, `src.economics`, `src.run_queries`, `src.experiment`, `src.customer_behaviour`, `src.forecasting`, `src.build_reports`).

## Deployment and submission

Follow [submission checklist](docs/submission.md). The source repository excludes data by default. Restore the nine official files in data/raw before running the pipeline. For analytical caveats see [known limitations](docs/known_limitations.md).

For interview preparation, see [docs/interview_questions.md](docs/interview_questions.md) and [docs/walkthrough_guide.md](docs/walkthrough_guide.md).
