
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class InterviewPostingCreate(BaseModel):
    template_id: int = Field(gt=0)
    title: str = Field(min_length=3, max_length=200)
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=5, le=180)
    notes: str | None = Field(default=None, max_length=2000)
    is_published: bool = True

    @field_validator("scheduled_at")
    @classmethod
    def validate_scheduled_at(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "scheduled_at must include a timezone"
            )
        return value


class InterviewPostingUpdate(BaseModel):
    title: str | None = Field(
        default=None, min_length=3, max_length=200
    )
    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(
        default=None, ge=5, le=180
    )
    notes: str | None = Field(default=None, max_length=2000)
    is_published: bool | None = None

    @field_validator("scheduled_at")
    @classmethod
    def validate_scheduled_at(cls, value):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError(
                "scheduled_at must include a timezone"
            )
        return value


class InterviewPostingResponse(BaseModel):
    id: int
    recruiter_id: int
    template_id: int | None
    title: str
    scheduled_at: datetime
    duration_minutes: int
    notes: str | None
    is_published: bool
    status: str

    model_config = ConfigDict(from_attributes=True)
