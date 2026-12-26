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
