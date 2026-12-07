from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.reviews import ReviewCreate, ReviewResponse
from app.repositories.reviews import ReviewRepository

router = APIRouter(prefix="/reviews", tags=["Reviews"])

@router.get("/", response_model=List[ReviewResponse])
async def list_reviews(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReviewRepository(conn)
    return await repo.get_all(limit, offset)

@router.get("/{order_id}", response_model=ReviewResponse)
async def get_review(
    order_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReviewRepository(conn)
    review = await repo.get_by_order_id(order_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Отзыв для данного заказа не найден")
    return review

@router.post("/", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    data: ReviewCreate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReviewRepository(conn)
    return await repo.create(data)
