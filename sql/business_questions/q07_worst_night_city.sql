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
