# AI Usage Log — Zippto Night Owl

This log documents where AI assisted, how outputs were independently verified, and every genuine mistake, caveat, or limitation encountered during development. All entries reflect actual observed tool outputs.

---

## Phase 1: Project Initialization

| Area | AI Assistance | Independent Verification | Real Mistakes / Limitations Encountered |
| :--- | :--- | :--- | :--- |
| Workspace & raw data verification | Inspected workspace layout, read official specs, and moved the 9 official files into `data/raw/`. | Verified exact CSV row counts (`340,249` orders, `42,000` customers, `42,000` experiment assignments, `28` stores, `240` riders, `24` hourly costs) and SHA-256 hashes before/after moving. | Initial `read_file` calls targeting `data/raw/...` failed because the competition archive extracted flat into the root directory rather than `data/raw/`. |
| Git initialization | Searched PATH and standard Windows install locations for `git.exe`. | Confirmed via `where.exe git` and filesystem checks that Git is not installed locally. | Could not run `git init`; logged as an environment limitation requiring Git installation before GitHub submission. |
| Project scaffolding & venv | Drafted `AGENTS.md`, `README.md`, `requirements.txt`, `pyproject.toml`, `.gitignore`, `.env.example`, `src/config.py`. | Created `.venv` (Python 3.13.0), installed packages, and ran `pytest` (`4 passed in 3.81s`). | Initial sandboxed `pip install` failed with `Errno 11001 getaddrinfo failed` due to network isolation; retried outside sandbox and succeeded. |

## Phase 2 & 3: Profiling, Cleaning & Validation

| Area | AI Assistance | Independent Verification | Real Mistakes / Limitations Encountered |
| :--- | :--- | :--- | :--- |
| Mixed-format timestamp parsing | Wrote `parse_created_at_ist()` separating `legacy_pos` (UTC `Z`) and `app` (IST). | Verified cross-system duplicate pairs match to the exact second (`+05:30`) and pre-launch demand curves align at `06:00 IST`. | Initial inline Pandas `to_datetime` call failed with `ValueError` on mixed ISO formats (`T...Z` vs space separator) under Pandas 3.1 until `format="ISO8601"` was added. |
| Markdown table formatting | Generated `reports/data_profile.md` via `src/profiling.py`. | Executed `python -m src.profiling` and `pytest tests/test_profiling.py`. | Initial run failed with `ModuleNotFoundError: No module named 'tabulate'` when calling `df.to_markdown()`. Replaced with a dependency-free `df_to_markdown()` helper in `src/config.py`. |
| Refund linkage & deduplication | Discovered `-R` suffix on `REFUNDED` `order_id`s (`Oxxxxxxx-R`), separated refunds before deduplicating, and reconciled `340,249` raw rows. | Verified `100%` (`10,005/10,005`) refund linkage, `0` orphans, `3,702` duplicates removed, and `316,981` delivered orders via `tests/test_cleaning.py` (`1 passed`). | Naive `drop_duplicates()` on raw columns would have missed `2,569` cross-system/spelling duplicates; naive `order_id` linkage without stripping `-R` initially reported `10,005` false orphan refunds during exploration before inspecting `order_id` format. |

## Phase 4: SQL Business Questions & Unit Economics

| Area | AI Assistance | Independent Verification | Real Mistakes / Limitations Encountered |
| :--- | :--- | :--- | :--- |
| DuckDB SQL suite & unit economics | Authored `sql/business_questions/q01..q12.sql`, `src/metrics.py`, `src/economics.py`, and `src/run_queries.py`. | Cross-checked all 12 SQL answers against independent Pandas calculations and verified Day+Night/City/Store reconciliation (`tests/test_economics.py`, `tests/test_business_queries.py`: `3 passed`). | (1) DuckDB `read_csv_auto` inferred raw `created_at` as `TIMESTAMPTZ`, breaking `created_at LIKE '%Z'` in `q11_utc_rows.sql` until `types={'created_at': 'VARCHAR'}` was enforced in `src/metrics.py`. (2) `~ue["is_night"]` in `test_economics.py` raised `TypeError` on `object` dtype containing `NaN`; fixed with `.eq(False)`. |

## Phase 5: A/B Experiment Analysis

| Area | AI Assistance | Independent Verification | Real Mistakes / Limitations Encountered |
| :--- | :--- | :--- | :--- |
| ITT metrics, balance & novelty | Built `src/experiment.py` with SRM, covariate balance, two-proportion z-tests, user-level & cluster-aware bootstraps (`seed=42`), and weekly lift. | Reconciled weekly order counts (`29,343`), `42,000` denominators, and Q12 lift (`+14.86%`) in `tests/test_experiment.py` (`1 passed`). | Initial `test_experiment.py` asserted all 7 baseline balance checks would have `p >= 0.05`. Actual data showed `p < 0.05` on `signup_tenure` (`SMD=-0.0256`) and `had_pre_order` (`SMD=+0.0306`) due to `n=42,000` statistical power; updated reporting and test threshold to practical balance (`|SMD| < 0.05`). |

