import asyncio
import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
import pytest_asyncio

from tests.conftest import connect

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

@pytest.mark.asyncio
@pytest.mark.parametrize(("lock_target", "fresh_stock"), [("shop", False), ("shop", True), ("batch", True)])
async def test_batch_expires_while_order_waits(client, db_conn, checkout, lock_target, fresh_stock):
    shop_id = checkout["shop_id"]
    expired_id = await db_conn.fetchval("SELECT batch_id FROM stock_batches WHERE shop_id = $1", shop_id)
    if fresh_stock:
        response = await client.post("/stock/receipt", json={"shop_id": shop_id, "item_id": 1, "quantity": 4})
        assert response.status_code == 201, response.text

    owner = await connect("postgres", os.environ["TEST_OWNER_PASSWORD"])
    pending = None
    try:
        expires_at = await owner.fetchval(
            """
            UPDATE stock_batches SET expires_at = clock_timestamp() + interval '3 seconds'
            WHERE batch_id = $1 RETURNING expires_at
            """, expired_id
        )
        async with owner.transaction():
            if lock_target == "shop":
                await owner.execute("SELECT shop_id FROM shops WHERE shop_id = $1 FOR NO KEY UPDATE", shop_id)
            else:
                await owner.execute("SELECT batch_id FROM stock_batches WHERE batch_id = $1 FOR UPDATE", expired_id)

            pending = asyncio.create_task(client.post(
                "/orders/", headers={"Idempotency-Key": str(uuid4())}, json=checkout
            ))

            async with asyncio.timeout(2.5):
                while not await owner.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted AND $1 = ANY(pg_blocking_pids(pid)))",
                    owner.get_server_pid()
                ):
                    await asyncio.sleep(0.01)

            assert await owner.fetchval("SELECT clock_timestamp() < $1::timestamptz", expires_at)
            await owner.execute(
                "SELECT pg_sleep(GREATEST(0, EXTRACT(EPOCH FROM $1::timestamptz - clock_timestamp()))::double precision)",
                expires_at
            )
        response = await asyncio.wait_for(pending, timeout=5)
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
        await owner.close()

    assert await db_conn.fetchval("SELECT qty_on_hand FROM stock_batches WHERE batch_id = $1", expired_id) == 10
    if fresh_stock:
        assert response.status_code == 201, response.text
        assert await order_counts(db_conn, shop_id) == (1, 12, 1, 1)
        movements = await db_conn.fetch(
            """
            SELECT m.batch_id, m.qty_delta, b.expires_at > clock_timestamp() AS fresh
            FROM stock_movements m
            INNER JOIN stock_operations o USING (operation_id)
            INNER JOIN stock_batches b USING (batch_id)
            WHERE o.order_id = $1 AND o.operation_type = 'sale'
            """, response.json()["order_id"]
        )
        assert len(movements) == 1
        assert movements[0]["batch_id"] != expired_id
        assert (movements[0]["qty_delta"], movements[0]["fresh"]) == (-2, True)
    else:
        assert response.status_code == 409, response.text
        assert "Недостаточно остатков" in response.json()["error"]
        assert await order_counts(db_conn, shop_id) == (0, 10, 0, 0)
