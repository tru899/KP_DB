from datetime import timezone
from hashlib import sha256
from typing import Dict, Any
from uuid import UUID
import asyncpg
from app.schemas.orders import OrderCreate, OrderResponse
from app.repositories.orders import ORDER_COLUMNS, OrderRepository
from app.errors import FlowerAppException, InsufficientStockError

class OrderService:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def create_order(self, data: OrderCreate, request_key: UUID) -> Dict[str, Any]:
        canonical = data
        if data.delivery_at.tzinfo is not None:
            canonical = data.model_copy(update={"delivery_at": data.delivery_at.astimezone(timezone.utc)})
        request_hash = sha256(canonical.model_dump_json().encode()).digest()

        async with self.conn.transaction():

            await self.conn.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended($1, 0))",
                f"order:{data.user_id}:{request_key}"
            )
            previous = await self.conn.fetchrow(
                "SELECT request_hash, response FROM order_requests WHERE user_id = $1 AND request_key = $2",
                data.user_id, request_key
            )
            if previous:
                if previous["request_hash"] != request_hash:
                    raise FlowerAppException("Этот Idempotency-Key уже использован для другого запроса", status_code=409)
                return OrderResponse.model_validate_json(previous["response"]).model_dump()

            shop = await self.conn.fetchrow(
                "SELECT name, accepting_orders FROM shops WHERE shop_id = $1 FOR NO KEY UPDATE",
                data.shop_id
            )
            if not shop:
                raise FlowerAppException(f"Магазин с id {data.shop_id} не найден", status_code=404)
            if not shop["accepting_orders"]:
                raise FlowerAppException(f"Магазин '{shop['name']}' временно не принимает заказы", status_code=409)

            order_id = await self.conn.fetchval(
                """
                INSERT INTO orders (
                    user_id, shop_id, status, is_delivery,
                    recipient_name, recipient_phone, delivery_address, delivery_at
                )
                VALUES ($1, $2, 'new', $3, $4, $5, $6, $7)
                RETURNING order_id
                """,
                data.user_id, data.shop_id, data.is_delivery,
                data.recipient_name, data.recipient_phone, data.delivery_address, data.delivery_at
            )

            for item in data.items:
                if item.product_id is not None:

                    prod = await self.conn.fetchrow(
                        "SELECT price FROM products WHERE product_id = $1 AND shop_id = $2 AND is_active",
                        item.product_id, data.shop_id
                    )
                    if not prod:
                        raise FlowerAppException(f"Товар {item.product_id} не найден в данном магазине", status_code=404)
                    unit_price = prod["price"]

                    oi_row = await self.conn.fetchrow(
                        """
                        INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                        VALUES ($1, $2, $3, $4)
                        RETURNING order_item_id
                        """,
                        order_id, item.product_id, item.quantity, unit_price
                    )
                    oi_id = oi_row["order_item_id"]

                    await self.conn.execute(
                        """
                        INSERT INTO order_item_components (order_item_id, item_id, quantity)
                        SELECT $1, item_id, quantity
                        FROM product_components
                        WHERE product_id = $2
                        """,
                        oi_id, item.product_id
                    )
                else:

                    if not item.custom_components:
                        raise FlowerAppException("Для своего букета необходимо указать custom_components", status_code=400)

                    total_custom_price = 0
                    component_inserts = []
                    for comp in item.custom_components:
                        price_row = await self.conn.fetchrow(
                            """
                            SELECT price FROM item_prices
                            WHERE shop_id = $1 AND item_id = $2 AND valid_from <= now() AND (valid_to IS NULL OR valid_to > now())
                            """,
                            data.shop_id, comp.item_id
                        )
                        if not price_row:
                            raise FlowerAppException(f"Не найдена цена для компонента {comp.item_id}", status_code=400)
                        item_cost = price_row["price"] * comp.quantity
                        total_custom_price += item_cost
                        component_inserts.append((comp.item_id, comp.quantity))

                    oi_row = await self.conn.fetchrow(
                        """
                        INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                        VALUES ($1, NULL, $2, $3)
                        RETURNING order_item_id
                        """,
                        order_id, item.quantity, total_custom_price
                    )
                    oi_id = oi_row["order_item_id"]

                    for comp_item_id, comp_qty in component_inserts:
                        await self.conn.execute(
                            """
                            INSERT INTO order_item_components (order_item_id, item_id, quantity)
                            VALUES ($1, $2, $3)
                            """,
                            oi_id, comp_item_id, comp_qty
                        )

            try:
                await self.conn.execute("CALL process_order_stock_fifo($1)", order_id)
            except asyncpg.RaiseError as e:
                raise InsufficientStockError(f"Ошибка резервирования склада: {e.message}")

            order = await OrderRepository(self.conn).get_by_id(order_id)
            await self.conn.execute(
                """
                INSERT INTO order_requests (user_id, request_key, request_hash, order_id, response)
                VALUES ($1, $2, $3, $4, $5)
                """,
                data.user_id, request_key, request_hash, order_id, OrderResponse.model_validate(order).model_dump_json()
            )
            return order

    async def assign_courier(self, order_id: int, courier_id: int) -> Dict[str, Any]:

        async with self.conn.transaction():

            courier = await self.conn.fetchrow(
                "SELECT is_active FROM couriers WHERE courier_id = $1",
                courier_id
            )
            if not courier or not courier["is_active"]:
                raise FlowerAppException(f"Курьер {courier_id} не найден или не активен", status_code=400)

            active_delivery = await self.conn.fetchrow(
                "SELECT order_id FROM orders WHERE courier_id = $1 AND status = 'delivering'",
                courier_id
            )
            if active_delivery:
                raise FlowerAppException(
                    f"Курьер {courier_id} уже выполняет заказ #{active_delivery['order_id']}. Назначение невозможно.",
                    status_code=409
                )

            row = await self.conn.fetchrow(
                f"""
                UPDATE orders
                SET courier_id = $1, status = 'delivering'
                WHERE order_id = $2 AND status = 'assembling' AND is_delivery
                RETURNING {ORDER_COLUMNS}
                """,
                courier_id, order_id
            )
            if not row:
                raise FlowerAppException(f"Заказ #{order_id} недоступен для назначения курьера", status_code=409)
            return dict(row)

    async def complete_delivery(self, order_id: int) -> Dict[str, Any]:

        row = await self.conn.fetchrow(
            f"""
            UPDATE orders
            SET status = 'delivered'
            WHERE order_id = $1 AND (status = 'delivering' OR (status = 'assembling' AND NOT is_delivery))
            RETURNING {ORDER_COLUMNS}
            """,
            order_id
        )
        if not row:
            raise FlowerAppException(f"Заказ #{order_id} недоступен для выдачи", status_code=400)
        return dict(row)

    async def cancel_order(self, order_id: int) -> Dict[str, Any]:
        async with self.conn.transaction():
            try:
                await self.conn.execute("CALL cancel_order($1)", order_id)
            except asyncpg.NoDataFoundError as exc:
                raise FlowerAppException(exc.message, status_code=404) from exc
            except asyncpg.RaiseError as exc:
                raise FlowerAppException(exc.message, status_code=409) from exc
            return await OrderRepository(self.conn).get_by_id(order_id)
