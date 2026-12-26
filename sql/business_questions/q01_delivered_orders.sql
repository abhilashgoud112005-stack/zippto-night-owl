-- Q01: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks,
    SUM(CASE WHEN is_post_launch THEN 1 ELSE 0 END) AS delivered_orders_post_launch,
    SUM(CASE WHEN NOT is_post_launch THEN 1 ELSE 0 END) AS delivered_orders_pre_launch
FROM delivered_orders;
