import os

import asyncpg
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.config import settings
from app.main import app

async def connect(user, password):
    return await asyncpg.connect(host=settings.postgres_host, port=settings.postgres_port,
                                 database=settings.postgres_db, user=user, password=password)

@pytest_asyncio.fixture
async def db_conn():
    conn = await connect(settings.postgres_user, settings.postgres_password)
    transaction = conn.transaction()
    await transaction.start()
    try:
        yield conn
    finally:
        await transaction.rollback()
        await conn.close()

@pytest_asyncio.fixture
async def owner_conn():
    conn = await connect("postgres", os.environ["TEST_OWNER_PASSWORD"])
    transaction = conn.transaction()
    await transaction.start()
    try:
        yield conn
    finally:
        await transaction.rollback()
        await conn.close()

@pytest_asyncio.fixture
async def client():
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
