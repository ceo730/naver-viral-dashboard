from datetime import datetime
from pydantic import BaseModel


class KeywordCreate(BaseModel):
    product_id: int
    keyword: str
    is_active: bool = True


class KeywordUpdate(BaseModel):
    keyword: str | None = None
    is_active: bool | None = None


class KeywordResponse(BaseModel):
    id: int
    product_id: int
    keyword: str
    is_active: bool
    created_at: datetime
    product_name: str = ""

    model_config = {"from_attributes": True}
