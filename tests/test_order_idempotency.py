import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest
import pytest_asyncio

@pytest_asyncio.fixture
async def checkout(client):
    tag = uuid4().hex[:12]
    user = await client.post("/users/", json={"name": "Анна", "surname": "Тест", "phone_number": tag})
    assert user.status_code == 201
    user_id = user.json()["user_id"]
    shop = await client.post("/shops/", json={
        "owner_id": user_id, "name": tag, "address": "Москва", "phone_number": tag
    })
    assert shop.status_code == 201
    shop_id = shop.json()["shop_id"]
    product = await client.post("/products/", json={
        "shop_id": shop_id, "category_id": 1, "name": "Роза", "price": 100,
        "components": [{"item_id": 1, "quantity": 1}]
    })
    assert product.status_code == 201
    supply = await client.post("/stock/receipt", json={"shop_id": shop_id, "item_id": 1, "quantity": 10})
    assert supply.status_code == 201
    return {
        "user_id": user_id, "shop_id": shop_id, "is_delivery": False, "recipient_name": "Анна",
        "recipient_phone": tag, "delivery_at": datetime.now(timezone.utc).isoformat(),
        "items": [{"product_id": product.json()["product_id"], "quantity": 2}]
    }

async def order_counts(conn, shop_id):
    row = await conn.fetchrow(
        """
        SELECT (SELECT count(*) FROM orders WHERE shop_id = $1),
            (SELECT sum(qty_on_hand) FROM stock_batches WHERE shop_id = $1),
            (SELECT count(*) FROM stock_operations WHERE shop_id = $1 AND operation_type = 'sale'),
            (SELECT count(*) FROM order_requests INNER JOIN orders USING (order_id) WHERE shop_id = $1)
        """, shop_id
    )
    return tuple(row)

@pytest.mark.asyncio
async def test_concurrent_retries_and_replay_after_cancel(client, db_conn, checkout):
    headers = {"Idempotency-Key": str(uuid4())}
    replies = await asyncio.gather(*(client.post("/orders/", headers=headers, json=checkout) for _ in range(4)))
    assert all(r.status_code == 201 for r in replies), [r.text for r in replies]
    original = replies[0].json()
    assert all(r.json() == original for r in replies)
    assert await order_counts(db_conn, checkout["shop_id"]) == (1, 8, 1, 1)
    order_id = original["order_id"]
    assert (await client.post(f"/orders/{order_id}/cancel")).status_code == 200
    replay = await client.post("/orders/", headers=headers, json=dict(reversed(checkout.items())))
    assert replay.status_code == 201 and replay.json() == original
    assert (await client.get(f"/orders/{order_id}")).json()["status"] == "cancelled"
    assert await order_counts(db_conn, checkout["shop_id"]) == (1, 10, 1, 1)

@pytest.mark.asyncio
async def test_concurrent_different_payloads(client, db_conn, checkout):
    headers = {"Idempotency-Key": str(uuid4())}
    changed = {**checkout, "items": [{**checkout["items"][0], "quantity": 3}]}
    replies = await asyncio.gather(*(client.post("/orders/", headers=headers, json=data) for data in (checkout, changed)))
    assert sorted(r.status_code for r in replies) == [201, 409]
    taken = 2 if replies[0].status_code == 201 else 3
    assert await order_counts(db_conn, checkout["shop_id"]) == (1, 10 - taken, 1, 1)

@pytest.mark.asyncio
async def test_rollback_frees_key_and_paused_shop_replays(client, db_conn, checkout):
    checkout["items"][0]["quantity"] = 11
    headers = {"Idempotency-Key": str(uuid4())}
    failed = await client.post("/orders/", headers=headers, json=checkout)
    assert failed.status_code == 409
    assert await order_counts(db_conn, checkout["shop_id"]) == (0, 10, 0, 0)
    supply = await client.post("/stock/receipt", json={"shop_id": checkout["shop_id"], "item_id": 1, "quantity": 1})
    assert supply.status_code == 201
    created = await client.post("/orders/", headers=headers, json=checkout)
    assert created.status_code == 201
    assert not await db_conn.fetchval("SELECT accepting_orders FROM shops WHERE shop_id = $1", checkout["shop_id"])
    replay = await client.post("/orders/", headers=headers, json=checkout)
    assert replay.status_code == 201 and replay.json() == created.json()
    assert await order_counts(db_conn, checkout["shop_id"]) == (1, 0, 1, 1)

@pytest.mark.asyncio
async def test_key_scope_and_validation(client, db_conn, checkout):
    for headers in ({}, {"Idempotency-Key": ""}, {"Idempotency-Key": "invalid"}):
        assert (await client.post("/orders/", headers=headers, json=checkout)).status_code == 422
    assert await order_counts(db_conn, checkout["shop_id"]) == (0, 10, 0, 0)
    key = str(uuid4())
    order_ids = set()
    for user_id, request_key in [(checkout["user_id"], key), (10, key), (checkout["user_id"], str(uuid4()))]:
        reply = await client.post("/orders/", headers={"Idempotency-Key": request_key}, json={**checkout, "user_id": user_id})
        assert reply.status_code == 201
        order_ids.add(reply.json()["order_id"])
    assert len(order_ids) == 3
    assert await order_counts(db_conn, checkout["shop_id"]) == (3, 4, 3, 3)
