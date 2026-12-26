# Zippto Night Owl: Financial Viability and Customer Growth Assessment

## 1. Executive Summary

Zippto launched midnight-to-4 AM (`00:00–04:00 IST`) grocery delivery across 16 of its 28 dark stores in four cities on `28 September 2026`. Over the 8 post-launch weeks (`29,343` night orders), Night Owl delivered `80.31%` on-time performance and positive variable unit economics (`+₹48.71` per order), yet posted a net contribution loss of **`-₹6,31,513.43` (`-₹21.52` per order)** after **`₹20,60,800.00`** in fixed night store operating costs. A randomized experiment found more night orders but lower variable contribution under free delivery. Week 16's estimated order lift was `-0.03%` with a 95% interval spanning `-7.39%` to `+7.57%`; the data do not establish that the treatment effect was exactly zero. The randomized daytime difference was not statistically significant (`p = 0.275`), which is not proof of no halo. Zippto should **avoid expansion as-is, test the paid fee in a limited pilot, and pause or consolidate stores that cannot demonstrate positive contribution after fixed costs**.

## 2. Business Problem

Leadership faced two competing hypotheses: Finance suspected night delivery destroys unit profitability under ₹58/order rider costs and ₹2,300/store-night staffing overhead, while Growth hypothesized that night availability—and free night delivery—builds sticky multi-order customer habits across both night and daytime windows.

## 3. Dataset Overview

| dataset | row_count | column_count | total_missing_cells | exact_duplicate_rows | primary_key_column | unique_primary_keys | repeated_primary_key_rows | memory_mb |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| orders | 340249 | 15 | 299820 | 1133 | order_id | 336547 | 3702 | 59.446 |
| customers | 42000 | 3 | 0 | 0 | customer_id | 42000 | 0 | 1.959 |
| stores | 28 | 3 | 0 | 0 | store_id | 28 | 0 | 0.001 |
| riders | 240 | 2 | 0 | 0 | rider_id | 240 | 0 | 0.007 |
| experiment_assignment | 42000 | 3 | 0 | 0 | customer_id | 42000 | 0 | 2.043 |
| cost_rider_by_hour | 24 | 2 | 0 | 0 | hour | 24 | 0 | 0.0 |

## 4. Data Quality Findings

| issue_id | table | issue_name | affected_rows | pct_of_table | severity | proposed_fix | business_impact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DQ-01 | orders | Exact duplicate rows | 1133 | 0.333 | High | Deduplicate by normalized canonical record / order_id keeping first occurrence. | Inflates order counts, GMV, and variable costs if retained. |
| DQ-02 | orders | Cross-system / city-spelling duplicate order_ids | 2569 | 0.755 | Critical | Normalize timestamps to IST and city names first, then verify zero field discrepancies before deduplicating by order_id. | Simple exact-row drop_duplicates misses 2,569 duplicate transactions synced across app (IST) and legacy_pos (UTC) or city typos. |
| DQ-03 | orders | Mixed UTC and IST timestamps | 102224 | 30.0439 | Critical | Parse legacy_pos timestamps as UTC and convert to Asia/Kolkata; localize app timestamps directly to Asia/Kolkata. | Using raw hours misclassifies ~5.5 hours of daytime orders (e.g. 05:30-09:29 IST -> 00:00-03:59 UTC) into the night window. |
| DQ-04 | orders | Inconsistent city spellings, casing, and trailing whitespace | 102359 | 30.0836 | High | Apply verified CANONICAL_CITY_MAPPING validated against stores.csv. | Splits each city across 3-4 labels (e.g., Mumbai/mumbai/Bombay), breaking city rankings and aggregations. |
| DQ-05 | orders | QA test orders present in production stream | 917 | 0.2695 | High | Exclude rows where is_test=True (all have order_id T..., customer_id C_TEST_QA, gmv=1.0). | Artificial ₹1 orders distort AOV, conversion, and orphan customer FK joins. |
| DQ-06 | orders | Refunds stored as negative GMV rows with -R suffix | 10128 | 2.9766 | Critical | Separate status=REFUNDED, deduplicate by order_id, strip -R to link to delivered order_id, and attribute to original order city/band. | Mixing negative refund rows into order counts lowers AOV and counts refunds as orders; using refund timestamp misattributes 4,303 day/night refunds. |
| DQ-07 | orders | Cancelled orders have null delivered_minutes | 8793 | 2.5843 | Medium | Exclude CANCELLED orders from delivered-order business metrics per official specification (0 nulls remain in DELIVERED). | Prevents inclusion of unfulfilled GMV and undefined delivery times. |
| DQ-08 | orders | Refunded GMV exceeds original (GMV - discount) on discounted orders | 275 | 2.7486 | Low | Compute official Net GMV = delivered GMV - refunded GMV; document discount/refund sensitivity separately. | Refunds are capped at gross GMV (0 exceed GMV) but 275 exceed post-discount order value. |
| DQ-09 | orders | Delivered orders missing delivered_minutes | 0 | 0.0 | Low | No imputation required (0 missing delivered_minutes among DELIVERED orders). | Verified 100% SLA calculation coverage on delivered orders. |

