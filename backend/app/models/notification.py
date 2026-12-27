import uuid
from sqlalchemy import Column, String, Boolean, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from app.database.database import Base


class Notification(Base):
    """
    In-App User Notification:
    Stores candidate/user notifications for interview completions, assessment
    availability, new AI feedback, and upcoming interview reminders.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="SET NULL"), nullable=True, index=True)

    notification_type = Column(String(50), default="system", nullable=False, index=True)
    # Types: interview_completed, assessment_available, new_feedback, interview_reminder, system
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    action_url = Column(String(300), nullable=True)

    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f"<Notification id={self.id} user_id={self.user_id} type={self.notification_type} read={self.is_read}>"
