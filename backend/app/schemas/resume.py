import json
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, ConfigDict, Field, computed_field


class ExtractedSkillsCategory(BaseModel):
    programming_languages: List[str] = Field(default_factory=list)
    frontend_technologies: List[str] = Field(default_factory=list)
    backend_technologies: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    ai_ml: List[str] = Field(default_factory=list)
    tools_and_platforms: List[str] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    frameworks_and_tools: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    all_skills: List[str] = Field(default_factory=list)
    # Skill intelligence insights
    primary_domain: Optional[str] = None
    strongest_skills: List[str] = Field(default_factory=list)
    experience_level: Optional[str] = None
    project_skills: List[str] = Field(default_factory=list)
    skills_to_improve: List[str] = Field(default_factory=list)


class ResumeSkillsUpdateRequest(BaseModel):
    programming_languages: Optional[List[str]] = None
    frontend_technologies: Optional[List[str]] = None
    backend_technologies: Optional[List[str]] = None
    databases: Optional[List[str]] = None
    ai_ml: Optional[List[str]] = None
    tools_and_platforms: Optional[List[str]] = None
    soft_skills: Optional[List[str]] = None


class ExtractedEducationItem(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    field_of_study: Optional[str] = None
    year: Optional[str] = None


class ExtractedProjectItem(BaseModel):
    title: str
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)


class ResumeExtractedData(BaseModel):
    skills: ExtractedSkillsCategory
    experience_years: float = 0.0
    education: List[ExtractedEducationItem] = Field(default_factory=list)
    projects: List[ExtractedProjectItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    ats_score: float = 0.0
    detected_role: Optional[str] = None
    word_count: int = 0
    page_count: int = 0
    raw_text_preview: Optional[str] = None


class ResumeResponse(BaseModel):
    id: str
    user_id: str
    original_filename: str
    file_type: str
    file_size: int
    upload_status: str
    is_primary: bool = True
    experience_years: float = 0.0
    ats_score: float = 0.0
    detected_role: Optional[str] = None
    uploaded_at: datetime
    extracted_at: Optional[datetime] = None

    # Structured fields parsed from JSON strings
    skills: Optional[ExtractedSkillsCategory] = None
    education_items: List[Dict[str, Any]] = Field(default_factory=list)
    project_items: List[Dict[str, Any]] = Field(default_factory=list)
    certification_items: List[str] = Field(default_factory=list)
    achievement_items: List[str] = Field(default_factory=list)

    # Extended AI analysis fields
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    summary: Optional[str] = None
    work_experience: List[Dict[str, Any]] = Field(default_factory=list)
    internships: List[Dict[str, Any]] = Field(default_factory=list)
    word_count: int = 0
    page_count: int = 0
    ats_breakdown: Dict[str, Any] = Field(default_factory=dict)

    @computed_field
    @property
    def file_name(self) -> str:
        """Alias for backward compatibility."""
        return self.original_filename

    model_config = ConfigDict(from_attributes=True)


class ResumeUpdate(BaseModel):
    is_primary: Optional[bool] = None
    detected_role: Optional[str] = None


class ResumeTextExtractResponse(BaseModel):
    resume_id: str
    filename: str
    page_count: int
    word_count: int
    extracted_text_preview: str
    raw_text: str


class ResumeSkillExtractResponse(BaseModel):
    resume_id: str
    filename: str
    skills: ExtractedSkillsCategory
    experience_years: float
    education: List[Dict[str, Any]]
    projects: List[Dict[str, Any]]
    certifications: List[str]
    achievements: List[str]
    ats_score: float
    detected_role: str
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    summary: Optional[str] = None
    work_experience: List[Dict[str, Any]] = Field(default_factory=list)
    internships: List[Dict[str, Any]] = Field(default_factory=list)
    word_count: int = 0
    page_count: int = 0
    ats_breakdown: Dict[str, Any] = Field(default_factory=dict)
