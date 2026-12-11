from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class InterviewReport(Base):
    __tablename__ = "interview_reports"

    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            name="uq_interview_report_attempt",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("interview_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    score: Mapped[float] = mapped_column(
        Float, default=0.0, nullable=False
    )

    max_score: Mapped[float] = mapped_column(
        Float, default=0.0, nullable=False
    )

    percentage: Mapped[float] = mapped_column(
        Float, default=0.0, nullable=False
    )

    question_results: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    strengths: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    improvement_areas: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )

    summary: Mapped[str] = mapped_column(
        Text, default="", nullable=False
    )

    generated_by: Mapped[str] = mapped_column(
        String(50), default="gemini", nullable=False
    )

    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
