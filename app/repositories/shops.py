from typing import List, Optional
import asyncpg
from app.schemas.shops import ShopCreate

class ShopRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_all(self, limit: int = 50, offset: int = 0) -> List[dict]:
        rows = await self.conn.fetch(
            """
            SELECT shop_id, owner_id, name, address, phone_number, accepting_orders
            FROM shops
            ORDER BY shop_id
            LIMIT $1 OFFSET $2
            """,
            limit, offset
        )
        return [dict(r) for r in rows]

    async def get_by_id(self, shop_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow(
            """
            SELECT shop_id, owner_id, name, address, phone_number, accepting_orders
            FROM shops
            WHERE shop_id = $1
            """,
            shop_id
        )
        return dict(row) if row else None

    async def create(self, shop: ShopCreate) -> dict:
        row = await self.conn.fetchrow(
            """
            INSERT INTO shops (owner_id, name, address, phone_number, accepting_orders)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING shop_id, owner_id, name, address, phone_number, accepting_orders
            """,
            shop.owner_id, shop.name, shop.address, shop.phone_number, shop.accepting_orders
        )
        return dict(row)

    async def get_ratings(self) -> List[dict]:
        rows = await self.conn.fetch(
            """
            SELECT shop_id, shop_name, total_reviews, avg_rating, count_5_stars, count_1_stars
            FROM mv_shop_ratings
            ORDER BY avg_rating DESC NULLS LAST, total_reviews DESC
            """
        )
        return [dict(r) for r in rows]
