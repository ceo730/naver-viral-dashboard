from datetime import datetime
from pydantic import BaseModel


class CafeAccountCreate(BaseModel):
    cafe_id: str
    cafe_url: str
    is_active: bool = True


class CafeAccountUpdate(BaseModel):
    cafe_id: str | None = None
    cafe_url: str | None = None
    is_active: bool | None = None


class CafeAccountResponse(BaseModel):
    id: int
    cafe_id: str
    cafe_url: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
