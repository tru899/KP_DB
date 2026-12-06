from typing import Optional
import asyncpg
from app.repositories.stock import StockRepository

class StockService:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn
        self.repo = StockRepository(conn)

    async def register_supply(self, shop_id: int, item_id: int, quantity: int, comment: Optional[str] = None):

        await self.repo.receive_supply_procedure(shop_id, item_id, quantity, comment)
