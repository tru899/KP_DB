from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
import asyncpg
from app.db import get_db_connection
from app.schemas.users import UserCreate, UserUpdate, UserResponse
from app.repositories.users import UserRepository

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/", response_model=List[UserResponse])
async def list_users(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = UserRepository(conn)
    return await repo.get_all(limit, offset)

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = UserRepository(conn)
    user = await repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    return user

@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = UserRepository(conn)
    return await repo.create(data)

@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    data: UserUpdate,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = UserRepository(conn)
    user = await repo.update(user_id, data)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = UserRepository(conn)
    deleted = await repo.delete(user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
