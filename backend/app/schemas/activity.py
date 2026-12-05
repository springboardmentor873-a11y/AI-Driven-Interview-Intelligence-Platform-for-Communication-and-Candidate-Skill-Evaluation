
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AdminActivityResponse(BaseModel):
    id: int
    user_id: int | None
    user_name: str | None
    user_email: str | None
    action: str
    details: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
