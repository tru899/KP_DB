from socket import gaierror
from typing import AsyncGenerator
import asyncpg
from app.config import settings
from app.errors import FlowerAppException

_pool: asyncpg.Pool = None
_connection_errors = (ConnectionError, gaierror, asyncpg.PostgresConnectionError, asyncpg.CannotConnectNowError,
                      asyncpg.AdminShutdownError, asyncpg.CrashShutdownError, asyncpg.TooManyConnectionsError)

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
            timeout=5,
            command_timeout=30,
        )

async def close_db_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None

async def get_db_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    try:
        if _pool is None:
            await init_db_pool()
        async with _pool.acquire(timeout=5) as connection:
            yield connection
    except TimeoutError as exc:
        raise FlowerAppException("Истекло время ожидания базы данных", status_code=503) from exc
    except asyncpg.InterfaceError as exc:
        if not isinstance(exc.__context__, _connection_errors):
            raise
        raise FlowerAppException("База данных временно недоступна", status_code=503) from exc
    except _connection_errors as exc:
        raise FlowerAppException("База данных временно недоступна", status_code=503) from exc

def get_pool() -> asyncpg.Pool:
    global _pool
    return _pool
