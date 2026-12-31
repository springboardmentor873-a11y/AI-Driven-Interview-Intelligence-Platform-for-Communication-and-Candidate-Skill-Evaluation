import uuid
from sqlalchemy import Column, String, Integer, Float, Text, ForeignKey, DateTime, func
from app.database.database import Base


class InterviewFeedback(Base):
    """
    Independent interviewer feedback record for a candidate.
    Multiple interviewers can submit separate feedback entries for the same
    candidate and job posting. Scores are on a 1–10 scale.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "interview_feedbacks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    interviewer_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="SET NULL"), nullable=True, index=True)
    application_id = Column(String(36), ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True, index=True)

    interview_round = Column(String(80), default="Technical Round", nullable=False)
    recommendation = Column(String(40), default="Neutral", nullable=False)

    # 5 evaluation categories (scores 1 to 10)
    technical_knowledge = Column(Integer, nullable=False)
    communication = Column(Integer, nullable=False)
    problem_solving = Column(Integer, nullable=False)
    domain_knowledge = Column(Integer, nullable=False)
    project_understanding = Column(Integer, nullable=False)
    overall_score = Column(Float, nullable=False)  # Mean of the 5 category scores (1.0 - 10.0)

    observations = Column(Text, default="", nullable=False)
    strengths = Column(Text, default="[]", nullable=False)          # JSON array of strings
    improvement_areas = Column(Text, default="[]", nullable=False)  # JSON array of strings

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return (
            f"<InterviewFeedback id={self.id} candidate_id={self.candidate_id} "
            f"interviewer_id={self.interviewer_id} overall={self.overall_score}>"
        )
