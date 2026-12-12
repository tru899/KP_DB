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
