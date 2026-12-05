from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.shops import ShopBase, ShopCreate, ShopResponse, ShopRatingResponse
from app.repositories.shops import ShopRepository

router = APIRouter(prefix="/shops", tags=["Shops"])

@router.get("/", response_model=List[ShopResponse])
async def list_shops(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ShopRepository(conn)
    return await repo.get_all(limit, offset)

@router.get("/ratings", response_model=List[ShopRatingResponse])
async def list_shop_ratings(
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ShopRepository(conn)
    return await repo.get_ratings()

@router.get("/{shop_id}", response_model=ShopResponse)
async def get_shop(
    shop_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ShopRepository(conn)
    shop = await repo.get_by_id(shop_id)
    if not shop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Магазин не найден")
    return shop

@router.post("/", response_model=ShopResponse, status_code=status.HTTP_201_CREATED)
async def create_shop(
    data: ShopCreate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ShopRepository(conn)
    return await repo.create(data)

@router.put("/{shop_id}", response_model=ShopResponse)
async def update_shop(shop_id: int, data: ShopBase, conn: asyncpg.Connection = Depends(get_db_connection)):
    row = await conn.fetchrow(
        """
        UPDATE shops SET name = $2, address = $3, phone_number = $4, accepting_orders = $5
        WHERE shop_id = $1 RETURNING *
        """,
        shop_id, data.name, data.address, data.phone_number, data.accepting_orders
    )
    if not row:
        raise HTTPException(status_code=404, detail="Магазин не найден")
    return dict(row)

@router.delete("/{shop_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_shop(shop_id: int, conn: asyncpg.Connection = Depends(get_db_connection)):
    if not await conn.fetchval("DELETE FROM shops WHERE shop_id = $1 RETURNING shop_id", shop_id):
        raise HTTPException(status_code=404, detail="Магазин не найден")
