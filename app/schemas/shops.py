from typing import Optional
from pydantic import ConfigDict, BaseModel, Field

class ShopBase(BaseModel):
    name: str = Field(..., max_length=100)
    address: str = Field(..., max_length=255)
    phone_number: str = Field(..., max_length=20)
    accepting_orders: bool = True

class ShopCreate(ShopBase):
    owner_id: int

class ShopResponse(ShopBase):
    shop_id: int
    owner_id: int

    model_config = ConfigDict(from_attributes=True)

class ShopRatingResponse(BaseModel):
    shop_id: int
    shop_name: str
    total_reviews: int
    avg_rating: Optional[float]
    count_5_stars: int
    count_1_stars: int

    model_config = ConfigDict(from_attributes=True)
