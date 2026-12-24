"""Pydantic schemas for candidate resume and interview API endpoints."""

import uuid
from datetime import datetime
from typing import Any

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
    monitoring_consent: bool = False
    consent_granted_at: datetime | None = None
    consent_revoked_at: datetime | None = None
    monitoring_status: str = "not_started"
    speech_metrics: dict[str, Any] | None = None
    vision_metrics: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None = None


class MonitoringConsentRequest(BaseModel):
    consented: bool


class MonitoringConsentResponse(BaseModel):
    interview_id: uuid.UUID
    monitoring_consent: bool
    consent_granted_at: datetime | None = None
    consent_revoked_at: datetime | None = None
    monitoring_status: str


class AudioTranscriptionResponse(BaseModel):
    interview_id: uuid.UUID
    question_index: int
    transcription_status: str
    audio_transcript: str | None = None
    audio_duration_seconds: int = 0
    filler_analysis: dict[str, Any] | None = None
    communication_metrics: dict[str, Any] | None = None
    pronunciation_status: str = "unavailable"
    message: str | None = None
    speech_metrics: dict[str, Any] | None = None


class VideoFrameAnalyzeResponse(BaseModel):
    interview_id: uuid.UUID
    monitoring_status: str
    frame_status: str
    face_detected: bool
    face_count: int
    lighting_status: str
    eye_contact_in_frame: bool | None = None
    observable_expression: str | None = None
    vision_metrics: dict[str, Any] | None = None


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


class CandidateAnalyticsSummary(BaseModel):
    total_interviews: int
    completed_interviews: int
    in_progress_interviews: int
    evaluated_interviews: int
    unevaluated_completed_interviews: int
    resumes_uploaded: int
    parsed_resumes: int
    total_practice_time_seconds: int
    average_session_duration_seconds: int
    total_questions_answered: int
    total_questions_presented: int
    average_score: float | None = None
    best_score: int | None = None
    latest_score: int | None = None
    score_delta_from_previous: int | None = None
    complete_assessments_count: int
    partial_assessments_count: int
    average_weight_coverage: float | None = None


class CandidateAnalyticsResponse(BaseModel):
    summary: CandidateAnalyticsSummary
    pillar_weights: dict[str, float]
    performance_trends: list[dict[str, Any]]
    competency_breakdown: list[dict[str, Any]]
    skill_performance: list[dict[str, Any]]
    category_breakdown: list[dict[str, Any]]
    difficulty_breakdown: list[dict[str, Any]]
    speech_trends: dict[str, Any]
    recommendations: list[dict[str, str]]


class RecruiterAccessRequestResponse(BaseModel):
    recruiter_approval_requested: bool
    already_approved: bool = False
    message: str
