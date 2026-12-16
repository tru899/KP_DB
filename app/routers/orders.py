from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.orders import OrderCreate, OrderResponse, OrderDetailResponse
from app.repositories.orders import OrderRepository
from app.services.orders import OrderService

router = APIRouter(prefix="/orders", tags=["Orders"])

@router.get("/", response_model=List[OrderResponse])
async def list_orders(
    status: Optional[str] = Query(None),
    shop_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = OrderRepository(conn)
    return await repo.get_all(status, shop_id, limit, offset)

@router.get("/{order_id}/details", response_model=OrderDetailResponse)
async def get_order_details(
    order_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = OrderRepository(conn)
    order = await repo.get_order_details(order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заказ не найден")
    return order

@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = OrderRepository(conn)
    order = await repo.get_by_id(order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заказ не найден")
    return order

@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    data: OrderCreate,
    request_key: UUID = Header(..., alias="Idempotency-Key", description="UUID оформления. При повторе запроса используйте тот же UUID."),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    service = OrderService(conn)
    return await service.create_order(data, request_key)

@router.post("/{order_id}/assign-courier/{courier_id}", response_model=OrderResponse)
async def assign_courier(
    order_id: int,
    courier_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    service = OrderService(conn)
    return await service.assign_courier(order_id, courier_id)

@router.post("/{order_id}/complete-delivery", response_model=OrderResponse)
async def complete_delivery(
    order_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    service = OrderService(conn)
    return await service.complete_delivery(order_id)

@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    return await OrderService(conn).cancel_order(order_id)
