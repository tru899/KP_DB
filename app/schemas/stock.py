from decimal import Decimal
from typing import Optional
from datetime import datetime
from pydantic import ConfigDict, BaseModel, Field

class SupplyReceiptCreate(BaseModel):
    shop_id: int
    item_id: int
    quantity: int = Field(..., gt=0, le=2_147_483_647)
    comment: Optional[str] = None

class StockBatchResponse(BaseModel):
    batch_id: int
    shop_id: int
    item_id: int
    qty_initial: int
    qty_on_hand: int
    received_at: datetime
    expires_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)

class StockOperationResponse(BaseModel):
    operation_id: int
    shop_id: int
    order_id: Optional[int]
    operation_type: str
    created_at: datetime
    comment: Optional[str]

    model_config = ConfigDict(from_attributes=True)

class StockWriteOff(BaseModel):
    shop_id: int
    batch_id: int
    quantity: int = Field(..., gt=0, le=2_147_483_647)
    reason: str = Field(..., min_length=1)

class StockBalance(BaseModel):
    shop_id: int
    item_id: int
    item_name: str
    physical_quantity: int
    available_quantity: int
    expired_quantity: int

class ItemPrice(BaseModel):
    shop_id: int
    item_id: int
    price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
