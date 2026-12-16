from uuid import uuid4
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_crud_users(client: AsyncClient):

    create_payload = {
        "name": "Тест",
        "surname": "Пользователь",
        "address": "ул. Тестовая 10",
        "phone_number": "+79998889900"
    }
    res_create = await client.post("/users/", json=create_payload)
    assert res_create.status_code == 201
    user_id = res_create.json()["user_id"]

    res_get = await client.get(f"/users/{user_id}")
    assert res_get.status_code == 200
    assert res_get.json()["name"] == "Тест"

    res_update = await client.patch(f"/users/{user_id}", json={"address": "ул. Новая 20"})
    assert res_update.status_code == 200
    assert res_update.json()["address"] == "ул. Новая 20"

    res_delete = await client.delete(f"/users/{user_id}")
    assert res_delete.status_code == 204

@pytest.mark.asyncio
async def test_analytical_report_revenue(client: AsyncClient):

    response = await client.get("/reports/revenue")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0

    first = data[0]
    assert "shop_id" in first
    assert "total_revenue" in first
    assert "delivered_orders_count" in first
    shop = next(row for row in data if row["shop_id"] == 1)
    assert shop["delivered_orders_count"] == 30
    assert float(shop["total_revenue"]) == 227700
    if len(data) > 1:
        assert float(data[0]["total_revenue"]) >= float(data[1]["total_revenue"])

@pytest.mark.asyncio
async def test_analytical_report_availability_view(client: AsyncClient):

    response = await client.get("/products/availability")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    first = data[0]
    assert "product_id" in first
    assert "available_quantity" in first
    assert "in_stock" in first
    assert next(row for row in data if row["product_id"] == 1)["available_quantity"] == 14

@pytest.mark.asyncio
async def test_analytical_report_shop_ratings_matview(client: AsyncClient):

    response = await client.get("/shops/ratings")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    first = data[0]
    assert "shop_id" in first
    assert "avg_rating" in first
    shop = next(row for row in data if row["shop_id"] == 1)
    assert shop["total_reviews"] == 28
    assert float(shop["avg_rating"]) == 3.57


@pytest.mark.asyncio
async def test_catalog_price_sort_and_page(client: AsyncClient):
    params = {"shop_id": 1, "sort": "-price", "limit": 2, "offset": 1}
    response = await client.get("/products/", params=params)
    assert response.status_code == 200
    assert [row["product_id"] for row in response.json()] == [1, 3]

@pytest.mark.asyncio
@pytest.mark.parametrize("path", [
    "/stock/batches?shop_id=0", "/stock/batches?item_id=0", "/stock/operations?shop_id=0",
    "/orders/?shop_id=0", "/orders/?status="
])
async def test_explicit_empty_filter(client, path):
    response = await client.get(path)
    assert response.status_code == 200
    assert response.json() == []

@pytest.mark.asyncio
async def test_integer_range(client, db_conn):
    count = await db_conn.fetchval("SELECT count(*) FROM stock_operations")
    receipt = await client.post("/stock/receipt", json={"shop_id": 1, "item_id": 1, "quantity": 2**31})
    assert receipt.status_code == 422
    assert await db_conn.fetchval("SELECT count(*) FROM stock_operations") == count
    response = await client.get(f"/users/{2**63}")
    assert response.status_code == 400
    assert response.json()["error"] and "None" not in response.json()["error"]

@pytest.mark.asyncio
async def test_price_precision(client):
    response = await client.post("/products/", json={
        "shop_id": 1, "category_id": 1, "name": "Цена с округлением", "price": "19.999",
        "components": [{"item_id": 1, "quantity": 1}]
    })
    assert response.status_code == 422

@pytest.mark.asyncio
@pytest.mark.parametrize("address", [None, "", "   "])
async def test_delivery_requires_address(client, address):
    response = await client.post("/orders/", headers={"Idempotency-Key": str(uuid4())}, json={
        "shop_id": 1, "user_id": 10, "is_delivery": True, "recipient_name": "Тест",
        "recipient_phone": "123", "delivery_address": address, "delivery_at": "2026-12-20T10:00:00Z",
        "items": [{"product_id": 1, "quantity": 1}]
    })
    assert response.status_code == 422
