"""Pydantic schemas for candidate resume and interview API endpoints."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field


class QuestionResponse(BaseModel):
    question: str
    answer: str = ""
    duration_seconds: int = 0
    question_order: int = 1
    related_skill_or_topic: str | None = None


class InterviewCreateRequest(BaseModel):
    job_role: str = Field(default="Software Engineer", max_length=100)
    category: str = Field(default="Technical", min_length=2, max_length=50)
    difficulty: str = Field(default="Intermediate", max_length=30)
    question_count: int = Field(default=5, ge=1, le=20)
    duration_seconds: int = Field(default=0, ge=0)
    responses: list[QuestionResponse] = Field(default_factory=list)
    score: int | None = Field(default=None, ge=0, le=100)
    notes: str | None = None


class InterviewGenerateRequest(BaseModel):
    job_role: str = Field(default="Software Engineer", min_length=2, max_length=100)
    category: str = Field(default="Technical", min_length=2, max_length=50)
    difficulty: str = Field(default="Intermediate", max_length=30)
    question_count: int = Field(default=5, ge=1, le=20)
    resume_id: uuid.UUID | None = None


class InterviewAnswerRequest(BaseModel):
    question_index: int = Field(ge=0, le=50)
    answer: str = Field(default="", max_length=10000)
    duration_seconds: int = Field(default=0, ge=0)


class InterviewSubmitRequest(BaseModel):
    duration_seconds: int = Field(default=0, ge=0)
    notes: str | None = None


class InterviewRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    job_role: str = "Software Engineer"
    category: str
    difficulty: str
    question_count: int
    duration_seconds: int
    current_question_index: int = 0
    status: str
    score: int | None = None
    questions: list[dict[str, Any]] | None = None
    responses: list[dict[str, Any]] | None = None
    notes: str | None = None
    submitted_at: datetime | None = None
    evaluation: dict[str, Any] | None = None
    evaluation_status: str = "pending"
    evaluated_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


class InterviewEvaluateResponse(BaseModel):
    id: uuid.UUID
    status: str
    score: int | None
    evaluation: dict[str, Any] | None
    evaluation_status: str
    evaluated_at: datetime | None


class ResumeUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    file_size: int = Field(default=0, ge=0)
    content_type: str = Field(default="application/pdf", max_length=100)


class ResumeRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    filename: str
    file_size: int
    content_type: str
    status: str
    storage_path: str | None = None
    extracted_skills: list[str] | None = None
    parsed_data: dict[str, Any] | None = None
    analysis: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class CandidateStats(BaseModel):
    interviews_completed: int
    interviews_in_progress: int = 0
    resumes_uploaded: int
    total_practice_time_seconds: int
    average_score: float | None
    latest_interview: InterviewRead | None
    latest_resume: ResumeRead | None = None
