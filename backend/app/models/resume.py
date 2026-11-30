import uuid
from enum import Enum
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from app.database.database import Base


class UploadStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PARSED = "parsed"
    VERIFIED = "verified"
    FAILED = "failed"


class Resume(Base):
    """
    Resumes Table:
    Stores metadata, storage pointers, extracted text, and AI-extracted entity data
    (skills, experience, education, projects, certifications, ATS score) for candidates.
    """
    __tablename__ = "resumes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)   # Original file name uploaded by candidate
    stored_filename = Column(String(255), nullable=False)     # Safe collision-free UUID filename on disk
    file_path = Column(String(500), nullable=False)           # Path on local disk
    file_type = Column(String(100), nullable=False)           # MIME type (e.g. application/pdf)
    file_size = Column(Integer, nullable=False)               # Size in bytes
    upload_status = Column(String(50), default=UploadStatus.UPLOADED.value, nullable=False, index=True)
    is_primary = Column(Boolean, default=True, nullable=False) # Whether this is the candidate's active primary resume

    # Extracted Text and AI Analysis Content
    parsed_text = Column(Text, nullable=True)                 # Full sanitized readable text
    extracted_skills = Column(Text, nullable=True)            # JSON string: {"technical_skills": [...], "programming_languages": [...], ...}
    experience_years = Column(Float, default=0.0, nullable=False)
    education = Column(Text, nullable=True)                   # JSON string of extracted degrees / institutions
    projects = Column(Text, nullable=True)                    # JSON string of extracted projects
    certifications = Column(Text, nullable=True)              # JSON string of certifications
    achievements = Column(Text, nullable=True)                # JSON string of quantifiable impact bullet points
    ats_score = Column(Float, default=0.0, nullable=False)    # ATS readability score (0 - 100)
    detected_role = Column(String(150), nullable=True)        # Recommended job title / specialization

    uploaded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    extracted_at = Column(DateTime(timezone=True), nullable=True)

    # Backward-compatible property alias for file_name
    @property
    def file_name(self) -> str:
        return self.original_filename

    @file_name.setter
    def file_name(self, val: str):
        self.original_filename = val

    user = relationship("User", back_populates="resumes")

    def __repr__(self):
        return f"<Resume id={self.id} file={self.original_filename} user_id={self.user_id} status={self.upload_status} ats={self.ats_score}>"
