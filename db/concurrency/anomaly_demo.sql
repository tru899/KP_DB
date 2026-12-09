\set ON_ERROR_STOP on
\if :{?order_id}
BEGIN;
CALL process_order_stock_fifo(:order_id);
SELECT pg_sleep(:hold_seconds);
COMMIT;
\else
BEGIN;
INSERT INTO users (name, surname, phone_number)
VALUES ('Тест', 'Конкуренция', 'demo-' || txid_current())
RETURNING user_id AS buyer
\gset

INSERT INTO shops (owner_id, name, address, phone_number)
VALUES (:buyer, 'Демо ' || :buyer, 'Москва', 'shop-' || :buyer)
RETURNING shop_id
\gset

CALL receive_supply(:shop_id, 1, 10, 'Демо конкурентного доступа');

WITH new_orders AS (
    INSERT INTO orders (user_id, shop_id, is_delivery, recipient_name, recipient_phone, delivery_at)
    SELECT :buyer, :shop_id, false, 'Самовывоз ' || n, '+79990000000', now()
    FROM generate_series(1, 2) n
    RETURNING order_id
), positions AS (
    INSERT INTO order_items (order_id, quantity, unit_price)
    SELECT order_id, 1, 500 FROM new_orders
    RETURNING order_item_id, order_id
)
INSERT INTO order_item_components (order_item_id, item_id, quantity)
SELECT order_item_id, 1, CASE WHEN row_number() OVER(ORDER BY order_id) = 1 THEN 8 ELSE 5 END
FROM positions;
COMMIT;

SELECT order_id, shop_id FROM orders WHERE shop_id = :shop_id ORDER BY order_id
\g
\endif
