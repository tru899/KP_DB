WITH product_sales AS (
    SELECT
        p.shop_id,
        s.name AS shop_name,
        p.product_id,
        p.name AS product_name,
        SUM(oi.quantity) AS total_sold_qty,
        SUM(oi.quantity * oi.unit_price) AS total_sales_volume
    FROM order_items oi
    INNER JOIN products p ON p.product_id = oi.product_id
    INNER JOIN shops s ON s.shop_id = p.shop_id
    INNER JOIN orders o ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY p.shop_id, s.name, p.product_id, p.name
),
ranked_products AS (
    SELECT
        shop_name,
        product_name,
        total_sold_qty,
        total_sales_volume,
        ROW_NUMBER() OVER(PARTITION BY shop_id ORDER BY total_sold_qty DESC, total_sales_volume DESC) AS rank_in_shop
    FROM product_sales
)
SELECT
    shop_name,
    rank_in_shop,
    product_name,
    total_sold_qty,
    total_sales_volume
FROM ranked_products
WHERE rank_in_shop <= 3
ORDER BY shop_name, rank_in_shop
