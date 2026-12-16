from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from pydantic import ConfigDict, BaseModel, Field, model_validator

class OrderItemComponentCreate(BaseModel):
    item_id: int
    quantity: int = Field(..., gt=0, le=2_147_483_647)

class OrderItemCreate(BaseModel):
    product_id: Optional[int] = None
    quantity: int = Field(..., gt=0, le=2_147_483_647)

    custom_components: Optional[List[OrderItemComponentCreate]] = None

    @model_validator(mode="after")
    def validate_composition(self):
        if (self.product_id is None) == (not self.custom_components):
            raise ValueError("Укажите готовый товар или состав своего букета")
        if self.custom_components and len({c.item_id for c in self.custom_components}) != len(self.custom_components):
            raise ValueError("Компоненты в составе должны быть уникальными")
        return self

class OrderCreate(BaseModel):
    user_id: int
    shop_id: int
    is_delivery: bool = True
    recipient_name: str = Field(..., max_length=100)
    recipient_phone: str = Field(..., max_length=20)
    delivery_address: Optional[str] = Field(None, max_length=255)
    delivery_at: datetime
    items: List[OrderItemCreate] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_delivery_address(self):
        if self.is_delivery and not (self.delivery_address and self.delivery_address.strip()):
            raise ValueError("Для доставки укажите адрес")
        return self

class OrderResponse(BaseModel):
    order_id: int
    user_id: int
    shop_id: int
    courier_id: Optional[int]
    status: str
    is_delivery: bool
    recipient_name: str
    recipient_phone: str
    delivery_address: Optional[str]
    delivery_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class OrderDetailResponse(BaseModel):
    order_id: int
    created_at: datetime
    status: str
    is_delivery: bool
    delivery_at: datetime
    delivery_address: Optional[str]
    customer_id: int
    customer_name: str
    customer_phone: str
    shop_id: int
    shop_name: str
    shop_address: str
    courier_id: Optional[int]
    courier_name: Optional[str]
    courier_phone: Optional[str]
    total_positions: int
    total_items_quantity: int
    total_order_amount: Decimal
    rating: Optional[int]
    review_comment: Optional[str]

    model_config = ConfigDict(from_attributes=True)
