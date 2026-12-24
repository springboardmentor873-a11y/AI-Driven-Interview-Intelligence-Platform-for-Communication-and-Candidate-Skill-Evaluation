from typing import Any

from pydantic import BaseModel, ConfigDict

from app.users.models import RoleName, UserStatus
from app.users.schemas import UserRead


class RoleAssignment(BaseModel):
    """Body of POST /admin/users/{id}/roles. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")
    role: RoleName


class StatusUpdate(BaseModel):
    """Body of PATCH /admin/users/{id}/status. Only the two defined statuses are accepted."""

    model_config = ConfigDict(extra="forbid")
    status: UserStatus


class UserPage(BaseModel):
    items: list[UserRead]
    total: int
    limit: int
    offset: int


class AdminStats(BaseModel):
    total_users: int
    candidates_count: int
    recruiters_count: int
    admins_count: int
    active_users: int
    suspended_users: int
    recent_signups_count: int
    total_interviews: int = 0
    completed_interviews: int = 0
    evaluated_interviews: int = 0
    average_platform_score: float | None = None
    total_resumes: int = 0
    pending_recruiter_requests: int = 0


class AdminAnalyticsResponse(BaseModel):
    window_days: int
    user_metrics: dict[str, Any]
    interview_metrics: dict[str, Any]
    resume_metrics: dict[str, Any]
    category_distribution: list[dict[str, Any]]
    difficulty_distribution: list[dict[str, Any]]
    activity_trends: list[dict[str, Any]]
    pending_recruiters: list[dict[str, Any]]
