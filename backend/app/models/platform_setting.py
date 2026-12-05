
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Boolean,
)
from sqlalchemy.sql import func

from app.db.database import Base


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    id = Column(Integer, primary_key=True, index=True)

    max_resume_size_mb = Column(
        Integer,
        nullable=False,
        default=5,
    )

    allowed_resume_extensions = Column(
        String(100),
        nullable=False,
        default="pdf,docx",
    )

    ai_resume_extraction_enabled = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    updated_by = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

