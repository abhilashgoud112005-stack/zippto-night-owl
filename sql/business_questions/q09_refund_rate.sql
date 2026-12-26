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
