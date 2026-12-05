from typing import List, Optional
import asyncpg
from app.schemas.users import UserCreate, UserUpdate

class UserRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_all(self, limit: int = 50, offset: int = 0) -> List[dict]:
        rows = await self.conn.fetch(
            "SELECT user_id, name, surname, address, phone_number FROM users ORDER BY user_id LIMIT $1 OFFSET $2",
            limit, offset
        )
        return [dict(r) for r in rows]

    async def get_by_id(self, user_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow(
            "SELECT user_id, name, surname, address, phone_number FROM users WHERE user_id = $1",
            user_id
        )
        return dict(row) if row else None

    async def create(self, user: UserCreate) -> dict:
        row = await self.conn.fetchrow(
            """
            INSERT INTO users (name, surname, address, phone_number)
            VALUES ($1, $2, $3, $4)
            RETURNING user_id, name, surname, address, phone_number
            """,
            user.name, user.surname, user.address, user.phone_number
        )
        return dict(row)

    async def update(self, user_id: int, user: UserUpdate) -> Optional[dict]:
        row = await self.conn.fetchrow(
            """
            UPDATE users
            SET name = COALESCE($1, name),
                surname = COALESCE($2, surname),
                address = CASE WHEN $6 THEN $3 ELSE address END,
                phone_number = COALESCE($4, phone_number)
            WHERE user_id = $5
            RETURNING user_id, name, surname, address, phone_number
            """,
            user.name, user.surname, user.address, user.phone_number, user_id, "address" in user.model_fields_set
        )
        return dict(row) if row else None

    async def delete(self, user_id: int) -> bool:
        result = await self.conn.execute("DELETE FROM users WHERE user_id = $1", user_id)
        return result == "DELETE 1"