## Phase 6, 7 & 8: Dashboard, Bonus Analytics & Reports

| Area | AI Assistance | Independent Verification | Real Mistakes / Limitations Encountered |
| :--- | :--- | :--- | :--- |
| Streamlit 8-page BI app | Built `app/main.py`, `app/components/`, and 8 page renderers with shared `compute_kpis()`. | Executed `tests/test_dashboard.py` using Streamlit `AppTest` across all 8 pages (`2 passed`). | Initial `AppTest.from_file("app/main.py")` failed with `FileNotFoundError` because Streamlit resolves relative paths from `tests/`; fixed using `PROJECT_ROOT / "app" / "main.py"`. |
| Bonus analytics | Built `src/customer_behaviour.py`, `src/forecasting.py`, and `src/ask_data.py`. | Verified chronological holdout split, non-negative forecasts, and SQL injection/PII guards in `tests/test_forecasting.py` and `tests/test_ask_data.py` (`4 passed`). | Constant weekly uncertainty interval across Weeks 17–20 assumes stationary forecast variance; documented in `docs/known_limitations.md`. |
| PDF report export | Built `src/build_reports.py` generating MD, HTML, and PDF for CFO memo and final report. | Verified all generated files exist with non-zero sizes (`cfo_memo.pdf`, `final_report.pdf`). | Headless Edge (`--headless`) timed out at 60s; switched `export_pdf_via_browser()` to Chrome `--headless=new` with a clean timeout fallback. |

## Items Requiring Human Review

- Final business sign-off on pausing/restructuring Gurugram & Hyderabad night operations vs consolidating to 1–2 hub stores.
- Initializing Git in a writable checkout, recording genuine work, and authorizing public GitHub + Streamlit Community Cloud deployment.
- Confirming dataset redistribution terms before pushing `data/raw/` or `data/processed/` to a public GitHub repository.

## Final review

Codex found an unsupported claim of permanent margin erosion in the experiment panel. Eight weeks cannot establish permanence. The panel now reports the test period and flags longer-term uncertainty. A subsequent automated run passed all 21 tests, including independent cost and refund checks. The earlier Git diagnosis was outdated. Git is available but initialization was denied.

## Final verification — 25 December 2026

- An audit found that the conditional ratio-metric p-values used bootstrap-tail proportions from a distribution centered on the observed effect. Replaced those p-values with customer-level delta-method tests while retaining customer-cluster bootstrap confidence intervals; added a regression assertion for the method and prevented extreme p-values from underflowing to an exact zero.
- The Ask the Data SQL view previously exposed order-level fields and relation validation did not enforce the advertised view allowlist. It now exposes grouped metrics without order/customer identifiers and rejects unapproved/system relations, comma joins, comments, and additional DuckDB file-reader functions. Regression tests cover these cases.
- Forecast selection previously ranked models on the same 14-day window used to report accuracy. Model selection now uses three chronological seven-day folds from the first 42 days, with the final 14 days reserved for a separate test. The dashboard warns that Weeks 17–20 (`23 Nov–20 Dec 2026`) are historical as of this log date because the supplied data stop on `22 Nov 2026`.
- Corrected report/dashboard wording: a nonsignificant daytime estimate is not described as an exactly zero effect, and paid-fee city break-even is labeled as a static-volume scenario rather than demonstrated profitability. Added `docs/interview_questions.md` with 40 project-grounded questions and answers.
- Regrouped the eight existing page renderers into the requested six main navigation pages, keeping city/store detail and Ask the Data in contextual tabs. The six-page AppTest and full suite passed.
- Ran `python run_pipeline.py` successfully from the nine raw files. Final full suite after all changes: `21 passed` in `33.50s`. Expanded `tests/test_business_queries.py` to independently cross-check all 12 SQL answers against Python/raw data.
- No files were published externally. Dataset redistribution rights and approval to publish to GitHub or Streamlit Community Cloud still require human review.

## Authentication and persistent storage — 25 December 2026

- Added Supabase Auth email/password sign-up and sign-in; passwords are handled by Supabase and never stored in dashboard code. The app fails closed if auth settings are missing. A bypass is allowed only when both `ZIPPTO_AUTH_DISABLED=true` and `ZIPPTO_ENV=test` are explicitly set; production cannot use it.
- Added `supabase/schema.sql` for a minimal profile table with row-level security and a trigger. The application uses only the Supabase project URL and public anon/publishable key; no service-role key is required or included.
- Added a persistent local DuckDB artifact generated at the end of `run_pipeline.py`; dashboard loaders now read materialized analytics tables from it. The DB lives under ignored `data/processed/` and was not uploaded externally.
- Installed `supabase` in the local virtual environment and added the dependency to `requirements.txt`. No Supabase project credentials were present, so live signup/sign-in could not be verified and the local browser currently displays the secure setup gate. The user must configure `.streamlit/secrets.toml` from the example before creating accounts.
- Verified auth denial/bypass rules and DB contents, then ran the full suite: `28 passed` in `37.12s`. Vercel cannot directly host this Streamlit server; the README documents the compatible hosting path and the re-platform requirement if Vercel is mandatory.
