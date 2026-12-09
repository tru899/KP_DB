from pathlib import Path
from typing import List, Dict, Any
import asyncpg

class ReportRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_shop_revenue(self) -> List[Dict[str, Any]]:
        query = """
        SELECT
            s.shop_id,
            s.name AS shop_name,
            COUNT(DISTINCT o.order_id) AS delivered_orders_count,
            SUM(oi.quantity * oi.unit_price) AS total_revenue,
            ROUND(AVG(oi.quantity * oi.unit_price), 2) AS avg_item_amount,
            ROUND(SUM(oi.quantity * oi.unit_price) / COUNT(DISTINCT o.order_id), 2) AS avg_order_check
        FROM shops s
        INNER JOIN orders o ON o.shop_id = s.shop_id
        INNER JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'delivered'
        GROUP BY s.shop_id, s.name
        ORDER BY total_revenue DESC
        """
        rows = await self.conn.fetch(query)
        return [dict(r) for r in rows]

    async def run_report(self, name: str) -> List[Dict[str, Any]]:
        query = (Path(__file__).resolve().parents[2] / "db" / "queries" / (name + ".sql")).read_text()
        rows = await self.conn.fetch(query)
        return [dict(r) for r in rows]
