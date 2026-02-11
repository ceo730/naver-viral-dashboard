from datetime import datetime
from pydantic import BaseModel


class ExposureMappingCreate(BaseModel):
    product_id: int
    keyword_id: int
    account_type: str  # "blog" or "cafe"
    account_id: int


class ExposureMappingResponse(BaseModel):
    id: int
    product_id: int
    keyword_id: int
    account_type: str
    account_id: int
    created_at: datetime
    product_name: str = ""
    keyword_text: str = ""
    account_identifier: str = ""

    model_config = {"from_attributes": True}
