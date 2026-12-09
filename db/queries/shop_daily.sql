WITH daily_revenue AS (
    SELECT
        o.shop_id,
        s.name AS shop_name,
        date_trunc('day', o.created_at)::date AS order_date,
        SUM(oi.quantity * oi.unit_price) AS day_revenue
    FROM orders o
    INNER JOIN shops s ON s.shop_id = o.shop_id
    INNER JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.shop_id, s.name, date_trunc('day', o.created_at)::date
)
SELECT
    shop_name,
    order_date,
    day_revenue,
    SUM(day_revenue) OVER(PARTITION BY shop_id ORDER BY order_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total_revenue
FROM daily_revenue
ORDER BY shop_name, order_date
