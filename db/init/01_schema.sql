CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    surname VARCHAR(50) NOT NULL,
    address VARCHAR(255),
    phone_number VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE couriers (
    courier_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone_number VARCHAR(20) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE shops (
    shop_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id BIGINT NOT NULL UNIQUE
        REFERENCES users(user_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    name VARCHAR(100) NOT NULL UNIQUE,
    address VARCHAR(255) NOT NULL,
    phone_number VARCHAR(20) NOT NULL UNIQUE,
    accepting_orders BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE categories (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE items (
    item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    type VARCHAR(20) NOT NULL
        CHECK (type IN ('flower', 'greenery', 'gift', 'sweet', 'packaging')),
    CONSTRAINT uq_items_id_type UNIQUE (item_id, type)
);

CREATE TABLE flower_details (
    item_id BIGINT PRIMARY KEY,
    type VARCHAR(20) NOT NULL DEFAULT 'flower'
        CHECK (type = 'flower'),
    color VARCHAR(30) NOT NULL,
    stem_length SMALLINT CHECK (stem_length > 0),
    life_days SMALLINT NOT NULL CHECK (life_days > 0),
    FOREIGN KEY (item_id, type)
        REFERENCES items(item_id, type)
        ON DELETE CASCADE ON UPDATE RESTRICT
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_id BIGINT NOT NULL
        REFERENCES shops(shop_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    category_id BIGINT NOT NULL
        REFERENCES categories(category_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    name VARCHAR(100) NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price > 0),
    is_active BOOLEAN NOT NULL DEFAULT true,
    CONSTRAINT uq_products_shop_name UNIQUE (shop_id, name)
);

CREATE TABLE product_components (
    product_id BIGINT NOT NULL
        REFERENCES products(product_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    item_id BIGINT NOT NULL
        REFERENCES items(item_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (product_id, item_id)
);

CREATE TABLE item_prices (
    shop_id BIGINT NOT NULL
        REFERENCES shops(shop_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    item_id BIGINT NOT NULL
        REFERENCES items(item_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    valid_from TIMESTAMPTZ NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price > 0),
    valid_to TIMESTAMPTZ,
    PRIMARY KEY (shop_id, item_id, valid_from),
    CONSTRAINT chk_item_prices_interval
        CHECK (valid_to IS NULL OR valid_to > valid_from),
    CONSTRAINT excl_item_prices_overlap
        EXCLUDE USING gist (
            shop_id WITH =,
            item_id WITH =,
            tstzrange(
                valid_from,
                COALESCE(valid_to, 'infinity'::timestamptz),
                '[)'
            ) WITH &&
        )
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL
        REFERENCES users(user_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    shop_id BIGINT NOT NULL
        REFERENCES shops(shop_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    courier_id BIGINT
        REFERENCES couriers(courier_id)
        ON DELETE SET NULL ON UPDATE RESTRICT,
    status VARCHAR(20) NOT NULL DEFAULT 'new'
        CHECK (
            status IN (
                'new',
                'assembling',
                'delivering',
                'delivered',
                'cancelled'
            )
        ),
    is_delivery BOOLEAN NOT NULL DEFAULT true,
    recipient_name VARCHAR(100) NOT NULL,
    recipient_phone VARCHAR(20) NOT NULL,
    delivery_address VARCHAR(255),
    delivery_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_orders_delivery_address
        CHECK (is_delivery = false OR delivery_address IS NOT NULL),
    CONSTRAINT chk_orders_pickup CHECK (is_delivery OR courier_id IS NULL),
    CONSTRAINT chk_orders_delivering CHECK (status <> 'delivering' OR courier_id IS NOT NULL)
);

CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    product_id BIGINT
        REFERENCES products(product_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE order_item_components (
    order_item_id BIGINT NOT NULL
        REFERENCES order_items(order_item_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    item_id BIGINT NOT NULL
        REFERENCES items(item_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_item_id, item_id)
);

CREATE TABLE reviews (
    order_id BIGINT PRIMARY KEY
        REFERENCES orders(order_id)
        ON DELETE CASCADE ON UPDATE RESTRICT,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE stock_batches (
    batch_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_id BIGINT NOT NULL
        REFERENCES shops(shop_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    item_id BIGINT NOT NULL
        REFERENCES items(item_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    qty_initial INTEGER NOT NULL CHECK (qty_initial > 0),
    qty_on_hand INTEGER NOT NULL
        CHECK (qty_on_hand >= 0 AND qty_on_hand <= qty_initial),
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ,
    CONSTRAINT chk_stock_batches_expiry
        CHECK (expires_at IS NULL OR expires_at > received_at)
);

CREATE TABLE stock_operations (
    operation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_id BIGINT NOT NULL
        REFERENCES shops(shop_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    order_id BIGINT
        REFERENCES orders(order_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    operation_type VARCHAR(20) NOT NULL
        CHECK (
            operation_type IN (
                'receipt',
                'sale',
                'return',
                'write_off',
                'adjustment'
            )
        ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    comment TEXT,
    CONSTRAINT chk_stock_operations_order
        CHECK (
            (operation_type IN ('sale', 'return') AND order_id IS NOT NULL)
            OR operation_type NOT IN ('sale', 'return')
        )
);

CREATE TABLE stock_movements (
    movement_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id BIGINT NOT NULL
        REFERENCES stock_operations(operation_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    batch_id BIGINT NOT NULL
        REFERENCES stock_batches(batch_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    qty_delta INTEGER NOT NULL CHECK (qty_delta <> 0)
);

CREATE TABLE audit_log (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_key JSONB NOT NULL
        CHECK (jsonb_typeof(record_key) = 'object'),
    operation VARCHAR(10) NOT NULL
        CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data JSONB,
    new_data JSONB,
    changed_by VARCHAR(50) NOT NULL DEFAULT CURRENT_USER,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
