from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.stock import StockBatchResponse, StockOperationResponse, SupplyReceiptCreate
from app.repositories.stock import StockRepository
from app.services.stock import StockService
from app.schemas.stock import ItemPrice, StockBalance, StockWriteOff
from app.errors import FlowerAppException

router = APIRouter(prefix="/stock", tags=["Stock"])

@router.get("/batches", response_model=List[StockBatchResponse])
async def list_stock_batches(
    shop_id: Optional[int] = Query(None),
    item_id: Optional[int] = Query(None),
    only_available: bool = Query(True),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = StockRepository(conn)
    return await repo.get_batches(shop_id, item_id, only_available)

@router.get("/operations", response_model=List[StockOperationResponse])
async def list_stock_operations(
    shop_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = StockRepository(conn)
    return await repo.get_operations(shop_id, limit, offset)

@router.post("/receipt", status_code=status.HTTP_201_CREATED)
async def receive_supply(
    data: SupplyReceiptCreate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    service = StockService(conn)
    await service.register_supply(data.shop_id, data.item_id, data.quantity, data.comment)
    return {"success": True, "message": "Поставка успешно принята на склад"}

@router.get("/balances", response_model=List[StockBalance])
async def list_balances(
    shop_id: int,
    item_id: Optional[int] = None,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    rows = await conn.fetch(
        """
        SELECT * FROM v_shop_stock
        WHERE shop_id = $1 AND ($2::bigint IS NULL OR item_id = $2)
        ORDER BY item_id
        """,
        shop_id, item_id
    )
    return [dict(row) for row in rows]

@router.post("/write-off", status_code=status.HTTP_201_CREATED)
async def write_off(data: StockWriteOff, conn: asyncpg.Connection = Depends(get_db_connection)):
    try:
        await conn.execute("CALL write_off_batch($1, $2, $3, $4)", data.shop_id, data.batch_id, data.quantity, data.reason)
    except asyncpg.RaiseError as exc:
        raise FlowerAppException(exc.message, status_code=409) from exc
    return {"success": True}

@router.post("/prices", status_code=status.HTTP_201_CREATED)
async def set_item_price(data: ItemPrice, conn: asyncpg.Connection = Depends(get_db_connection)):
    await conn.execute("CALL set_item_price($1, $2, $3)", data.shop_id, data.item_id, data.price)
    return {"success": True}
