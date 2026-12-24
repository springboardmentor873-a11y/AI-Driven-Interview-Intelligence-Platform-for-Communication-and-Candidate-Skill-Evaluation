"""Pydantic schemas for notifications and interview reminders."""

import uuid
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    message: str
    link_url: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
    metadata_json: dict[str, Any] | None = None


class NotificationListResponse(BaseModel):
    items: list[NotificationRead]
    total: int
    unread_count: int
    email_delivery_configured: bool


class MarkAllReadResponse(BaseModel):
    marked_count: int


class ReminderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_role: str = Field(default="Software Engineer", min_length=2, max_length=100)
    category: Literal["Technical", "Behavioral", "HR", "Mixed"] = "Technical"
    difficulty: Literal["Beginner", "Intermediate", "Advanced"] = "Intermediate"
    scheduled_for: datetime
    timezone_name: str = Field(default="UTC", min_length=1, max_length=64)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("timezone_name")
    @classmethod
    def _validate_tz(cls, v: str) -> str:
        clean = v.strip()
        try:
            ZoneInfo(clean)
        except (ZoneInfoNotFoundError, Exception) as exc:
            raise ValueError(f"Unsupported timezone: {clean}") from exc
        return clean

    @field_validator("scheduled_for")
    @classmethod
    def _require_tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("scheduled_for must include a timezone offset or UTC suffix.")
        return v


class ReminderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_role: str | None = Field(default=None, min_length=2, max_length=100)
    category: Literal["Technical", "Behavioral", "HR", "Mixed"] | None = None
    difficulty: Literal["Beginner", "Intermediate", "Advanced"] | None = None
    scheduled_for: datetime | None = None
    timezone_name: str | None = Field(default=None, min_length=1, max_length=64)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("timezone_name")
    @classmethod
    def _validate_tz(cls, v: str | None) -> str | None:
        if v is None:
            return None
        clean = v.strip()
        try:
            ZoneInfo(clean)
        except (ZoneInfoNotFoundError, Exception) as exc:
            raise ValueError(f"Unsupported timezone: {clean}") from exc
        return clean

    @field_validator("scheduled_for")
    @classmethod
    def _require_tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("scheduled_for must include a timezone offset or UTC suffix.")
        return v


class ReminderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_role: str
    category: str
    difficulty: str
    scheduled_for: datetime
    timezone_name: str
    notes: str | None = None
    status: str
    notified_at: datetime | None = None
    email_sent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
