import pytest
import asyncpg
from app.services.stock import StockService

@pytest.mark.asyncio
async def test_receive_supply_procedure(db_conn: asyncpg.Connection):

    service = StockService(db_conn)

    await service.register_supply(shop_id=1, item_id=1, quantity=50, comment="Тестовая поставка роз")

    op = await db_conn.fetchrow(
        """
        SELECT * FROM stock_operations
        WHERE shop_id = 1 AND comment = 'Тестовая поставка роз'
        ORDER BY created_at DESC LIMIT 1
        """
    )
    assert op is not None
    assert op["operation_type"] == "receipt"

    mov = await db_conn.fetchrow(
        "SELECT * FROM stock_movements WHERE operation_id = $1",
        op["operation_id"]
    )
    assert mov is not None
    assert mov["qty_delta"] == 50

    batch = await db_conn.fetchrow(
        "SELECT * FROM stock_batches WHERE batch_id = $1",
        mov["batch_id"]
    )
    assert batch["qty_initial"] == 50
    assert batch["qty_on_hand"] == 50
    assert batch["expires_at"] is not None
