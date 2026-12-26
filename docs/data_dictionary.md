# Data Dictionary — Zippto Night Owl

Canonical column definitions verified directly from `data/raw/`.

## 1. `orders.csv` (340,249 raw rows)

| Column | Raw Type | Description | Quality / Analytical Notes |
| :--- | :--- | :--- | :--- |
| `order_id` | string | Unique order identifier (`Oxxxxxxx`), test ID (`Txxxxxxx`), or refund ID (`Oxxxxxxx-R`). | Contains 3,702 duplicate rows (exact + cross-system). Refunds link via prefix before `-R`. |
| `customer_id` | string | Customer identifier (`Cxxxxxx`) or `C_TEST_QA`. | `C_TEST_QA` appears on all 917 `is_test=True` rows. |
| `store_id` | string | Store identifier (`S<CITY><NN>`). | 100% valid FK to `stores.csv`. |
| `rider_id` | string | Rider identifier (`R<CITY><NNN>`). | 100% valid FK to `riders.csv`. |
| `city` | string | Raw city name with casing, whitespace, and alias variants. | 13 raw labels map to 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`). |
| `created_at` | string | Order or refund timestamp string. | Mixed timezones: `legacy_pos` is UTC (`...Z`), `app` is IST (`Asia/Kolkata`). |
| `source_system` | string | Originating order capture system (`app` or `legacy_pos`). | Determines timestamp timezone interpretation. |
| `status` | string | Order lifecycle state: `DELIVERED`, `CANCELLED`, or `REFUNDED`. | Business KPIs use cleaned `DELIVERED`; `REFUNDED` rows adjust Net GMV. |
| `gmv` | float | Gross Merchandise Value in INR (negative on `REFUNDED` rows). | `₹1.0` on all test orders; `₹53.51–₹4,088.40` on delivered orders. |
| `discount` | float | Promotional discount applied in INR (`₹0.00–₹75.00`). | Always `0.0` on `REFUNDED` rows. |
| `delivery_fee` | float | Customer delivery fee charged in INR (`₹0`, `₹15`, or `₹25`). | Included in official Net Revenue formula. |
| `promo_code` | string | Promo code (`SAVE15`, `NIGHT15`, or null). | Null on ~82.6% of raw rows. |
| `promised_minutes` | int | Promised delivery SLA (`10` or `15` minutes). | Zero nulls. |
| `delivered_minutes` | float | Actual delivery time in minutes. | Null on all `CANCELLED` and `REFUNDED` rows; 0 nulls on `DELIVERED` rows. |
| `is_test` | bool | QA test transaction flag (`True`/`False`). | `917` test rows excluded from analytical calculations. |

## 2. Dimension & Configuration Tables

- **`customers.csv` (42,000 rows)**: `customer_id` (PK), `city` (4 canonical cities), `signup_date` (`YYYY-MM-DD`).
- **`stores.csv` (28 rows)**: `store_id` (PK), `city` (7 stores per city), `night_enabled` (`True` on 16 stores / 4 per city, `False` on 12 stores).
- **`riders.csv` (240 rows)**: `rider_id` (PK), `city` (60 riders per city).
- **`experiment_assignment.csv` (42,000 rows)**: `customer_id` (PK/FK), `experiment_group` (`free_delivery` or `control`), `assigned_at` (`2026-09-28`).
- **`cost_rider_by_hour.csv` (24 rows)**: `hour` (`0–23` IST, PK), `rider_cost_per_order` (`₹58` for `00:00–03:59`, `₹42` for `04:00–05:59` & `22:00–23:59`, `₹34` for `06:00–21:59`).
- **`cost_sheet.json`**: `gross_margin_on_goods = 0.22`, `packaging_cost_per_order = 7.0`, `night_store_cost_per_store_per_night_inr = 2300.0`.
