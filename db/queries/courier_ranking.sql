SELECT
    c.courier_id,
    c.name AS courier_name,
    COUNT(o.order_id) AS delivered_count,
    ROUND(AVG(r.rating), 2) AS avg_customer_rating,
    DENSE_RANK() OVER(ORDER BY COUNT(o.order_id) DESC) AS delivery_volume_rank
FROM couriers c
INNER JOIN orders o ON o.courier_id = c.courier_id
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.status = 'delivered'
GROUP BY c.courier_id, c.name
ORDER BY delivery_volume_rank, avg_customer_rating DESC NULLS LAST
