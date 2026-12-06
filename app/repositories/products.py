from typing import List, Optional
import asyncpg
from app.schemas.products import ProductCreate

class ProductRepository:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn

    async def get_all(self, shop_id: Optional[int] = None, category_id: Optional[int] = None, limit: int = 50, offset: int = 0, sort: str = "id") -> List[dict]:
        query = "SELECT product_id, shop_id, category_id, name, price, is_active FROM products WHERE 1=1"
        params = []
        if shop_id is not None:
            params.append(shop_id)
            query += f" AND shop_id = ${len(params)}"
        if category_id is not None:
            params.append(category_id)
            query += f" AND category_id = ${len(params)}"
        params.extend([limit, offset])
        order_by = {"id": "product_id", "price": "price, product_id", "-price": "price DESC, product_id"}[sort]
        query += f" ORDER BY {order_by} LIMIT ${len(params)-1} OFFSET ${len(params)}"

        rows = await self.conn.fetch(query, *params)
        return [dict(r) for r in rows]

    async def get_by_id(self, product_id: int) -> Optional[dict]:
        row = await self.conn.fetchrow(
            "SELECT product_id, shop_id, category_id, name, price, is_active FROM products WHERE product_id = $1",
            product_id
        )
        return dict(row) if row else None

    async def get_availability(self, shop_id: Optional[int] = None) -> List[dict]:
        query = "SELECT product_id, shop_id, product_name, price, is_active, available_quantity, in_stock FROM v_product_availability"
        params = []
        if shop_id is not None:
            params.append(shop_id)
            query += " WHERE shop_id = $1"
        query += " ORDER BY in_stock DESC, product_name ASC"

        rows = await self.conn.fetch(query, *params)
        return [dict(r) for r in rows]

    async def create(self, product: ProductCreate) -> dict:
        async with self.conn.transaction():
            row = await self.conn.fetchrow(
                """
                INSERT INTO products (shop_id, category_id, name, price, is_active)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING product_id, shop_id, category_id, name, price, is_active
                """,
                product.shop_id, product.category_id, product.name, product.price, product.is_active
            )
            prod_dict = dict(row)
            for comp in product.components:
                await self.conn.execute(
                    """
                    INSERT INTO product_components (product_id, item_id, quantity)
                    VALUES ($1, $2, $3)
                    """,
                    prod_dict["product_id"], comp.item_id, comp.quantity
                )
            return prod_dict
