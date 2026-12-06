from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.products import ProductCreate, ProductEdit, ProductResponse, ProductAvailabilityResponse
from app.repositories.products import ProductRepository

router = APIRouter(prefix="/products", tags=["Products"])

@router.get("/", response_model=List[ProductResponse])
async def list_products(
    shop_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    sort: Literal["id", "price", "-price"] = "id",
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ProductRepository(conn)
    return await repo.get_all(shop_id, category_id, limit, offset, sort)

@router.get("/availability", response_model=List[ProductAvailabilityResponse])
async def list_product_availability(
    shop_id: Optional[int] = Query(None),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ProductRepository(conn)
    return await repo.get_availability(shop_id)

@router.get("/categories")
async def list_categories(conn: asyncpg.Connection = Depends(get_db_connection)):
    rows = await conn.fetch("SELECT category_id, name FROM categories ORDER BY category_id")
    return [dict(row) for row in rows]

@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ProductRepository(conn)
    prod = await repo.get_by_id(product_id)
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Товар не найден")
    return prod

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ProductRepository(conn)
    return await repo.create(data)

@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(product_id: int, data: ProductEdit, conn: asyncpg.Connection = Depends(get_db_connection)):
    row = await conn.fetchrow(
        "UPDATE products SET name = $2, price = $3, is_active = $4 WHERE product_id = $1 RETURNING *",
        product_id, data.name, data.price, data.is_active
    )
    if not row:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return dict(row)

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_product(product_id: int, conn: asyncpg.Connection = Depends(get_db_connection)):
    if not await conn.fetchval("UPDATE products SET is_active = false WHERE product_id = $1 RETURNING product_id", product_id):
        raise HTTPException(status_code=404, detail="Товар не найден")
