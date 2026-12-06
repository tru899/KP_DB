CREATE INDEX idx_orders_user_id
    ON orders (user_id);

CREATE INDEX idx_orders_shop_id
    ON orders (shop_id);

CREATE INDEX idx_orders_courier_id
    ON orders (courier_id)
    WHERE courier_id IS NOT NULL;

CREATE INDEX idx_orders_status
    ON orders (status);

CREATE INDEX idx_orders_created_at
    ON orders (created_at DESC);

CREATE INDEX idx_orders_status_delivery_at
    ON orders (status, delivery_at);

CREATE INDEX idx_order_items_order_id
    ON order_items (order_id);

CREATE INDEX idx_order_items_product_id
    ON order_items (product_id)
    WHERE product_id IS NOT NULL;

CREATE INDEX idx_order_item_components_item_id
    ON order_item_components (item_id);

CREATE INDEX idx_products_shop_id
    ON products (shop_id);

CREATE INDEX idx_products_category_id
    ON products (category_id);

CREATE INDEX idx_product_components_item_id
    ON product_components (item_id);

CREATE INDEX idx_flower_details_color
    ON flower_details (color);

CREATE INDEX idx_item_prices_item_id
    ON item_prices (item_id);

CREATE INDEX idx_item_prices_lookup
    ON item_prices (shop_id, item_id, valid_from DESC);

CREATE INDEX idx_stock_batches_shop_item
    ON stock_batches (shop_id, item_id);

CREATE INDEX idx_stock_batches_item_id
    ON stock_batches (item_id);

CREATE INDEX idx_stock_operations_shop_id
    ON stock_operations (shop_id);

CREATE INDEX idx_stock_operations_order_id
    ON stock_operations (order_id)
    WHERE order_id IS NOT NULL;

CREATE INDEX idx_stock_movements_operation_id
    ON stock_movements (operation_id);

CREATE INDEX idx_stock_movements_batch_id
    ON stock_movements (batch_id);

CREATE UNIQUE INDEX uq_courier_single_active_delivery
    ON orders (courier_id)
    WHERE status = 'delivering'
      AND courier_id IS NOT NULL;

CREATE UNIQUE INDEX uq_stock_operations_one_sale_per_order
    ON stock_operations (order_id)
    WHERE operation_type = 'sale';

CREATE UNIQUE INDEX uq_stock_operations_one_return_per_order
    ON stock_operations (order_id) WHERE operation_type = 'return';

CREATE INDEX idx_stock_batches_fifo
    ON stock_batches (
        shop_id,
        item_id,
        expires_at ASC NULLS LAST,
        received_at ASC,
        batch_id ASC
    )
    WHERE qty_on_hand > 0;

CREATE INDEX idx_stock_batches_available
    ON stock_batches (shop_id, item_id, expires_at)
    WHERE qty_on_hand > 0;

CREATE INDEX idx_audit_log_lookup
    ON audit_log (table_name, changed_at DESC);

CREATE INDEX idx_audit_log_record_key
    ON audit_log USING GIN (record_key)
