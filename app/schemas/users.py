from typing import Optional
from pydantic import ConfigDict, BaseModel, Field

class UserBase(BaseModel):
    name: str = Field(..., max_length=50)
    surname: str = Field(..., max_length=50)
    address: Optional[str] = Field(None, max_length=255)
    phone_number: str = Field(..., max_length=20)

class UserCreate(UserBase):
    pass

class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=50)
    surname: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=20)

class UserResponse(UserBase):
    user_id: int

    model_config = ConfigDict(from_attributes=True)
