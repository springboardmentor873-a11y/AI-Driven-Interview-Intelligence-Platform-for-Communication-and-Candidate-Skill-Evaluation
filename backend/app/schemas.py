from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["candidate", "recruiter"] = "candidate"  # admin can't self-register


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: EmailStr
    role: str
    auth_provider: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    filename: str
    size_bytes: int
    page_count: int
    is_active: bool
    uploaded_at: datetime
    parsed_data: dict | None = None


InterviewTypeStr = Literal["hr", "technical", "behavioral", "aptitude"]
DifficultyStr = Literal["easy", "medium", "hard"]


class TemplateIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    interview_type: InterviewTypeStr
    difficulty: DifficultyStr = "medium"
    domain: str = "general"
    num_questions: int = Field(default=5, ge=3, le=15)
    duration_minutes: int = Field(default=20, ge=5, le=120)


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    interview_type: str
    difficulty: str
    domain: str
    num_questions: int
    duration_minutes: int
    created_by: int
    creator_name: str = ""
    created_at: datetime


class SessionCreate(BaseModel):
    template_id: Optional[int] = None
    interview_type: Optional[InterviewTypeStr] = None
    difficulty: DifficultyStr = "medium"
    domain: str = "general"
    num_questions: int = Field(default=5, ge=3, le=15)
    resume_id: Optional[int] = None


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_index: int
    text: str
    category: str
    time_limit_seconds: int


class AnswerIn(BaseModel):
    duration_seconds: float = Field(ge=0, le=3600)
    transcript: str = Field(default="", max_length=20000)


class AnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    question_id: int
    transcript: str
    duration_seconds: float
    words_per_minute: float | None = None


class SessionSummary(BaseModel):
    id: int
    candidate_id: int
    candidate_name: str
    interview_type: str
    difficulty: str
    domain: str
    status: str
    num_questions: int
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None
    has_video: bool = False
    has_audio: bool = False


class SessionDetail(SessionSummary):
    resume_id: int | None = None
    template_id: int | None = None
    questions: list[QuestionOut] = []
    answers: list[AnswerOut] = []
