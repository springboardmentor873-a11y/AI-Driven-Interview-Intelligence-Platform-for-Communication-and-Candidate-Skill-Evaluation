
from pydantic import BaseModel, EmailStr, Field, ConfigDict, model_validator
from typing import Any, Literal
from datetime import datetime


# User Registration Schema
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8)
    role: Literal["candidate", "recruiter"]


# User Login Schema
class UserLogin(BaseModel):
    email: EmailStr
    password: str


# User Response Schema
class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# JWT Token Response Schema
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Update User Profile Schema
class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )
    email: EmailStr | None = None


# Change Password Schema
class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)

    @model_validator(mode="after")
    def validate_passwords(self):
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match")

        if self.current_password == self.new_password:
            raise ValueError("New password must be different from current password")

        return self


# Forgot Password Schema
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


# Reset Password Schema
class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)

    @model_validator(mode="after")
    def validate_passwords(self):
        if self.new_password != self.confirm_password:
            raise ValueError(
                "New password and confirm password do not match"
            )

        return self


# Interview Session Create Schema
class InterviewSessionCreate(BaseModel):
    interview_type: str
    difficulty: str
    questions: list[dict[str, Any]] = Field(default_factory=list)


# Interview Session Update Schema
class InterviewSessionUpdate(BaseModel):
    answers: list[dict[str, Any]] | None = None
    evaluation: dict[str, Any] | None = None
    status: Literal["in_progress", "completed"] | None = None


# Interview Session Response Schema
class InterviewSessionResponse(BaseModel):
    id: int
    candidate_id: int
    interview_type: str
    difficulty: str
    status: str
    questions: list[dict[str, Any]] | None
    answers: list[dict[str, Any]] | None
    evaluation: dict[str, Any] | None = None
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


# Recruiter Interview Session Response Schema
class RecruiterInterviewSessionResponse(InterviewSessionResponse):
    candidate_name: str
    candidate_email: EmailStr


# Admin User Management Schema
class AdminUserStatusUpdate(BaseModel):
    is_active: bool
