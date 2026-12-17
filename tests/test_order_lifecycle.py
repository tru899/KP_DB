import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from app.services.orders import OrderService
from app.schemas.orders import OrderCreate

@pytest.mark.asyncio
@pytest.mark.parametrize("amount", [8, 10])
async def test_order_race_and_return_to_original_batches(client, db_conn, owner_conn, amount):
    tag = uuid4().hex[:12]
    user = await client.post("/users/", json={"name": "Анна", "surname": "Петрова", "phone_number": tag})
    assert user.status_code == 201, user.text
    user_id = user.json()["user_id"]
    shop = await client.post("/shops/", json={
        "owner_id": user_id, "name": tag, "address": "Москва", "phone_number": tag
    })
    assert shop.status_code == 201, shop.text
    shop_id = shop.json()["shop_id"]
    product = await client.post("/products/", json={
        "shop_id": shop_id, "category_id": 1, "name": "Роза", "price": 100,
        "components": [{"item_id": 1, "quantity": 1}]
    })
    assert product.status_code == 201, product.text
    for supply in (4, 6):
        response = await client.post("/stock/receipt", json={"shop_id": shop_id, "item_id": 1, "quantity": supply})
        assert response.status_code == 201, response.text

    async def batches():
        rows = await db_conn.fetch("SELECT qty_on_hand FROM stock_batches WHERE shop_id = $1 ORDER BY batch_id", shop_id)
        return [row["qty_on_hand"] for row in rows]

    def order(amount):
        return {
            "user_id": user_id, "shop_id": shop_id, "is_delivery": False,
            "recipient_name": "Анна", "recipient_phone": tag, "delivery_at": datetime.now(timezone.utc).isoformat(),
            "items": [{"product_id": product.json()["product_id"], "quantity": amount}]
        }

    assert await batches() == [4, 6]
    responses = await asyncio.gather(*(client.post("/orders/", json=order(amount), headers={"Idempotency-Key": str(uuid4())}) for _ in range(2)))
    assert sorted(r.status_code for r in responses) == [201, 409], [r.text for r in responses]
    order_id = next(r.json()["order_id"] for r in responses if r.status_code == 201)
    assert await batches() == [0, 10 - amount]
    assert await db_conn.fetchval("SELECT count(*) FROM orders WHERE shop_id = $1", shop_id) == 1

    responses = await asyncio.gather(*(client.post(f"/orders/{order_id}/cancel") for _ in range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409], [r.text for r in responses]
    assert await batches() == [4, 6]
    ledger = await db_conn.fetch(
        """
        SELECT operation_type, sum(qty_delta) AS quantity FROM stock_operations
        INNER JOIN stock_movements USING (operation_id) WHERE order_id = $1 GROUP BY operation_type
        """, order_id
    )
    assert {r["operation_type"]: r["quantity"] for r in ledger} == {"sale": -amount, "return": amount}

    history = await owner_conn.fetch(
        """
        SELECT old_data->>'status', new_data->>'status', changed_by FROM audit_log
        WHERE table_name = 'orders' AND operation = 'UPDATE' AND record_key = jsonb_build_object('order_id', $1::bigint)
        ORDER BY audit_id
        """, order_id
    )
    assert [tuple(row) for row in history] == [
        ("new", "assembling", "flower_app_user"), ("assembling", "cancelled", "flower_app_user")
    ]

    batch_id = await db_conn.fetchval("SELECT min(batch_id) FROM stock_batches WHERE shop_id = $1", shop_id)
    data = {"shop_id": shop_id, "batch_id": batch_id, "quantity": 3, "reason": "Повреждение"}
    foreign = await client.post("/stock/write-off", json={**data, "shop_id": 1})
    assert foreign.status_code == 409
    assert await batches() == [4, 6]
    responses = await asyncio.gather(*(client.post("/stock/write-off", json=data) for _ in range(2)))
    assert sorted(r.status_code for r in responses) == [201, 409]
    assert await batches() == [1, 6]

@pytest.mark.asyncio
async def test_seed_inventory_reconciles(db_conn):
    assert not await db_conn.fetchval(
        """
        SELECT EXISTS (SELECT 1 FROM stock_batches b LEFT JOIN stock_movements m USING (batch_id)
            GROUP BY b.batch_id HAVING b.qty_on_hand <> COALESCE(SUM(m.qty_delta), 0))
        """
    )
    assert not await db_conn.fetchval(
        """
        SELECT EXISTS (SELECT 1 FROM orders o WHERE status IN ('assembling', 'delivering', 'delivered')
            AND NOT EXISTS (SELECT 1 FROM stock_operations s WHERE s.order_id = o.order_id AND operation_type = 'sale'))
        """
    )

@pytest.mark.asyncio
async def test_return_after_expiry_and_cancellation_of_draft(owner_conn):
    service = OrderService(owner_conn)
    user_id = await owner_conn.fetchval(
        "INSERT INTO users (name, surname, phone_number) VALUES ('Тест', 'Срок', $1) RETURNING user_id",
        uuid4().hex[:12]
    )
    shop_id = await owner_conn.fetchval(
        "INSERT INTO shops (owner_id, name, address, phone_number) VALUES ($1, $2, 'Москва', $2) RETURNING shop_id",
        user_id, uuid4().hex[:12]
    )
    await owner_conn.execute("CALL receive_supply($1, 1, 4, NULL)", shop_id)
    await owner_conn.execute(
        "INSERT INTO item_prices (shop_id, item_id, valid_from, price) VALUES ($1, 1, now(), 100)", shop_id
    )
    order = await service.create_order(OrderCreate(
        shop_id=shop_id, user_id=user_id, recipient_name="Тест", recipient_phone="123",
        is_delivery=False, delivery_at=datetime.now(timezone.utc),
        items=[{"quantity": 1, "custom_components": [{"item_id": 1, "quantity": 3}]}]
    ), uuid4())
    await owner_conn.execute(
        "UPDATE stock_batches SET received_at = now() - interval '5 days', expires_at = now() - interval '1 hour' WHERE shop_id = $1",
        shop_id
    )
    assert (await service.cancel_order(order["order_id"]))["status"] == "cancelled"
    row = await owner_conn.fetchrow(
        "SELECT physical_quantity, available_quantity, expired_quantity FROM v_shop_stock WHERE shop_id = $1 AND item_id = 1",
        shop_id
    )
    assert tuple(row) == (4, 0, 4)
    draft = await owner_conn.fetchval(
        """
        INSERT INTO orders (user_id, shop_id, is_delivery, recipient_name, recipient_phone, delivery_at)
        VALUES ($1, $2, false, 'Тест', '123', now()) RETURNING order_id
        """, user_id, shop_id
    )
    assert (await service.cancel_order(draft))["status"] == "cancelled"
    assert await owner_conn.fetchval("SELECT count(*) FROM stock_operations WHERE order_id = $1", draft) == 0
