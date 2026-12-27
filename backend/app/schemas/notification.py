from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    session_id: Optional[str] = None
    notification_type: str
    title: str
    message: str
    action_url: Optional[str] = None
    is_read: bool = False
    created_at: datetime
    read_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    unread_count: int
    total: int
    items: List[NotificationResponse]


class NotificationMarkReadResponse(BaseModel):
    updated: bool
    notification_id: Optional[str] = None
    unread_count: int
