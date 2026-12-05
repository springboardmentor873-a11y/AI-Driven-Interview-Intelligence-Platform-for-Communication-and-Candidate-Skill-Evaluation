from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlatformSettingUpdate(BaseModel):
    max_resume_size_mb: int = Field(gt=0, le=20)
    allowed_resume_extensions: list[str] = Field(min_length=1)


class PlatformSettingResponse(BaseModel):
    id: int
    max_resume_size_mb: int
    allowed_resume_extensions: list[str]
    updated_by: int | None
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("allowed_resume_extensions", mode="before")
    @classmethod
    def parse_extensions(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value