## 5. Cleaning Methodology & Raw-to-Processed Reconciliation

| step | operation | records_in | records_out | records_removed_or_split | notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Load raw orders.csv | 340249 | 340249 | 0 | Immutable raw baseline (102,224 legacy_pos UTC rows + 238,025 app IST rows). |
| 2 | Separate REFUNDED rows from order stream | 340249 | 330121 | 10128 | Preserves negative refund rows (-R suffix) in separate refunds stream. |
| 3 | Deduplicate non-refund order rows by normalized order_id | 330121 | 326542 | 3579 | Removes exact + cross-system (app/legacy_pos) duplicates with identical canonical fields. |
| 4 | Deduplicate REFUNDED rows by normalized order_id | 10128 | 10005 | 123 | Total duplicate rows removed across orders + refunds = 3,579 + 123 = 3,702. |
| 5 | Exclude test orders (is_test = True) | 326542 | 325642 | 900 | Excludes 900 deduplicated C_TEST_QA rows (917 raw rows including 17 duplicates). |
| 6 | Filter to DELIVERED orders (exclude CANCELLED) | 325642 | 316981 | 8661 | Canonical delivered-order analytical table across all 16 weeks. |

## 6. Analytical Definitions

- **Night Window:** `00:00` inclusive to `04:00` exclusive IST (`Asia/Kolkata`); all other hours are Day.
- **Launch Boundary:** `28 September 2026, 00:00 IST` (Week 9 of the 16-week span `2026-08-03` to `2026-11-22`).
- **Eligible Orders:** Cleaned, deduplicated `DELIVERED` non-test orders (`316,981` orders).
- **Refund Linkage:** `10,005` unique `REFUNDED` rows (`Oxxxxxxx-R`) linked 1:1 to delivered orders and attributed to the original order's city, hour band, and launch cohort.
- **Net GMV:** Delivered GMV minus linked refunded GMV.
- **Official Net Revenue & Contribution Margin:** `Net Revenue = 0.22 * (GMV - discount) + delivery_fee`; `Contribution Margin = Net Revenue - rider_cost - ₹7 packaging - ₹2,300/eligible store-night`.

## 7. Answers to All 12 Official Business Questions

| question_number | business_question | computed_answer | units | sql_file |
| --- | --- | --- | --- | --- |
| Q01 | How many delivered orders are there after cleaning (all 16 weeks)? | 316,981 | delivered orders | sql/business_questions/q01_delivered_orders.sql |
| Q02 | What is the net GMV (GMV minus refunds) by city since launch? Rank the cities. | #1 Bengaluru: ₹3,21,23,771.74; #2 Mumbai: ₹2,91,64,027.49; #3 Gurugram: ₹1,70,17,372.66; #4 Hyderabad: ₹1,68,15,852.52 | INR (ranked 1-4) | sql/business_questions/q02_net_gmv_by_city.sql |
| Q03 | What share of orders since launch are night orders (%)? | 16.89% | percent of post-launch delivered orders | sql/business_questions/q03_night_order_share.sql |
| Q04 | What is the average order value (GMV) of night orders and of day orders since launch? | Night: ₹475.08; Day: ₹575.30 | INR per delivered order (gross GMV) | sql/business_questions/q04_average_order_value.sql |
| Q05 | What is the on-time % (delivered within the promised minutes) for night and for day orders since launch? | Night: 80.31%; Day: 66.58% | percent delivered within promised minutes | sql/business_questions/q05_on_time_delivery.sql |
| Q06 | What is the contribution margin per order for night and for day orders since launch? | Night: -₹21.52; Day: ₹97.17 | INR contribution margin per delivered order | sql/business_questions/q06_contribution_margin.sql |
| Q07 | Which city has the most negative contribution margin per night order? | Hyderabad (-₹52.14/night order) | city & INR per night order | sql/business_questions/q07_worst_night_city.sql |
| Q08 | What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more? | 85.72% | percent of night customers | sql/business_questions/q08_night_repeat_rate.sql |
| Q09 | What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch? | Night: 2.72%; Day: 1.81% | percent of gross GMV refunded | sql/business_questions/q09_refund_rate.sql |
| Q10 | How many duplicate order rows did you remove? | 3,702 total (3,579 orders + 123 refunds) | duplicate rows | sql/business_questions/q10_duplicate_rows.sql |
| Q11 | How many raw rows have timestamps stamped in UTC? | 102,224 | raw rows | sql/business_questions/q11_utc_rows.sql |
| Q12 | Experiment: how many night orders per assigned user did free-delivery and control place since launch, and what is the % lift? | free_delivery: 0.7467; control: 0.6501; lift: +14.86% | night orders per assigned user & % lift | sql/business_questions/q12_experiment_lift.sql |

## 8. Executable DuckDB SQL Queries

### Q01: How many delivered orders are there after cleaning (all 16 weeks)?
- **Answer:** 316,981 (delivered orders)
- **File:** `sql/business_questions/q01_delivered_orders.sql`

```sql
-- Q01: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks,
    SUM(CASE WHEN is_post_launch THEN 1 ELSE 0 END) AS delivered_orders_post_launch,
    SUM(CASE WHEN NOT is_post_launch THEN 1 ELSE 0 END) AS delivered_orders_pre_launch
FROM delivered_orders;
```

### Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
- **Answer:** #1 Bengaluru: ₹3,21,23,771.74; #2 Mumbai: ₹2,91,64,027.49; #3 Gurugram: ₹1,70,17,372.66; #4 Hyderabad: ₹1,68,15,852.52 (INR (ranked 1-4))
- **File:** `sql/business_questions/q02_net_gmv_by_city.sql`

```sql
-- Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_inr), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr
FROM delivered_orders
WHERE is_post_launch
GROUP BY city
ORDER BY net_gmv_inr DESC;
```

### Q03: What share of orders since launch are night orders (%)?
- **Answer:** 16.89% (percent of post-launch delivered orders)
- **File:** `sql/business_questions/q03_night_order_share.sql`

```sql
-- Q03: What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS post_launch_delivered_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM delivered_orders
WHERE is_post_launch;
```

### Q04: What is the average order value (GMV) of night orders and of day orders since launch?
- **Answer:** Night: ₹475.08; Day: ₹575.30 (INR per delivered order (gross GMV))
- **File:** `sql/business_questions/q04_average_order_value.sql`

```sql
-- Q04: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    CASE WHEN is_night THEN 'Night (00:00-04:00 IST)' ELSE 'Day (04:00-24:00 IST)' END AS day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gross_gmv_inr,
    ROUND(AVG(net_gmv), 2) AS aov_net_gmv_inr
FROM delivered_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;
```

### Q05: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
- **Answer:** Night: 80.31%; Day: 66.58% (percent delivered within promised minutes)
- **File:** `sql/business_questions/q05_on_time_delivery.sql`

```sql
-- Q05: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
SELECT
    CASE WHEN is_night THEN 'Night (00:00-04:00 IST)' ELSE 'Day (04:00-24:00 IST)' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS on_time_pct
FROM delivered_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;
```

### Q06: What is the contribution margin per order for night and for day orders since launch?
- **Answer:** Night: -₹21.52; Day: ₹97.17 (INR contribution margin per delivered order)
- **File:** `sql/business_questions/q06_contribution_margin.sql`

```sql
-- Q06: Contribution margin per order for night and day orders since launch
-- Includes full night store operating cost across all eligible store-nights (including 0-order store-nights)
WITH order_economics AS (
    SELECT
        d.is_night,
        COUNT(*) AS delivered_orders,
        SUM(c.gross_margin_on_goods * (d.gmv - d.discount) + d.delivery_fee) AS net_revenue_inr,
        SUM(r.rider_cost_per_order) AS rider_cost_inr,
        SUM(c.packaging_cost_per_order) AS packaging_cost_inr
    FROM delivered_orders d
    CROSS JOIN cost_sheet c
    JOIN cost_rider_by_hour r
      ON d.order_hour_ist = r.hour
    WHERE d.is_post_launch
    GROUP BY d.is_night
),
night_fixed_cost AS (
    SELECT
        SUM(night_store_cost_inr) AS total_night_store_cost_inr,
        COUNT(*) AS total_eligible_store_nights,
        SUM(CASE WHEN has_zero_orders THEN 1 ELSE 0 END) AS zero_order_store_nights
    FROM store_night_calendar
)
SELECT
    CASE WHEN o.is_night THEN 'Night (00:00-04:00 IST)' ELSE 'Day (04:00-24:00 IST)' END AS day_part,
    o.delivered_orders,
    ROUND(o.net_revenue_inr, 2) AS net_revenue_inr,
    ROUND(o.rider_cost_inr, 2) AS rider_cost_inr,
    ROUND(o.packaging_cost_inr, 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.is_night THEN f.total_night_store_cost_inr ELSE 0.0 END, 2) AS night_store_cost_inr,
    ROUND(
        o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr
        - CASE WHEN o.is_night THEN f.total_night_store_cost_inr ELSE 0.0 END,
        2
    ) AS total_contribution_margin_inr,
    ROUND(
        (
            o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr
            - CASE WHEN o.is_night THEN f.total_night_store_cost_inr ELSE 0.0 END
        ) / o.delivered_orders,
        2
    ) AS contribution_margin_per_order_inr
FROM order_economics o
CROSS JOIN night_fixed_cost f
ORDER BY o.is_night DESC;
```

### Q07: Which city has the most negative contribution margin per night order?
- **Answer:** Hyderabad (-₹52.14/night order) (city & INR per night order)
- **File:** `sql/business_questions/q07_worst_night_city.sql`

