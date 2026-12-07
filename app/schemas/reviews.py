from typing import Optional
from datetime import datetime
from pydantic import ConfigDict, BaseModel, Field

class ReviewCreate(BaseModel):
    order_id: int
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None

class ReviewResponse(ReviewCreate):
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
