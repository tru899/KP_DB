from typing import List, Dict, Any, Literal
from fastapi import APIRouter, Depends
import asyncpg
from app.db import get_db_connection
from app.repositories.reports import ReportRepository

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])

@router.get("/revenue", response_model=List[Dict[str, Any]])
async def report_revenue_by_shop(
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReportRepository(conn)
    return await repo.get_shop_revenue()

@router.get("/expiring-flowers", response_model=List[Dict[str, Any]])
async def report_expiring_flowers(
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReportRepository(conn)
    return await repo.run_report("expiring_flowers")

@router.get("/cohort-ltv", response_model=List[Dict[str, Any]])
async def report_cohort_ltv(
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReportRepository(conn)
    return await repo.run_report("cohort_ltv")

@router.get("/abc-analysis", response_model=List[Dict[str, Any]])
async def report_abc_analysis(
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    repo = ReportRepository(conn)
    return await repo.run_report("abc_analysis")

@router.get("/operational/{report}", response_model=List[Dict[str, Any]])
async def operational_report(
    report: Literal["high_check", "inactive_buyers", "free_couriers", "top_products", "shop_daily", "daily_growth", "courier_ranking"],
    conn: asyncpg.Connection = Depends(get_db_connection)
):
    return await ReportRepository(conn).run_report(report)