```sql
-- Q07: Which city has the most negative contribution margin per night order?
WITH city_night_orders AS (
    SELECT
        d.city,
        COUNT(*) AS night_orders,
        SUM(c.gross_margin_on_goods * (d.gmv - d.discount) + d.delivery_fee) AS net_revenue_inr,
        SUM(r.rider_cost_per_order) AS rider_cost_inr,
        SUM(c.packaging_cost_per_order) AS packaging_cost_inr
    FROM delivered_orders d
    CROSS JOIN cost_sheet c
    JOIN cost_rider_by_hour r
      ON d.order_hour_ist = r.hour
    WHERE d.is_post_launch
      AND d.is_night
    GROUP BY d.city
),
city_store_costs AS (
    SELECT
        city,
        COUNT(*) AS eligible_store_nights,
        SUM(night_store_cost_inr) AS night_store_cost_inr
    FROM store_night_calendar
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    s.eligible_store_nights,
    ROUND(o.net_revenue_inr, 2) AS net_revenue_inr,
    ROUND(o.rider_cost_inr + o.packaging_cost_inr, 2) AS variable_costs_inr,
    ROUND(s.night_store_cost_inr, 2) AS night_store_cost_inr,
    ROUND(o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr - s.night_store_cost_inr, 2) AS total_night_cm_inr,
    ROUND(
        (o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr - s.night_store_cost_inr) / o.night_orders,
        2
    ) AS cm_per_night_order_inr
FROM city_night_orders o
JOIN city_store_costs s
  ON o.city = s.city
ORDER BY cm_per_night_order_inr ASC;
```

### Q08: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
- **Answer:** 85.72% (percent of night customers)
- **File:** `sql/business_questions/q08_night_repeat_rate.sql`

```sql
-- Q08: Night repeat rate: of customers with >=1 night order since launch, what % placed 2 or more?
WITH customer_night_counts AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM delivered_orders
    WHERE is_post_launch
      AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM customer_night_counts;
```

### Q09: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
- **Answer:** Night: 2.72%; Day: 1.81% (percent of gross GMV refunded)
- **File:** `sql/business_questions/q09_refund_rate.sql`

```sql
-- Q09: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    CASE WHEN is_night THEN 'Night (00:00-04:00 IST)' ELSE 'Day (04:00-24:00 IST)' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_inr), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount_inr) / SUM(gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) / COUNT(*), 4) AS refund_rate_order_pct
FROM delivered_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;
```

### Q10: How many duplicate order rows did you remove?
- **Answer:** 3,702 total (3,579 orders + 123 refunds) (duplicate rows)
- **File:** `sql/business_questions/q10_duplicate_rows.sql`

```sql
-- Q10: How many duplicate order rows did you remove?
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS total_duplicate_rows_removed,
    SUM(CASE WHEN status <> 'REFUNDED' THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN status <> 'REFUNDED' THEN order_id END) AS non_refund_duplicate_rows_removed,
    SUM(CASE WHEN status = 'REFUNDED' THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN status = 'REFUNDED' THEN order_id END) AS refund_duplicate_rows_removed
FROM raw_orders;
```

### Q11: How many raw rows have timestamps stamped in UTC?
- **Answer:** 102,224 (raw rows)
- **File:** `sql/business_questions/q11_utc_rows.sql`

```sql
-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS total_raw_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS utc_stamped_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS z_suffix_rows,
    ROUND(100.0 * SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) / COUNT(*), 4) AS utc_share_pct
FROM raw_orders;
```

### Q12: Experiment: how many night orders per assigned user did free-delivery and control place since launch, and what is the % lift?
- **Answer:** free_delivery: 0.7467; control: 0.6501; lift: +14.86% (night orders per assigned user & % lift)
- **File:** `sql/business_questions/q12_experiment_lift.sql`

```sql
-- Q12: Night orders per assigned user in free_delivery vs control since launch, and % lift
WITH user_night_orders AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COUNT(d.order_id) AS night_orders
    FROM experiment_assignments e
    LEFT JOIN delivered_orders d
      ON e.customer_id = d.customer_id
     AND d.is_post_launch
     AND d.is_night
    GROUP BY e.customer_id, e.experiment_group
),
group_summary AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        SUM(night_orders) * 1.0 / COUNT(*) AS night_orders_per_assigned_user
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    ROUND(g.night_orders_per_assigned_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        CASE
            WHEN ctrl.night_orders_per_assigned_user > 0
            THEN (g.night_orders_per_assigned_user / ctrl.night_orders_per_assigned_user - 1.0) * 100.0
            ELSE NULL
        END,
        4
    ) AS lift_vs_control_pct
FROM group_summary g
CROSS JOIN (
    SELECT night_orders_per_assigned_user
    FROM group_summary
    WHERE experiment_group = 'control'
) ctrl
ORDER BY g.experiment_group DESC;
```


## 9. Unit Economics Analysis

