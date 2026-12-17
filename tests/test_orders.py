from uuid import uuid4
import pytest
from datetime import datetime, timedelta
import asyncpg
from app.services.orders import OrderService
from app.schemas.orders import OrderCreate, OrderItemCreate, OrderItemComponentCreate
from app.errors import InsufficientStockError

@pytest.mark.asyncio
async def test_create_order_with_stock_fifo(db_conn: asyncpg.Connection):

    service = OrderService(db_conn)

    row_before = await db_conn.fetchrow(
        "SELECT SUM(qty_on_hand) AS total FROM stock_batches WHERE shop_id = 1 AND item_id = 1"
    )
    stock_before = row_before["total"]

    order_data = OrderCreate(
        user_id=10,
        shop_id=1,
        is_delivery=True,
        recipient_name="Тестовый Заказчик",
        recipient_phone="+79998887766",
        delivery_address="г. Москва, ул. Арбат 1",
        delivery_at=datetime.now() + timedelta(days=1),
        items=[
            OrderItemCreate(product_id=1, quantity=1)
        ]
    )

    created_order = await service.create_order(order_data, uuid4())
    assert created_order["order_id"] is not None
    assert created_order["status"] == "assembling"

    row_after = await db_conn.fetchrow(
        "SELECT SUM(qty_on_hand) AS total FROM stock_batches WHERE shop_id = 1 AND item_id = 1"
    )
    stock_after = row_after["total"]
    assert stock_before - stock_after == 25

@pytest.mark.asyncio
async def test_order_rollback_on_insufficient_stock(db_conn: asyncpg.Connection):

    service = OrderService(db_conn)

    order_data = OrderCreate(
        user_id=10,
        shop_id=1,
        is_delivery=True,
        recipient_name="Покупатель Овербукинг",
        recipient_phone="+79990001122",
        delivery_address="г. Москва, ул. Ленина 5",
        delivery_at=datetime.now() + timedelta(days=1),
        items=[
            OrderItemCreate(product_id=1, quantity=100000)
        ]
    )

    with pytest.raises(InsufficientStockError):
        await service.create_order(order_data, uuid4())

    orphan_order = await db_conn.fetchrow(
        "SELECT * FROM orders WHERE recipient_name = 'Покупатель Овербукинг'"
    )
    assert orphan_order is None

@pytest.mark.asyncio
async def test_create_custom_bouquet_order(db_conn: asyncpg.Connection):

    service = OrderService(db_conn)

    order_data = OrderCreate(
        user_id=12,
        shop_id=1,
        is_delivery=False,
        recipient_name="Любитель Кастома",
        recipient_phone="+79995554433",
        delivery_at=datetime.now() + timedelta(days=1),
        items=[
            OrderItemCreate(
                product_id=None,
                quantity=1,
                custom_components=[
                    OrderItemComponentCreate(item_id=1, quantity=5),
                    OrderItemComponentCreate(item_id=14, quantity=2)
                ]
            )
        ]
    )

    created_order = await service.create_order(order_data, uuid4())
    assert created_order["order_id"] is not None

    oi = await db_conn.fetchrow(
        "SELECT * FROM order_items WHERE order_id = $1",
        created_order["order_id"]
    )
    assert oi["product_id"] is None
    assert oi["unit_price"] > 0
