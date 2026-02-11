from datetime import datetime
from pydantic import BaseModel


class BlogAccountCreate(BaseModel):
    blog_id: str
    blog_url: str
    is_active: bool = True


class BlogAccountUpdate(BaseModel):
    blog_id: str | None = None
    blog_url: str | None = None
    is_active: bool | None = None


class BlogAccountResponse(BaseModel):
    id: int
    blog_id: str
    blog_url: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
