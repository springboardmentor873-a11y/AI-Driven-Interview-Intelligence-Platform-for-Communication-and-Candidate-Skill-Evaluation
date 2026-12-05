from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.models.interview_template import InterviewTemplate


router = APIRouter(
    prefix="/api/interview-templates",
    tags=["Interview Templates"],
)


class InterviewTemplateCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)

    interview_type: Literal[
        "Technical", "HR", "Behavioral", "Aptitude"
    ]

    difficulty: Literal[
        "Beginner", "Intermediate", "Advanced"
    ]

    domain: Literal[
        "Java",
        "Python",
        "C++",
        "Web Development",
        "Database",
        "Data Structures and Algorithms",
        "AI/ML",
        "General",
    ]

    question_count: Literal[5, 10, 15] = 10

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Template title cannot be empty")

        return value


def serialize_template(template):
    return {
        "id": template.id,
        "title": template.title,
        "interview_type": template.interview_type,
        "difficulty": template.difficulty,
        "domain": template.domain,
        "question_count": template.question_count,
        "created_at": (
            template.created_at.isoformat()
            if template.created_at else None
        ),
    }


@router.post("")
def create_interview_template(
    request: InterviewTemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("recruiter")),
):
    template = InterviewTemplate(
        recruiter_id=current_user.id,
        title=request.title,
        interview_type=request.interview_type,
        difficulty=request.difficulty,
        domain=request.domain,
        question_count=request.question_count,
    )

    db.add(template)
    db.commit()
    db.refresh(template)

    return {
        "message": "Interview template created successfully",
        "template": serialize_template(template),
    }


@router.get("")
def get_available_interview_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    templates = (
        db.query(InterviewTemplate)
        .order_by(InterviewTemplate.created_at.desc())
        .all()
    )

    return {
        "total_templates": len(templates),
        "templates": [
            serialize_template(template)
            for template in templates
        ],
    }
