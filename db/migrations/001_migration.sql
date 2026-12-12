BEGIN;

CREATE TABLE promotions (
    promo_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    discount_percent SMALLINT NOT NULL CHECK (discount_percent BETWEEN 1 AND 90),
    min_order_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_to TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT true,
    CONSTRAINT chk_promo_dates CHECK (valid_to IS NULL OR valid_to > valid_from)
);

ALTER TABLE orders
    ADD COLUMN promo_id BIGINT REFERENCES promotions(promo_id) ON DELETE SET NULL,
    ADD COLUMN discount_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00;

ALTER TABLE orders
    ADD CONSTRAINT chk_orders_discount CHECK (discount_amount >= 0.00);

INSERT INTO promotions (code, discount_percent, min_order_amount, valid_from, valid_to, is_active)
VALUES
('WELCOME2026', 10, 2000.00, now() - INTERVAL '30 days', now() + INTERVAL '90 days', true),
('SPRINGFLOWER', 15, 3500.00, now() - INTERVAL '10 days', now() + INTERVAL '60 days', true),
('VIPCLIENT', 20, 5000.00, now() - INTERVAL '60 days', NULL, true);

CREATE INDEX idx_orders_promo_id ON orders (promo_id) WHERE promo_id IS NOT NULL;

COMMIT
