import uuid
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, ForeignKey, DateTime, UniqueConstraint, func
)
from app.database.database import Base


class JobPosting(Base):
    """
    Recruiter-managed job postings used by the AI Job Recommendation System.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "job_postings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    title = Column(String(160), nullable=False, index=True)
    company = Column(String(140), nullable=False)
    location = Column(String(120), nullable=False, index=True)
    job_type = Column(String(40), default="Full-Time", nullable=False, index=True)  # Full-Time, Part-Time, Internship, Contract, Remote
    domain = Column(String(100), default="Full Stack Engineer", nullable=False, index=True)
    description = Column(Text, default="", nullable=False)

    required_skills = Column(Text, default="[]", nullable=False)  # JSON list of skills
    education_required = Column(String(120), default="Bachelor's", nullable=False)
    experience_min_years = Column(Float, default=0.0, nullable=False)
    experience_max_years = Column(Float, default=5.0, nullable=False)
    salary_min = Column(Integer, default=0, nullable=False)
    salary_max = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return f"<JobPosting id={self.id} title={self.title} company={self.company}>"


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_saved_user_job"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class JobApplication(Base):
    __tablename__ = "job_applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_app_user_job"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = Column(String(36), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)

    compatibility_score = Column(Float, default=0.0, nullable=False)
    status = Column(String(40), default="Applied", nullable=False)  # 8-stage Kanban workflow
    cover_note = Column(Text, default="", nullable=True)
    internal_notes = Column(Text, default="", nullable=True)
    applied_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ApplicationStatusHistory(Base):
    """
    Immutable audit log of every hiring-stage transition and internal recruiter note
    for a JobApplication.
    """
    __tablename__ = "application_status_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    application_id = Column(String(36), ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False, index=True)
    recruiter_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    previous_stage = Column(String(40), nullable=True)
    new_stage = Column(String(40), nullable=False)
    note = Column(Text, default="", nullable=True)
    changed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
