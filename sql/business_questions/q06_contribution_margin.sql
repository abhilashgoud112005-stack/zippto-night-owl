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
