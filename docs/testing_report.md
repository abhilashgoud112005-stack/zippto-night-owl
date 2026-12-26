# Testing & Quality Assurance Report — Zippto Night Owl

**Execution Command:** `.\.venv\Scripts\python.exe -m pytest -q`  
**Latest Run Result:** **28 passed, 0 failed, 0 skipped** (`37.12s`, Python 3.13, pytest; run on 25 Dec 2026)

## 1. Test Coverage Matrix

| Test File | Scope Covered | Result |
| :--- | :--- | :--- |
| `tests/test_environment.py` | Required package imports, raw file presence (9 files), raw CSV row counts, official cost values | 4 passed |
| `tests/test_profiling.py` | Profiling outputs, raw counts, city mapping, UTC timestamp evidence, refund linkage | 1 passed |
| `tests/test_cleaning.py` | Unique delivery IDs, test exclusion, city normalization, timezone and launch boundaries, refund linkage, store-night ledger | 1 passed |
| `tests/test_economics.py` | INR formatting, day/night and city reconciliation, complete fixed-cost inclusion | 2 passed |
| `tests/test_business_queries.py` | Executes all 12 SQL files and independently cross-checks all 12 with Pandas/raw-source calculations | 1 passed |
| `tests/test_experiment.py` | 42,000-user ITT denominator, weekly order reconciliation, SRM, covariate SMD, Q12 lift/CI and delta-method ratio tests | 1 passed |
| `tests/test_forecasting.py` | Customer cohort totals, three rolling chronological validation folds, separate 42-day/14-day final test, non-negative forecast and 95% intervals | 2 passed |
| `tests/test_ask_data.py` | Deterministic question routes, aggregate-only SQL view, blocked writes, multiple statements, file readers, unapproved relations, comments, and customer IDs | 2 passed |
| `tests/test_auth.py` | Supabase configuration, test-only bypass safeguards, and dashboard denial when auth is not configured | 6 passed |
| `tests/test_database.py` | Persistent DuckDB contains all processed analytics and the 12-answer table | 1 passed |
| `tests/test_dashboard.py` | Streamlit AppTest across all 6 main pages (including contextual tabs), empty filter states, and KPI reconciliation | 2 passed |
| `tests/test_reconciliation.py` | Day/night, city/store/week reconciliation, refund parity, report numbers, ignore rules, and secret scan | 2 passed |
| `tests/test_submission.py` | Required inputs/reports, independent reconciliation, and midnight/launch/04:00 boundaries | 3 passed |

## 2. Independent Reconciliation Summary

- **Raw-to-cleaned:** 316,981 delivered + 8,661 cancelled + 900 unique test + 3,579 duplicate non-refund rows + 10,005 unique refunds + 123 duplicate refund rows = 340,249 raw rows.
- **Financial totals (post-launch):** Day (`₹1,40,30,313.76`) + Night (`-₹6,31,513.43`) = Overall (`₹1,33,98,800.33`) across 173,726 deliveries. City, store (28 stores), and weekly totals reconcile to the same overall amount.
- **Fixed store ledger:** 16 enabled stores × 56 nights × ₹2,300 = ₹20,60,800.00 across 896 eligible store-nights. This period had 0 zero-order store-nights; the calendar retains such costs if they occur in future data.
- **Business questions:** All 12 SQL outputs are independently checked in `tests/test_business_queries.py`, including order averages, on-time rates, city margins, repeat and refund rates, duplicate counts, UTC timestamps, and ITT experiment denominators.

## 3. Forecast Validation

Three rolling seven-day validation folds from the first 42 days select the method. The remaining 14 days are a separate final test window. The selected 7-Day Moving Average recorded 2.38% weekly WAPE on that final test. Weeks 17–20 (`23 Nov–20 Dec 2026`) are historical as of 25 Dec 2026, not a current forecast.

The six-page AppTest rendered without exceptions. The local launcher returned a successful health check. Browser connectivity across managed sessions requires a separate check.

Authentication integration was tested for fail-closed behavior and test-only bypass rules. A live Supabase sign-up/sign-in could not be exercised because no Supabase project URL/key were configured. The running local URL displays the setup-required sign-in gate until those settings are added.