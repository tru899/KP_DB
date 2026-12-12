import argparse
import os

import psycopg2

def generate_scale_data(target_orders=50000):
    if target_orders < 1:
        raise ValueError("Количество заказов должно быть положительным")

    with psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    ) as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT s.shop_id FROM shops s
            WHERE s.accepting_orders AND EXISTS (
                SELECT 1 FROM products p
                INNER JOIN product_components pc USING (product_id)
                WHERE p.shop_id = s.shop_id AND p.is_active
            ) ORDER BY s.shop_id
        """)
        shops = [row[0] for row in cur]
        cur.execute("SELECT user_id FROM users ORDER BY user_id")
        users = [row[0] for row in cur]
        if not shops or not users:
            raise ValueError("Для генерации нужны покупатели и магазины с готовыми букетами")

        for first in range(1, target_orders + 1, 2000):
            last = min(first + 1999, target_orders)
            cur.execute("""
                WITH new_orders AS (
                    INSERT INTO orders (shop_id, user_id, status, is_delivery, recipient_name,
                        recipient_phone, delivery_address, created_at, delivery_at)
                    SELECT (%s::bigint[])[1 + n %% %s], (%s::bigint[])[1 + n %% %s],
                        CASE WHEN n %% 8 = 0 THEN 'cancelled' ELSE 'delivered' END,
                        true, 'Покупатель ' || n, '+79990000000', 'Москва, Садовая, 5',
                        now() - (1 + n %% 180) * interval '1 day',
                        now() - (1 + n %% 180) * interval '1 day' + interval '2 hours'
                    FROM generate_series(%s, %s) n
                    RETURNING order_id, shop_id
                ), positions AS (
                    INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                    SELECT o.order_id, p.product_id, 1 + o.order_id %% 2, p.price
                    FROM new_orders o
                    CROSS JOIN LATERAL (
                        SELECT product_id, price FROM products p
                        WHERE p.shop_id = o.shop_id AND p.is_active
                            AND EXISTS (SELECT 1 FROM product_components pc WHERE pc.product_id = p.product_id)
                        ORDER BY product_id LIMIT 2
                    ) p
                    RETURNING order_item_id, product_id
                ), composition AS (
                    INSERT INTO order_item_components (order_item_id, item_id, quantity)
                    SELECT p.order_item_id, pc.item_id, pc.quantity
                    FROM positions p INNER JOIN product_components pc USING (product_id)
                )
                SELECT ARRAY(SELECT order_id FROM new_orders)
            """, (shops, len(shops), users, len(users), first, last))
            order_ids = cur.fetchone()[0]
            cur.execute("CALL import_order_stock_history(%s::bigint[])", (order_ids,))
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        print(f"Создано заказов: {target_orders}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--orders", type=int, default=50000)
    generate_scale_data(parser.parse_args().orders)
