BEGIN;
ANALYZE orders;
ANALYZE order_items;
ANALYZE stock_batches;

DROP INDEX IF EXISTS idx_orders_status_created_at;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    o.user_id,
    o.shop_id,
    o.status,
    o.delivery_at,
    o.created_at
FROM orders o
WHERE o.status = 'delivered'
  AND o.created_at >= (now() - INTERVAL '30 days')
ORDER BY o.created_at DESC;

CREATE INDEX idx_orders_status_created_at ON orders (status, created_at DESC);

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    o.user_id,
    o.shop_id,
    o.status,
    o.delivery_at,
    o.created_at
FROM orders o
WHERE o.status = 'delivered'
  AND o.created_at >= (now() - INTERVAL '30 days')
ORDER BY o.created_at DESC;

DROP INDEX IF EXISTS idx_stock_batches_fifo;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    batch_id,
    shop_id,
    item_id,
    qty_on_hand,
    expires_at,
    received_at
FROM stock_batches
WHERE shop_id = 1
  AND item_id = 1
  AND qty_on_hand > 0
  AND (expires_at IS NULL OR expires_at > now())
ORDER BY expires_at ASC NULLS LAST, received_at ASC, batch_id ASC;

CREATE INDEX idx_stock_batches_fifo
    ON stock_batches (shop_id, item_id, expires_at ASC NULLS LAST, received_at ASC, batch_id ASC)
    WHERE qty_on_hand > 0;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    batch_id,
    shop_id,
    item_id,
    qty_on_hand,
    expires_at,
    received_at
FROM stock_batches
WHERE shop_id = 1
  AND item_id = 1
  AND qty_on_hand > 0
  AND (expires_at IS NULL OR expires_at > now())
ORDER BY expires_at ASC NULLS LAST, received_at ASC, batch_id ASC;

DROP INDEX IF EXISTS idx_order_items_order_id;
DROP INDEX IF EXISTS idx_order_items_product_id;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    p.product_id,
    p.name AS product_name,
    SUM(oi.quantity) AS total_sold_qty,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM order_items oi
INNER JOIN products p ON p.product_id = oi.product_id
INNER JOIN orders o ON o.order_id = oi.order_id
WHERE o.status = 'delivered' AND o.created_at >= (now() - INTERVAL '60 days')
GROUP BY p.product_id, p.name
ORDER BY total_revenue DESC;

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_product_id ON order_items (product_id) WHERE product_id IS NOT NULL;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    p.product_id,
    p.name AS product_name,
    SUM(oi.quantity) AS total_sold_qty,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM order_items oi
INNER JOIN products p ON p.product_id = oi.product_id
INNER JOIN orders o ON o.order_id = oi.order_id
WHERE o.status = 'delivered' AND o.created_at >= (now() - INTERVAL '60 days')
GROUP BY p.product_id, p.name
ORDER BY total_revenue DESC;

ROLLBACK
