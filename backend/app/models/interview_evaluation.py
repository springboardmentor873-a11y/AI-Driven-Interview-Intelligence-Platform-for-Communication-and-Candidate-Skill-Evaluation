
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    JSON,
)
from sqlalchemy.sql import func

from app.db.database import Base


class InterviewEvaluation(Base):
    __tablename__ = "interview_evaluations"

    id = Column(Integer, primary_key=True, index=True)

    session_id = Column(
        Integer,
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    communication_score = Column(Integer, nullable=False)
    confidence_score = Column(Integer, nullable=True)
    technical_relevance_score = Column(Integer, nullable=False)
    professionalism_score = Column(Integer, nullable=False)

    overall_score = Column(Integer, nullable=True)

    evaluation_status = Column(
        String(20),
        nullable=False,
        default="pending",
    )

    strengths = Column(JSON, nullable=False, default=list)
    weaknesses = Column(JSON, nullable=False, default=list)
    improvement_suggestions = Column(JSON, nullable=False, default=list)
    practice_recommendations = Column(JSON, nullable=False, default=list)
    
    question_feedback = Column(JSON, nullable=True)
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
