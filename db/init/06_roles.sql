\getenv app_password APP_DB_PASSWORD
CREATE ROLE flower_app NOLOGIN;
CREATE ROLE flower_app_user LOGIN PASSWORD :'app_password' IN ROLE flower_app;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO flower_app;
REVOKE EXECUTE ON PROCEDURE process_order_stock_fifo(bigint), receive_supply(bigint, bigint, integer, text), cancel_order(bigint), write_off_batch(bigint, bigint, integer, text), set_item_price(bigint, bigint, numeric) FROM PUBLIC;
GRANT EXECUTE ON PROCEDURE process_order_stock_fifo(bigint), receive_supply(bigint, bigint, integer, text), cancel_order(bigint), write_off_batch(bigint, bigint, integer, text), set_item_price(bigint, bigint, numeric) TO flower_app;
GRANT SELECT ON users, shops, couriers, categories, items, flower_details, products, product_components, item_prices,
    orders, order_items, order_item_components, reviews, stock_batches, stock_operations, stock_movements,
    v_order_details, v_product_availability, v_shop_stock, mv_shop_ratings TO flower_app;
GRANT INSERT ON users, shops, products, product_components, orders, order_items, order_item_components, reviews TO flower_app;
GRANT UPDATE, DELETE ON users TO flower_app;
GRANT UPDATE (status, courier_id) ON orders TO flower_app;
GRANT UPDATE (name, address, phone_number, accepting_orders), DELETE ON shops TO flower_app;
GRANT UPDATE (name, price, is_active) ON products TO flower_app;
REVOKE EXECUTE ON PROCEDURE import_order_stock_history(bigint[]) FROM PUBLIC