| segment_type | segment_value | delivered_orders | gross_gmv_inr | net_gmv_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | variable_cm_per_order_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall_post_launch | All Post-Launch (Weeks 9-16) | 173726 | 97003805.44 | 95121024.41 | 23403846.33 | 6728164.0 | 1216082.0 | 2060800.0 | 88.99 | 77.13 |
| day_part | Day (04:00-24:00 IST) | 144383 | 83063651.18 | 81559868.43 | 20067264.76 | 5026270.0 | 1010681.0 | 0.0 | 97.17 | 97.17 |
| day_part | Night (00:00-04:00 IST) | 29343 | 13940154.26 | 13561155.98 | 3336581.57 | 1701894.0 | 205401.0 | 2060800.0 | 48.71 | -21.52 |
| hour_band | 00:00-04:00 (Night) | 29343 | 13940154.26 | 13561155.98 | 3336581.57 | 1701894.0 | 205401.0 | 2060800.0 | 48.71 | -21.52 |
| hour_band | 06:00-12:00 (Morning) | 30545 | 17517924.07 | 17189122.06 | 4233958.32 | 1038530.0 | 213815.0 | 0.0 | 97.61 | 97.61 |
| hour_band | 12:00-18:00 (Afternoon) | 49634 | 28651322.47 | 28138691.05 | 6919790.4 | 1687556.0 | 347438.0 | 0.0 | 98.42 | 98.42 |
| hour_band | 18:00-22:00 (Evening) | 49548 | 28460182.32 | 27953608.06 | 6875999.53 | 1684632.0 | 346836.0 | 0.0 | 97.77 | 97.77 |
| hour_band | 22:00-24:00 (Late Evening) | 14656 | 8434222.32 | 8278447.26 | 2037516.51 | 615552.0 | 102592.0 | 0.0 | 90.02 | 90.02 |

### Refund Treatment Sensitivity

| day_part | delivered_orders | official_cm_inr | official_cm_per_order_inr | sensitivity_refund_adj_cm_inr | sensitivity_refund_adj_cm_per_order_inr | difference_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- |
| Day (04:00-24:00 IST) | 144383 | 14030313.76 | 97.17 | 13700483.24 | 94.89 | -2.28 |
| Night (00:00-04:00 IST) | 29343 | -631513.43 | -21.52 | -714661.71 | -24.36 | -2.83 |

### Store-Night Break-Even Analysis

| scope | eligible_store_nights | night_orders | actual_orders_per_store_night | avg_variable_cm_per_order_inr | fixed_cost_per_store_night_inr | breakeven_orders_per_store_night | volume_gap_vs_breakeven_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 896 | 29343 | 32.75 | 48.71 | 2300.0 | 47.22 | -30.64 |
| Bengaluru | 224 | 10070 | 44.96 | 49.39 | 2300.0 | 46.57 | -3.46 |
| Gurugram | 224 | 5239 | 23.39 | 47.68 | 2300.0 | 48.23 | -51.51 |
| Hyderabad | 224 | 5061 | 22.59 | 49.65 | 2300.0 | 46.32 | -51.22 |
| Mumbai | 224 | 8973 | 40.06 | 48.01 | 2300.0 | 47.91 | -16.39 |

## 10. City and Store Profitability

### City-Level Night Performance

| city | delivered_orders | net_gmv_inr | on_time_pct | refund_rate_gmv_pct | variable_cm_per_order_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | 5061 | 2362027.7 | 80.08 | 2.4 | 49.65 | 515200.0 | -263896.17 | -52.14 |
| Gurugram | 5239 | 2402155.15 | 79.92 | 2.73 | 47.68 | 515200.0 | -265379.95 | -50.65 |
| Mumbai | 8973 | 4124152.04 | 80.73 | 2.82 | 48.01 | 515200.0 | -84421.58 | -9.41 |
| Bengaluru | 10070 | 4672821.09 | 80.26 | 2.78 | 49.39 | 515200.0 | -17815.72 | -1.77 |

### Night-Enabled Store Profitability (`16` Stores)

| store_id | city | delivered_orders | net_gmv_inr | variable_cm_per_order_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SHYD00 | Hyderabad | 1260 | 579696.08 | 48.4 | 128800.0 | -67813.49 | -53.82 |
| SGUR01 | Gurugram | 1340 | 607099.86 | 45.79 | 128800.0 | -67436.82 | -50.33 |
| SGUR00 | Gurugram | 1269 | 585589.3 | 48.37 | 128800.0 | -67416.63 | -53.13 |
| SHYD02 | Hyderabad | 1240 | 582548.13 | 49.82 | 128800.0 | -67020.58 | -54.05 |
| SGUR03 | Gurugram | 1322 | 602074.69 | 47.28 | 128800.0 | -66291.66 | -50.14 |
| SHYD01 | Hyderabad | 1263 | 589942.97 | 49.67 | 128800.0 | -66070.15 | -52.31 |
| SGUR02 | Gurugram | 1308 | 607391.3 | 49.36 | 128800.0 | -64234.84 | -49.11 |
| SHYD03 | Hyderabad | 1298 | 609840.52 | 50.7 | 128800.0 | -62991.95 | -48.53 |
| SMUM03 | Mumbai | 2245 | 1008318.29 | 45.76 | 128800.0 | -26060.9 | -11.61 |
| SMUM01 | Mumbai | 2248 | 1026509.94 | 47.51 | 128800.0 | -21989.74 | -9.78 |
| SMUM00 | Mumbai | 2169 | 1010817.19 | 49.32 | 128800.0 | -21832.7 | -10.07 |
| SMUM02 | Mumbai | 2311 | 1078506.62 | 49.44 | 128800.0 | -14538.25 | -6.29 |
| SBEN02 | Bengaluru | 2494 | 1154348.45 | 48.9 | 128800.0 | -6855.6 | -2.75 |
| SBEN00 | Bengaluru | 2517 | 1158081.44 | 48.81 | 128800.0 | -5952.62 | -2.36 |
| SBEN03 | Bengaluru | 2471 | 1146114.49 | 49.84 | 128800.0 | -5644.12 | -2.28 |
| SBEN01 | Bengaluru | 2588 | 1214276.71 | 50.01 | 128800.0 | 636.62 | 0.25 |

