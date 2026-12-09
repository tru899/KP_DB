SELECT
    s.shop_id,
    s.name AS shop_name,
    COUNT(DISTINCT o.order_id) AS delivered_orders_count,
    SUM(oi.quantity * oi.unit_price) AS total_revenue,
    ROUND(AVG(oi.quantity * oi.unit_price), 2) AS avg_item_amount,
    ROUND(SUM(oi.quantity * oi.unit_price) / COUNT(DISTINCT o.order_id), 2) AS avg_order_check
FROM shops s
INNER JOIN orders o ON o.shop_id = s.shop_id
INNER JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'delivered'
GROUP BY s.shop_id, s.name
HAVING (SUM(oi.quantity * oi.unit_price) / COUNT(DISTINCT o.order_id)) > 3500.00
ORDER BY total_revenue DESC
