WITH user_first_orders AS (

    SELECT
        user_id,
        MIN(date_trunc('month', created_at))::date AS cohort_month
    FROM orders
    WHERE status = 'delivered'
    GROUP BY user_id
),
user_monthly_activity AS (

    SELECT
        o.user_id,
        ufo.cohort_month,
        date_trunc('month', o.created_at)::date AS activity_month,
        (EXTRACT(YEAR FROM o.created_at) - EXTRACT(YEAR FROM ufo.cohort_month)) * 12 +
        (EXTRACT(MONTH FROM o.created_at) - EXTRACT(MONTH FROM ufo.cohort_month)) AS month_number,
        COUNT(DISTINCT o.order_id) AS orders_in_month,
        SUM(oi.quantity * oi.unit_price) AS monthly_spend
    FROM orders o
    INNER JOIN user_first_orders ufo ON ufo.user_id = o.user_id
    INNER JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.user_id, ufo.cohort_month, date_trunc('month', o.created_at)::date, month_number
),
cohort_summary AS (

    SELECT
        cohort_month,
        month_number,
        COUNT(DISTINCT user_id) AS active_users,
        SUM(orders_in_month) AS total_cohort_orders,
        SUM(monthly_spend) AS total_cohort_revenue,
        ROUND(AVG(monthly_spend), 2) AS avg_user_monthly_revenue
    FROM user_monthly_activity
    GROUP BY cohort_month, month_number
),
cohort_sizes AS (

    SELECT
        cohort_month,
        active_users AS initial_users_count,
        total_cohort_revenue AS month_0_revenue
    FROM cohort_summary
    WHERE month_number = 0
)

SELECT
    cs.cohort_month,
    csz.initial_users_count,
    cs.month_number,
    cs.active_users,
    ROUND((cs.active_users::numeric / csz.initial_users_count) * 100.0, 2) AS retention_rate_pct,
    cs.total_cohort_revenue,
    SUM(cs.total_cohort_revenue) OVER(PARTITION BY cs.cohort_month ORDER BY cs.month_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_cohort_ltv,
    ROUND(
        (SUM(cs.total_cohort_revenue) OVER(PARTITION BY cs.cohort_month ORDER BY cs.month_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)) / csz.initial_users_count,
        2
    ) AS cumulative_ltv_per_user
FROM cohort_summary cs
INNER JOIN cohort_sizes csz ON csz.cohort_month = cs.cohort_month
ORDER BY cs.cohort_month, cs.month_number
