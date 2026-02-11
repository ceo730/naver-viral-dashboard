from datetime import date, datetime
from pydantic import BaseModel


class MonitoringResultResponse(BaseModel):
    id: int
    exposure_mapping_id: int
    check_date: date
    api_found: bool
    api_rank: int | None
    browser_found: bool
    browser_rank: int | None
    status: str
    previous_status: str | None
    status_changed: bool
    rank_change: int | None
    created_at: datetime

    # joined fields
    product_name: str = ""
    keyword_text: str = ""
    account_type: str = ""
    account_identifier: str = ""

    model_config = {"from_attributes": True}