## 11. Experiment Methodology

- **Design:** Intention-to-treat (ITT) evaluation over the full `42,000` assigned users (`21,098` `free_delivery` paying `₹0` night delivery fee vs `20,902` `control` paying `₹25`).
- **Randomization Balance:** SRM (`50.23%` vs `49.77%`, `p = 0.339`), city mix (`p = 0.492`), pre-launch orders (`p = 0.826`), and pre-launch GMV (`p = 0.534`) are balanced; all covariate `|SMD| <= 0.0306`.
- **Inference:** Two-proportion z-tests for rates, user-level bootstrap (2,000 draws, seed 42) and Welch t-tests for user-level outcomes, and customer-cluster bootstrap for order-level ratio metrics (`AOV`, `CM/order`).

| check_name | free_delivery_value | control_value | smd_or_diff | test_used | p_value | balanced_at_alpha_05 | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sample Ratio Mismatch (50/50 split) | 50.2333 | 49.7667 | 0.4667 | Chi-square goodness of fit | 0.338879 | True | n_free=21,098, n_control=20,902, chi2=0.915 |
| City distribution across 4 cities | 4.0 | 4.0 | 0.004958488937251149 | Chi-square test of independence | 0.492489 | True | Max city share diff = 0.50 pp |
| Signup tenure (days before launch) | 253.6172 | 256.5688 | -0.0256 | Welch two-sample t-test | 0.008847 | False | SMD=-0.0256, t=-2.618 |
| Had pre-launch delivered order (rate) | 0.8682 | 0.8577 | 0.0306 | Welch two-sample t-test | 0.001728 | False | SMD=0.0306, t=3.134 |
| Pre-launch delivered orders per user | 3.4076 | 3.4141 | -0.0021 | Welch two-sample t-test | 0.825681 | True | SMD=-0.0021, t=-0.220 |
| Pre-launch gross GMV per user (INR) | 1961.7794 | 1972.9106 | -0.0061 | Welch two-sample t-test | 0.533723 | True | SMD=-0.0061, t=-0.622 |
| Pre-launch discount per user (INR) | 40.2372 | 40.5344 | -0.005 | Welch two-sample t-test | 0.609268 | True | SMD=-0.0050, t=-0.511 |

## 12. Statistical Findings & Weekly Novelty Decay

| metric | scope | free_delivery | control | abs_diff | lift_pct | ci_95_low | ci_95_high | p_value | effect_size | method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night conversion rate (>=1 night order) | Primary ITT (n=42,000) | 21.5281 | 21.175 | 0.3531 | 1.6675 | -0.4307 | 1.1369 | 0.3772794577213896 | 0.0086 | Two-proportion z-test; Cohen's h |
| Users with >=2 night orders (% of assigned) | Secondary ITT (n=42,000) | 18.9686 | 17.6299 | 1.3387 | 7.5935 | 0.5993 | 2.0782 | 0.0003888785278938343 | 0.0346 | Two-proportion z-test; Cohen's h |
| Night orders per assigned user | Primary ITT (n=42,000) | 0.7467 | 0.6501 | 0.0966 | 14.855 | 0.0673 | 0.1246 | 1.6609750493178342e-10 | 0.0623 | User-level bootstrap 95% CI (2000 draws); Welch t-test; Cohen's d |
| Night gross GMV per assigned user (INR) | Secondary ITT (n=42,000) | 355.0855 | 308.5141 | 46.5714 | 15.0954 | 32.1109 | 60.6966 | 3.4732845146968095e-10 | 0.0612 | User-level bootstrap 95% CI (2000 draws); Welch t-test; Cohen's d |
| Night net revenue per assigned user (INR) | Secondary ITT (n=42,000) | 76.3569 | 82.5568 | -6.1999 | -7.5099 | -9.7441 | -2.8844 | 0.0004613059070711499 | -0.0342 | User-level bootstrap 95% CI (2000 draws); Welch t-test; Cohen's d |
| Night variable CM per assigned user (INR, pre-fixed) | Primary Economic ITT (n=42,000) | 27.8211 | 40.2984 | -12.4774 | -30.9625 | -14.1343 | -10.8583 | 5.502783936402812e-48 | -0.1424 | User-level bootstrap 95% CI (2000 draws); Welch t-test; Cohen's d |
| Night CM per assigned user (INR, after pro-rata fixed cost) | Illustrative Allocation (n=42,000) | -21.2456 | -8.7682 | -12.4774 | 142.3023 | -14.1343 | -10.8583 | 5.502783936402812e-48 | -0.1424 | Pro-rata fixed cost allocation by assignment share; bootstrap diff CI |
| Night AOV per delivered order (INR, conditional) | Conditional on >=1 order (cluster-bootstrapped) | 475.5359 | 474.5427 | 0.9932 | 0.2093 | -4.0341 | 6.2439 | 0.7081436751664743 | nan | Customer-cluster bootstrap 95% CI; customer-level delta-method two-sided test |
| Night variable CM per delivered order (INR, pre-fixed, conditional) | Conditional on >=1 order (cluster-bootstrapped) | 37.2584 | 61.9853 | -24.7269 | -39.8916 | -25.8343 | -23.5672 | 2.2250738585072014e-308 | nan | Customer-cluster bootstrap 95% CI; customer-level delta-method two-sided test |
| Repeat rate among night converters (%, conditional) | Exploratory conditional (non-ITT) | 88.111 | 83.258 | 4.8529 | 5.8288 | nan | nan | 5.153593798879519e-11 | 0.139 | Conditional z-test (subject to post-treatment selection) |

