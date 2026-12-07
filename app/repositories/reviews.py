from typing import List, Optional
import asyncpg
from app.schemas.reviews import ReviewCreate

class ReviewRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_all(self, limit: int = 50, offset: int = 0) -> List[dict]:
        rows = await self.conn.fetch(
            "SELECT order_id, rating, comment, created_at FROM reviews ORDER BY created_at DESC LIMIT $1 OFFSET $2",
            limit, offset
        )
        return [dict(r) for r in rows]

    async def get_by_order_id(self, order_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow(
            "SELECT order_id, rating, comment, created_at FROM reviews WHERE order_id = $1",
            order_id
        )
        return dict(row) if row else None

    async def create(self, review: ReviewCreate) -> dict:
        row = await self.conn.fetchrow(
            """
            INSERT INTO reviews (order_id, rating, comment)
            VALUES ($1, $2, $3)
            RETURNING order_id, rating, comment, created_at
            """,
            review.order_id, review.rating, review.comment
        )
        return dict(row)
