from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import asyncpg

from app.config import settings
from app.db import init_db_pool, close_db_pool
from app.errors import FlowerAppException, app_exception_handler, asyncpg_exception_handler
from app.routers import users, shops, products, orders, reviews, stock, reports

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db_pool()
    try:
        yield
    finally:
        await close_db_pool()

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="REST API для информационной системы курсового проекта «Маркетплейс цветов» (PostgreSQL + FastAPI)",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(FlowerAppException, app_exception_handler)
app.add_exception_handler(asyncpg.PostgresError, asyncpg_exception_handler)

app.include_router(users.router)
app.include_router(shops.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(reviews.router)
app.include_router(stock.router)
app.include_router(reports.router)

@app.get("/", tags=["Health"])
async def root():
    return {
        "message": "Flower Marketplace API is running",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}
