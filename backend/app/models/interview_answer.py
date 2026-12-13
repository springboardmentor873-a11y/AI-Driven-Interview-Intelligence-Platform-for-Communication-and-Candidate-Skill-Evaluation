from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class InterviewAnswer(Base):
    __tablename__ = "interview_answers"

    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            "question_index",
            name="uq_interview_attempt_question",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    attempt_id: Mapped[int | None] = mapped_column(
        ForeignKey("interview_attempts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Retained temporarily for legacy data migration.
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    question_index: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    question_text: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    answer_text: Mapped[str] = mapped_column(
        Text, default="", nullable=False
    )

    speech_metrics: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )