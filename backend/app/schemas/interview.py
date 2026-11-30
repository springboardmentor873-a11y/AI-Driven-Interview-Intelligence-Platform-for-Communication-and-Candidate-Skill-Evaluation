import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PracticeQuestionBase(BaseModel):
    category: str = Field(..., example="Behavioral")
    role_target: str = Field(default="All", example="Full Stack Engineer")
    difficulty: str = Field(default="Medium", example="Medium")
    question_text: str = Field(..., example="Tell me about a time you resolved a critical production outage.")
    rubric_guide: Optional[str] = Field(None, example="Evaluate Situation, Task, Action, and quantifiable Result (STAR).")
    sample_answer: Optional[str] = None


class PracticeQuestionCreate(PracticeQuestionBase):
    pass


class PracticeQuestionResponse(PracticeQuestionBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True


class InterviewSessionStartRequest(BaseModel):
    role_title: str = Field(default="Full Stack Engineer", example="Frontend Engineer")
    difficulty: str = Field(default="Medium", example="Medium")
    questions_count: int = Field(default=3, ge=1, le=10)


class InterviewAnswerSubmitRequest(BaseModel):
    question_id: Optional[str] = None
    question_text: str
    category: str = "Behavioral"
    transcript: str = Field(..., min_length=1, example="In my previous role, our primary payment gateway crashed...")
    duration_seconds: int = Field(default=60, ge=5, le=600)


class InterviewAnswerResponse(BaseModel):
    id: str
    session_id: str
    question_id: Optional[str] = None
    question_text: str
    category: str
    transcript: str
    duration_seconds: int
    wpm: float
    filler_count: int
    filler_words: List[str] = []
    score: float
    ai_feedback: str
    star_breakdown: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class InterviewSessionResponse(BaseModel):
    id: str
    user_id: str
    role_title: str
    difficulty: str
    status: str
    overall_score: float
    cadence_wpm: float
    clarity_score: float
    star_score: float
    behavioral_score: float
    technical_score: float
    filler_words_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    answers: List[InterviewAnswerResponse] = []

    class Config:
        from_attributes = True


class AssessmentReportResponse(BaseModel):
    session_id: str
    candidate_name: str
    role_title: str
    difficulty: str
    completed_at: Optional[datetime] = None
    overall_score: float
    status: str
    metrics: Dict[str, Any]
    strengths: List[str]
    improvements: List[str]
    recommendations: List[str]
    questions_evaluated: List[Dict[str, Any]]


# =====================================================================
# Milestone 2: AI Interview Generation Engine Schemas
# =====================================================================

class GeneratedQuestionItem(BaseModel):
    id: str = Field(..., example="q-8b29f-01")
    question_text: str = Field(..., example="Given your experience with FastAPI and PostgreSQL, how would you design an async connection pool to handle 10,000 req/sec?")
    category: str = Field(..., example="Technical")
    difficulty: str = Field(..., example="Senior")
    related_skill: str = Field(..., example="FastAPI")
    expected_answer_points: Optional[List[str]] = Field(
        default=[],
        example=[
            "Explains asynchronous event loops and connection pooling.",
            "Discusses asyncpg or SQLAlchemy async engine configurations.",
            "Addresses backpressure, connection starvation, and read-replica strategies."
        ]
    )
    candidate_context_used: Optional[str] = Field(None, example="Derived from candidate's FastAPI and PostgreSQL resume experience")


class InterviewGenerationRequest(BaseModel):
    job_role: str = Field(..., min_length=2, example="Full Stack Engineer")
    required_skills: List[str] = Field(default=[], example=["Python", "FastAPI", "React", "PostgreSQL", "Docker"])
    difficulty: str = Field(default="Medium", example="Medium")  # Easy/Entry, Medium/Mid, Hard/Senior, Lead
    interview_type: str = Field(default="mixed", example="mixed")  # technical, hr, behavioral, skill_based, mixed
    number_of_questions: int = Field(default=5, ge=1, le=15, example=5)
    duration_minutes: int = Field(default=30, ge=10, le=120, example=30)
    resume_id: Optional[str] = None
    candidate_id: Optional[str] = None  # Recruiter generating for candidate


class InterviewPreviewQuestion(BaseModel):
    id: str
    question_text: str
    category: str
    difficulty: str
    related_skill: str


class InterviewPreviewResponse(BaseModel):
    session_id: str
    title: str
    job_role: str
    interview_type: str
    difficulty: str
    duration_minutes: int
    number_of_questions: int
    ai_provider: str
    resume_name: Optional[str] = None
    questions: List[InterviewPreviewQuestion]


class InterviewGenerationResponse(BaseModel):
    session_id: str
    title: str
    job_role: str
    interview_type: str
    difficulty: str
    duration_minutes: int
    number_of_questions: int
    ai_provider: str
    questions: List[GeneratedQuestionItem]


class ActiveInterviewSessionState(BaseModel):
    session_id: str
    title: str
    role_title: str
    difficulty: str
    interview_type: str
    duration_minutes: int
    status: str
    created_at: datetime
    started_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    questions: List[Dict[str, Any]]
    submitted_answers: List[Dict[str, Any]]
    current_question_index: int


class InterviewSessionScheduleRequest(BaseModel):
    job_role: str = Field(..., min_length=2, example="Full Stack Engineer")
    scheduled_at: datetime = Field(..., example="2026-11-26T10:00:00Z")
    required_skills: List[str] = Field(default=[], example=["Python", "FastAPI", "React"])
    difficulty: str = Field(default="Medium", example="Medium")
    interview_type: str = Field(default="mixed", example="mixed")
    number_of_questions: int = Field(default=5, ge=1, le=15)
    duration_minutes: int = Field(default=30, ge=10, le=120)
    resume_id: Optional[str] = None
    candidate_id: Optional[str] = None


class InterviewSessionStatusResponse(BaseModel):
    session_id: str
    status: str
    started_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    message: str


class InterviewSessionSummary(BaseModel):
    session_id: str
    title: str
    role_title: str
    interview_type: str
    difficulty: str
    status: str
    duration_minutes: int
    overall_score: float
    total_questions: int
    total_answers: int
    created_at: Optional[str] = None
    scheduled_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None



