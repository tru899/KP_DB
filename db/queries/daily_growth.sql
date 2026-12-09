WITH platform_daily AS (
    SELECT
        date_trunc('day', o.created_at)::date AS sale_date,
        COUNT(DISTINCT o.order_id) AS orders_count,
        SUM(oi.quantity * oi.unit_price) AS daily_revenue
    FROM orders o
    INNER JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY date_trunc('day', o.created_at)::date
)
SELECT
    sale_date,
    orders_count,
    daily_revenue,
    LAG(daily_revenue, 1) OVER(ORDER BY sale_date) AS prev_day_revenue,
    ROUND(
        (daily_revenue - LAG(daily_revenue, 1) OVER(ORDER BY sale_date)) /
        NULLIF(LAG(daily_revenue, 1) OVER(ORDER BY sale_date), 0) * 100.0,
        2
    ) AS growth_percentage
FROM platform_daily
ORDER BY sale_date
