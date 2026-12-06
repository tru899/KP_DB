CREATE OR REPLACE VIEW v_product_availability AS
WITH component_stock AS (
    SELECT
        sb.shop_id,
        sb.item_id,
        SUM(sb.qty_on_hand)::BIGINT AS available_qty
    FROM stock_batches sb
    WHERE sb.qty_on_hand > 0
      AND (
          sb.expires_at IS NULL
          OR sb.expires_at > now()
      )
    GROUP BY sb.shop_id, sb.item_id
),
product_limits AS (
    SELECT
        p.product_id,
        p.shop_id,
        p.category_id,
        p.name AS product_name,
        p.price,
        p.is_active,
        COUNT(pc.item_id) AS component_count,
        COALESCE(
            MIN(
                FLOOR(
                    COALESCE(cs.available_qty, 0)::NUMERIC
                    / pc.quantity
                )
            ),
            0
        )::BIGINT AS available_quantity
    FROM products p
    LEFT JOIN product_components pc
        ON pc.product_id = p.product_id
    LEFT JOIN component_stock cs
        ON cs.shop_id = p.shop_id
       AND cs.item_id = pc.item_id
    GROUP BY
        p.product_id,
        p.shop_id,
        p.category_id,
        p.name,
        p.price,
        p.is_active
)
SELECT
    product_id,
    shop_id,
    category_id,
    product_name,
    price,
    is_active,
    component_count,
    available_quantity,
    (
        is_active
        AND component_count > 0
        AND available_quantity > 0
    ) AS in_stock
FROM product_limits;

CREATE OR REPLACE VIEW v_order_details AS
WITH order_totals AS (
    SELECT
        oi.order_id,
        COUNT(*) AS total_positions,
        SUM(oi.quantity)::BIGINT AS total_items_quantity,
        SUM(oi.quantity * oi.unit_price) AS total_order_amount
    FROM order_items oi
    GROUP BY oi.order_id
)
SELECT
    o.order_id,
    o.created_at,
    o.status,
    o.is_delivery,
    o.delivery_at,
    o.recipient_name,
    o.recipient_phone,
    o.delivery_address,

    o.user_id AS customer_id,
    u.name || ' ' || u.surname AS customer_name,
    u.phone_number AS customer_phone,

    o.shop_id,
    s.name AS shop_name,
    s.address AS shop_address,

    o.courier_id,
    c.name AS courier_name,
    c.phone_number AS courier_phone,

    COALESCE(ot.total_positions, 0) AS total_positions,
    COALESCE(ot.total_items_quantity, 0) AS total_items_quantity,
    COALESCE(ot.total_order_amount, 0::NUMERIC) AS total_order_amount,

    r.rating,
    r.comment AS review_comment,
    r.created_at AS review_created_at

FROM orders o
INNER JOIN users u
    ON u.user_id = o.user_id
INNER JOIN shops s
    ON s.shop_id = o.shop_id
LEFT JOIN couriers c
    ON c.courier_id = o.courier_id
LEFT JOIN order_totals ot
    ON ot.order_id = o.order_id
LEFT JOIN reviews r
    ON r.order_id = o.order_id;

CREATE OR REPLACE VIEW v_shop_stock AS
SELECT
    s.shop_id,
    s.name AS shop_name,
    i.item_id,
    i.name AS item_name,
    i.type AS item_type,

    COALESCE(
        SUM(sb.qty_on_hand)
            FILTER (
                WHERE sb.expires_at IS NULL
                   OR sb.expires_at > now()
            ),
        0
    )::BIGINT AS available_quantity,

    COALESCE(SUM(sb.qty_on_hand), 0)::BIGINT AS physical_quantity,

    COALESCE(
        SUM(sb.qty_on_hand)
            FILTER (
                WHERE sb.expires_at IS NOT NULL
                  AND sb.expires_at <= now()
            ),
        0
    )::BIGINT AS expired_quantity

FROM shops s
CROSS JOIN items i
LEFT JOIN stock_batches sb
    ON sb.shop_id = s.shop_id
   AND sb.item_id = i.item_id

GROUP BY
    s.shop_id,
    s.name,
    i.item_id,
    i.name,
    i.type;

CREATE MATERIALIZED VIEW mv_shop_ratings AS
SELECT
    s.shop_id,
    s.name AS shop_name,

    COUNT(r.order_id)::BIGINT AS total_reviews,

    ROUND(AVG(r.rating)::NUMERIC, 2) AS avg_rating,

    COUNT(*) FILTER (
        WHERE r.rating = 5
    )::BIGINT AS count_5_stars,

    COUNT(*) FILTER (
        WHERE r.rating = 4
    )::BIGINT AS count_4_stars,

    COUNT(*) FILTER (
        WHERE r.rating = 3
    )::BIGINT AS count_3_stars,

    COUNT(*) FILTER (
        WHERE r.rating = 2
    )::BIGINT AS count_2_stars,

    COUNT(*) FILTER (
        WHERE r.rating = 1
    )::BIGINT AS count_1_stars,

    MAX(r.created_at) AS last_review_at

FROM shops s
LEFT JOIN orders o
    ON o.shop_id = s.shop_id
LEFT JOIN reviews r
    ON r.order_id = o.order_id

GROUP BY
    s.shop_id,
    s.name;

CREATE UNIQUE INDEX idx_mv_shop_ratings_shop_id
    ON mv_shop_ratings (shop_id)
