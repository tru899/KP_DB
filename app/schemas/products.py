from typing import Optional, List
from decimal import Decimal
from pydantic import ConfigDict, BaseModel, Field

class ProductComponentSchema(BaseModel):
    item_id: int
    quantity: int = Field(..., gt=0, le=2_147_483_647)

class ProductBase(BaseModel):
    shop_id: int
    category_id: int
    name: str = Field(..., max_length=100)
    price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    is_active: bool = True

class ProductCreate(ProductBase):
    components: List[ProductComponentSchema] = Field(..., min_length=1)

class ProductResponse(ProductBase):
    product_id: int

    model_config = ConfigDict(from_attributes=True)

class ProductAvailabilityResponse(BaseModel):
    product_id: int
    shop_id: int
    product_name: str
    price: Decimal
    is_active: bool
    available_quantity: int
    in_stock: bool

    model_config = ConfigDict(from_attributes=True)

class ProductEdit(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    is_active: bool = True
