import pytest
import asyncpg

@pytest.mark.asyncio
async def test_review_rating_check_constraint(db_conn: asyncpg.Connection):

    with pytest.raises(asyncpg.CheckViolationError):
        await db_conn.execute(
            "INSERT INTO reviews (order_id, rating, comment) VALUES (1, 6, 'Слишком высокая оценка')"
        )

@pytest.mark.asyncio
async def test_stock_batches_negative_qty_check(owner_conn: asyncpg.Connection):

    with pytest.raises(asyncpg.CheckViolationError):
        await owner_conn.execute(
            """
            INSERT INTO stock_batches (shop_id, item_id, qty_initial, qty_on_hand, received_at)
            VALUES (1, 1, 50, -5, now())
            """
        )

@pytest.mark.asyncio
async def test_item_prices_exclude_overlap_constraint(owner_conn: asyncpg.Connection):

    await owner_conn.execute(
        """
        INSERT INTO item_prices (shop_id, item_id, valid_from, price, valid_to)
        VALUES (1, 1, '2026-01-01 00:00:00+00', 100.00, '2026-02-01 00:00:00+00')
        ON CONFLICT DO NOTHING
        """
    )

    with pytest.raises(asyncpg.ExclusionViolationError):
        await owner_conn.execute(
            """
            INSERT INTO item_prices (shop_id, item_id, valid_from, price, valid_to)
            VALUES (1, 1, '2026-01-15 00:00:00+00', 120.00, '2026-02-15 00:00:00+00')
            """
        )

@pytest.mark.asyncio
async def test_single_active_delivery_per_courier_constraint(db_conn: asyncpg.Connection):

    courier = await db_conn.fetchval("SELECT courier_id FROM couriers c WHERE is_active AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.courier_id = c.courier_id AND status = 'delivering') LIMIT 1")
    await db_conn.fetchrow(
        """
        INSERT INTO orders (user_id, shop_id, courier_id, status, is_delivery, recipient_name, recipient_phone, delivery_address, delivery_at)
        VALUES (10, 1, $1, 'delivering', true, 'Клиент 1', '+79991112233', 'Арбат, 5', now() + INTERVAL '1 hour')
        RETURNING order_id
        """, courier
    )

    with pytest.raises(asyncpg.UniqueViolationError):
        await db_conn.execute(
            """
            INSERT INTO orders (user_id, shop_id, courier_id, status, is_delivery, recipient_name, recipient_phone, delivery_address, delivery_at)
            VALUES (11, 1, $1, 'delivering', true, 'Клиент 2', '+79992223344', 'Арбат, 5', now() + INTERVAL '2 hours')
            """, courier
        )

@pytest.mark.asyncio
async def test_review_only_for_delivered_orders(db_conn: asyncpg.Connection):

    row = await db_conn.fetchrow(
        """
        INSERT INTO orders (user_id, shop_id, status, is_delivery, recipient_name, recipient_phone, delivery_address, delivery_at)
        VALUES (10, 1, 'assembling', true, 'Клиент Тест', '+79991112233', 'Арбат, 5', now() + INTERVAL '1 hour')
        RETURNING order_id
        """
    )
    with pytest.raises(asyncpg.RaiseError):
        await db_conn.execute(
            "INSERT INTO reviews (order_id, rating, comment) VALUES ($1, 5, 'Класс!')",
            row["order_id"]
        )
