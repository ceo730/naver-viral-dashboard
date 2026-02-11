from datetime import datetime
from pydantic import BaseModel


class ProductCreate(BaseModel):
    name: str
    is_active: bool = True


class ProductUpdate(BaseModel):
    name: str | None = None
    is_active: bool | None = None


class ProductResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    keyword_count: int = 0

    model_config = {"from_attributes": True}