### Weekly Lift & Variable Margin Trajectory (Weeks 9–16)

| week | free_delivery_assigned | control_assigned | free_delivery_orders | control_orders | free_delivery_conv_pct | control_conv_pct | free_delivery_orders_per_user | control_orders_per_user | orders_per_user_diff | orders_per_user_diff_ci_low | orders_per_user_diff_ci_high | orders_lift_pct | orders_lift_ci_low_pct | orders_lift_ci_high_pct | orders_p_value | free_delivery_var_cm_per_user_inr | control_var_cm_per_user_inr | var_cm_per_user_diff_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9 | 21098 | 20902 | 2287 | 1659 | 8.5743 | 6.6118 | 0.1084 | 0.07937 | 0.02903 | 0.0222 | 0.03586 | 36.57 | 26.77 | 47.63 | 0.0 | 3.97 | 4.74 | -0.77 |
| 10 | 21098 | 20902 | 2117 | 1649 | 8.143 | 6.7458 | 0.10034 | 0.07889 | 0.02145 | 0.01547 | 0.02782 | 27.19 | 18.9 | 36.87 | 0.0 | 3.84 | 5.01 | -1.18 |
| 11 | 21098 | 20902 | 2012 | 1779 | 7.669 | 7.0854 | 0.09536 | 0.08511 | 0.01025 | 0.00358 | 0.01708 | 12.05 | 4.03 | 20.68 | 0.002333 | 3.51 | 5.26 | -1.76 |
| 12 | 21098 | 20902 | 1908 | 1652 | 7.4841 | 6.7458 | 0.09044 | 0.07904 | 0.0114 | 0.00499 | 0.01772 | 14.42 | 6.12 | 23.25 | 0.000379 | 3.37 | 4.87 | -1.5 |
| 13 | 21098 | 20902 | 1863 | 1675 | 7.3135 | 6.784 | 0.0883 | 0.08014 | 0.00817 | 0.00218 | 0.01444 | 10.19 | 2.71 | 18.79 | 0.011233 | 3.31 | 4.96 | -1.65 |
| 14 | 21098 | 20902 | 1934 | 1703 | 7.541 | 6.8893 | 0.09167 | 0.08148 | 0.01019 | 0.00386 | 0.01686 | 12.51 | 4.6 | 21.46 | 0.001745 | 3.47 | 5.1 | -1.63 |
| 15 | 21098 | 20902 | 1856 | 1711 | 7.1903 | 6.7697 | 0.08797 | 0.08186 | 0.00611 | -6e-05 | 0.01254 | 7.47 | -0.07 | 15.79 | 0.061954 | 3.22 | 5.05 | -1.83 |
| 16 | 21098 | 20902 | 1777 | 1761 | 6.9248 | 7.1668 | 0.08423 | 0.08425 | -2e-05 | -0.00634 | 0.00599 | -0.03 | -7.39 | 7.57 | 0.993956 | 3.14 | 5.31 | -2.17 |

## 13. Customer Behaviour (Daytime Halo Investigation)

| cohort | customers | share_of_customers_pct | pre_day_orders_per_user | post_day_orders_per_user | day_orders_change_per_user | post_day_gmv_per_user_inr | post_day_aov_inr | post_day_repeat_rate_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night Adopter (>=1 post-launch night order) | 8968 | 21.35 | 3.4539 | 3.4391 | -0.0148 | 1976.54 | 574.72 | 69.4 |
| Non-Night Customer (0 post-launch night orders) | 33032 | 78.65 | 3.3991 | 3.4373 | 0.0382 | 1978.02 | 575.46 | 69.42 |

| comparison | group_a_mean | group_b_mean | diff | p_value | interpretation |
| --- | --- | --- | --- | --- | --- |
| Observational: Night Adopter vs Non-Night (Post-Launch Day Orders/User) | 3.4391 | 3.4373 | 0.0018 | 0.960211 | The observed difference is small and not statistically significant; this observational comparison does not establish a causal effect. |
| Observational DiD: Night Adopter vs Non-Night (Post minus Pre Day Orders/User) | -0.0148 | 0.0382 | -0.053 | 0.088898 | Night adopters showed slightly negative pre-to-post daytime change vs slight positive change in non-adopters. |
| Causal ITT Spillover: Free Delivery vs Control (Post-Launch Day Orders/User) | 3.4539 | 3.4213 | 0.0326 | 0.27517 | The randomized groups differ by the reported amount, but the difference is not statistically significant; this does not prove the effect is exactly zero. |

