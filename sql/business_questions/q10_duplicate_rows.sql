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
