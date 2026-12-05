from typing import AsyncGenerator
import asyncpg
from app.config import settings

_pool: asyncpg.Pool = None

async def init_db_pool():
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            host=settings.postgres_host,
            port=settings.postgres_port,
            database=settings.postgres_db,
            user=settings.postgres_user,
            password=settings.postgres_password,
            min_size=2,
            max_size=10,
        )

async def close_db_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None

async def get_db_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    global _pool
    if _pool is None:
        await init_db_pool()
    async with _pool.acquire() as connection:
        yield connection

def get_pool() -> asyncpg.Pool:
    global _pool
    return _pool
