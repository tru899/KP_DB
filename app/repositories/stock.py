from typing import List, Optional
import asyncpg

class StockRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_batches(self, shop_id: Optional[int] = None, item_id: Optional[int] = None, only_available: bool = True) -> List[dict]:
        query = "SELECT * FROM stock_batches WHERE 1=1"
        params = []
        if shop_id is not None:
            params.append(shop_id)
            query += f" AND shop_id = ${len(params)}"
        if item_id is not None:
            params.append(item_id)
            query += f" AND item_id = ${len(params)}"
        if only_available:
            query += " AND qty_on_hand > 0 AND (expires_at IS NULL OR expires_at > now())"
        query += " ORDER BY expires_at ASC NULLS LAST, received_at ASC, batch_id ASC"

        rows = await self.conn.fetch(query, *params)
        return [dict(r) for r in rows]

    async def get_operations(self, shop_id: Optional[int] = None, limit: int = 50, offset: int = 0) -> List[dict]:
        query = "SELECT * FROM stock_operations WHERE 1=1"
        params = []
        if shop_id is not None:
            params.append(shop_id)
            query += f" AND shop_id = ${len(params)}"
        params.extend([limit, offset])
        query += f" ORDER BY created_at DESC, operation_id DESC LIMIT ${len(params)-1} OFFSET ${len(params)}"

        rows = await self.conn.fetch(query, *params)
        return [dict(r) for r in rows]

    async def receive_supply_procedure(self, shop_id: int, item_id: int, qty: int, comment: Optional[str] = None):
        await self.conn.execute("CALL receive_supply($1, $2, $3, $4)", shop_id, item_id, qty, comment)
