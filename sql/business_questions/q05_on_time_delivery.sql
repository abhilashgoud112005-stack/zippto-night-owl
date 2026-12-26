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
