
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AdminUserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_verified: bool
    is_active: bool
    created_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


class AdminPlatformAnalytics(BaseModel):
    total_users: int
    total_candidates: int
    total_recruiters: int
    total_admins: int

    total_resumes: int

    total_interviews: int
    completed_interviews: int
    active_interviews: int

    total_evaluations: int

    average_overall_score: float | None
    average_communication_score: float | None
    average_technical_score: float | None
    average_professionalism_score: float | None
