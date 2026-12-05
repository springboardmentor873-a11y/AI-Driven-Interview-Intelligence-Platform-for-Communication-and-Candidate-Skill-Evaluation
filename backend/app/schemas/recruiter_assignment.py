from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RecruiterAssignmentCreate(BaseModel):
    recruiter_id: int = Field(gt=0)
    candidate_id: int = Field(gt=0)


class RecruiterAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recruiter_id: int
    candidate_id: int
    assigned_by: int | None
    created_at: datetime
