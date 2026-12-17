from typing import List, Optional
import asyncpg

ORDER_COLUMNS = (
    "order_id, user_id, shop_id, courier_id, status, is_delivery, "
    "recipient_name, recipient_phone, delivery_address, delivery_at, created_at"
)

class OrderRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_all(self, status: Optional[str] = None, shop_id: Optional[int] = None, limit: int = 50, offset: int = 0) -> List[dict]:
        query = f"SELECT {ORDER_COLUMNS} FROM orders WHERE 1=1"
        params = []
        if status is not None:
            params.append(status)
            query += f" AND status = ${len(params)}"
        if shop_id is not None:
            params.append(shop_id)
            query += f" AND shop_id = ${len(params)}"
        params.extend([limit, offset])
        query += f" ORDER BY created_at DESC, order_id DESC LIMIT ${len(params)-1} OFFSET ${len(params)}"

        rows = await self.conn.fetch(query, *params)
        return [dict(r) for r in rows]

    async def get_by_id(self, order_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow(f"SELECT {ORDER_COLUMNS} FROM orders WHERE order_id = $1", order_id)
        return dict(row) if row else None

    async def get_order_details(self, order_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow("SELECT * FROM v_order_details WHERE order_id = $1", order_id)
        return dict(row) if row else None

    async def update_status(self, order_id: int, status: str, courier_id: Optional[int] = None) -> Optional[dict]:
        if courier_id is not None:
            row = await self.conn.fetchrow(
                f"""
                UPDATE orders
                SET status = $1, courier_id = $2
                WHERE order_id = $3
                RETURNING {ORDER_COLUMNS}
                """,
                status, courier_id, order_id
            )
        else:
            row = await self.conn.fetchrow(
                f"""
                UPDATE orders
                SET status = $1
                WHERE order_id = $2
                RETURNING {ORDER_COLUMNS}
                """,
                status, order_id
            )
        return dict(row) if row else None
