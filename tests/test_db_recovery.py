from contextlib import AsyncExitStack, asynccontextmanager

import pytest

from app.db import get_db_connection, get_pool
from app.errors import FlowerAppException

@pytest.mark.asyncio
async def test_lost_connection_during_transaction(client):
    with pytest.raises(FlowerAppException) as error:
        async with asynccontextmanager(get_db_connection)() as conn:
            async with conn.transaction():
                await conn.execute("SELECT pg_terminate_backend(pg_backend_pid())")
    assert error.value.status_code == 503
    assert (await client.get("/shops/")).status_code == 200

@pytest.mark.asyncio
async def test_pool_exhaustion_recovers(client):
    pool = get_pool()
    async with AsyncExitStack() as stack:
        for _ in range(pool.get_max_size()):
            await stack.enter_async_context(pool.acquire())
        response = await client.get("/shops/")
        assert response.status_code == 503
    assert (await client.get("/shops/")).status_code == 200
