from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx

def demo(api):
    tag = uuid4().hex[:12]

    def post(path, data):
        response = api.post(path, json=data)
        response.raise_for_status()
        return response.json()

    user_id = post("/users/", {"name": "Демо", "surname": "Заказ", "phone_number": tag})["user_id"]
    shop_id = post("/shops/", {
        "name": f"Демо {tag}", "address": "Москва", "phone_number": tag, "owner_id": user_id
    })["shop_id"]
    product_id = post("/products/", {
        "name": "Роза", "shop_id": shop_id, "category_id": 1, "price": 200,
        "components": [{"item_id": 1, "quantity": 1}]
    })["product_id"]
    post("/stock/receipt", {"shop_id": shop_id, "item_id": 1, "quantity": 10})
    body = {
        "user_id": user_id, "shop_id": shop_id, "is_delivery": False, "recipient_name": "Анна",
        "recipient_phone": tag, "delivery_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "items": [{"product_id": product_id, "quantity": 2}]
    }
    key = {"Idempotency-Key": str(uuid4())}

    def check_stock(expected):
        result = api.get("/stock/balances", params={"shop_id": shop_id, "item_id": 1})
        result.raise_for_status()
        actual = result.json()[0]["available_quantity"]
        assert actual == expected, (actual, expected)
        print(f"  Доступно роз: {actual}")

    def submit(headers):
        return api.post("/orders/", headers=headers, json=body)

    print(f"Магазин {shop_id}, покупатель {user_id}, ключ {key['Idempotency-Key']}")
    check_stock(10)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(submit, [key, key])
    assert first.status_code == second.status_code == 201 and first.json() == second.json()
    order_id = first.json()["order_id"]
    print(f"Два параллельных оформления: 201 и 201, в обоих ответах заказ {order_id}")
    check_stock(8)

    changed = {**body, "items": [{"product_id": product_id, "quantity": 3}]}
    conflict = api.post("/orders/", headers=key, json=changed)
    assert conflict.status_code == 409, conflict.text
    print(f"Тот же ключ, изменённая корзина: 409. {conflict.json()['error']}")
    check_stock(8)

    other = submit({"Idempotency-Key": str(uuid4())})
    assert other.status_code == 201 and other.json()["order_id"] != order_id
    print(f"Та же корзина с новым ключом: отдельный заказ {other.json()['order_id']}")
    check_stock(6)

    api.post(f"/orders/{order_id}/cancel").raise_for_status()
    replay = submit(key)
    assert replay.status_code == 201 and replay.json() == first.json()
    current = api.get(f"/orders/{order_id}")
    current.raise_for_status()
    assert current.json()["status"] == "cancelled"
    print(f"Повтор после отмены: POST вернул исходный ответ, GET показывает cancelled для заказа {order_id}")
    check_stock(8)

    missing_key = submit({})
    assert missing_key.status_code == 422, missing_key.text
    print("Оформление без ключа: 422")
    check_stock(8)

    shortage_key = {"Idempotency-Key": str(uuid4())}
    larger = {**body, "items": [{"product_id": product_id, "quantity": 9}]}
    shortage = api.post("/orders/", headers=shortage_key, json=larger)
    assert shortage.status_code == 409, shortage.text
    print("Заказ девяти роз при остатке восемь: 409")
    check_stock(8)
    post("/stock/receipt", {"shop_id": shop_id, "item_id": 1, "quantity": 1})
    retry = api.post("/orders/", headers=shortage_key, json=larger)
    assert retry.status_code == 201, retry.text
    print(f"После поставки одной розы повтор с тем же ключом создал заказ {retry.json()['order_id']}")
    check_stock(0)

if __name__ == "__main__":
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=40) as api:
        demo(api)