## 14. Bonus Demand Forecast & Ask the Data Functionality

### Four-Week Night Demand Forecast (Rolling Validation + Final Test)

Model selection uses three rolling 7-day validation folds drawn from the first 42 days. The final 14 days are held out for a separate accuracy check. The forecast itself covers Weeks 17–20 (`2026-11-23` through `2026-12-20`); as of `2026-12-25` that period has passed, so it is a historical projection, not a current forward forecast. No later actual data were supplied.

| model | train_days | holdout_days | cv_folds | cv_days | cv_rmse_daily | cv_wape_pct | mae_daily | rmse_daily | wape_pct | weekly_wape_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7-Day Moving Average | 42 | 14 | 3 | 21 | 28.08 | 4.47 | 17.54 | 24.71 | 3.46 | 2.38 |
| Ridge (Trend + Day-of-Week) | 42 | 14 | 3 | 21 | 28.12 | 4.61 | 22.69 | 26.56 | 4.47 | 3.44 |
| Seasonal Naive (7-day lag) | 42 | 14 | 3 | 21 | 30.5 | 4.77 | 19.36 | 27.33 | 3.81 | 2.38 |
| Simple Exponential Smoothing | 42 | 14 | 3 | 21 | 30.96 | 4.84 | 16.09 | 23.58 | 3.17 | 1.88 |

| week | week_start | week_end | forecast_orders | baseline_ma7_orders | model | pi_80_low | pi_80_high | pi_95_low | pi_95_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 17 | 2026-11-23 | 2026-11-29 | 3538.0 | 3538.0 | 7-Day Moving Average | 3462.1 | 3613.9 | 3422.0 | 3654.0 |
| 18 | 2026-11-30 | 2026-12-06 | 3538.0 | 3538.0 | 7-Day Moving Average | 3462.1 | 3613.9 | 3422.0 | 3654.0 |
| 19 | 2026-12-07 | 2026-12-13 | 3538.0 | 3538.0 | 7-Day Moving Average | 3462.1 | 3613.9 | 3422.0 | 3654.0 |
| 20 | 2026-12-14 | 2026-12-20 | 3538.0 | 3538.0 | 7-Day Moving Average | 3462.1 | 3613.9 | 3422.0 | 3654.0 |

### Ask the Data Assistant

Implemented in `src/ask_data.py` with a deterministic verified-metric router and a safe read-only DuckDB SQL mode (`SELECT`/`WITH` only, allowlisted relations, aggregate order view, customer/order identifiers excluded, `LIMIT 50`).

## 15. One-Page CFO Memo & Business Recommendations

# Executive Decision Memo — Zippto Night Owl

**To:** Chief Financial Officer, Zippto  
**From:** Night Owl analyst  
**Subject:** Night Owl Delivery Financial Performance & Recommended Path Forward  
**Reporting Window:** Weeks 9–16 Post-Launch (`28 September 2026 – 22 November 2026 IST`, 8 weeks / 56 nights)

## Recommended Decision

**Do not expand Night Owl as currently operated. End the `₹0` delivery subsidy and run a time-bounded paid-fee pilot in Bengaluru and Mumbai, while pausing or consolidating Gurugram and Hyderabad unless store-level economics improve. The current data do not establish that either pilot city is profitable at the paid fee.**

## Three Quantified Pieces of Supporting Evidence

1. **Fixed store operating costs—not variable order economics—cause the `-₹6.32L` night loss, concentrated in two under-scale cities.**  
   Post-launch night orders (`29,343`, `16.89%` of orders) generate positive variable contribution margin of **`+₹48.71/order`** (`₹14,29,286.57` total), but **`₹20,60,800.00`** in night store fixed costs (`₹2,300` × `896` store-nights) pull net contribution margin to **`-₹6,31,513.43`** (`-₹21.52/order`, vs `+₹97.17/order` daytime). Bengaluru (`44.96` orders/store-night, `-₹1.77/order`) and Mumbai (`40.06`, `-₹9.41/order`) are close to break-even (`46.6–47.9`), whereas Hyderabad (`-₹52.14/order`) and Gurugram (`-₹50.65/order`) drive **`83.8%` (`-₹5.29L`)** of total night losses at `<50%` of break-even density.
2. **Free night delivery increased orders but reduced variable contribution; its Week 16 effect is uncertain.**  
    Across all `42,000` randomized users (ITT), waiving the `₹25` delivery fee raised 8-week night orders/user by `+14.86%` (`0.7467` vs `0.6501`, `p = 1.66e-10`) without significantly lifting conversion (`21.53%` vs `21.18%`, `p = 0.377`). Weekly lift declined from **`+36.57%`** in Week 9 to **`-0.03%`** in Week 16 (95% CI `-7.39%` to `7.57%`, `p = 0.994`); the final-week interval includes negative and positive effects, so it does not establish a zero effect. Variable CM/user was `₹40.30` in control vs `₹27.82` with free delivery (`-30.96%`). At control pricing, the break-even threshold falls to `37.1` orders/store-night; **this is a static-volume scenario**, not measured city-level paid-fee profitability, because actual demand may change when the fee changes.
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
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_pipeline.py
pytest -v
streamlit run app/main.py
```
