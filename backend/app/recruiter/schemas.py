import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.candidate.schemas import InterviewRead, ResumeRead


class CandidateSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    status: str
    created_at: datetime
    resume_count: int = 0
    interview_count: int = 0
    completed_interview_count: int = 0
    evaluated_interview_count: int = 0
    average_score: float | None = None
    best_score: int | None = None


class CandidatePage(BaseModel):
    items: list[CandidateSummary]
    total: int
    limit: int
    offset: int


class CandidateDetail(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    status: str
    created_at: datetime
    roles: list[str]
    resumes: list[ResumeRead]
    interviews: list[InterviewRead]


class RecruiterStats(BaseModel):
    total_candidates: int
    active_candidates: int
    total_interviews: int
    completed_interviews: int = 0
    evaluated_interviews: int = 0
    average_candidate_score: float | None


class RecruiterAnalyticsResponse(BaseModel):
    summary: dict[str, Any]
    pillar_weights: dict[str, float]
    competency_benchmarks: list[dict[str, Any]]
    category_breakdown: list[dict[str, Any]]
    difficulty_breakdown: list[dict[str, Any]]
    candidate_comparisons: list[dict[str, Any]]
    privacy_notice: str
