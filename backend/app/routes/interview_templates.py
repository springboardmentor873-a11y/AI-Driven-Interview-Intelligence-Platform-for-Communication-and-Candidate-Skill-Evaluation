
from typing import Literal

from fastapi import APIRouter, Depends, BackgroundTasks
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.models.interview_template import InterviewTemplate
from app.models.notification import Notification
from app.services.email_service import send_notification_email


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
    background_tasks: BackgroundTasks,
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
    db.flush()

    candidates = (
        db.query(User)
        .filter(
            User.role == "job_seeker",
            User.is_active.is_(True),
            User.is_verified.is_(True),
        )
        .all()
    )

    for candidate in candidates:
        notification = Notification(
            user_id=candidate.id,
            title="New Interview Available",
            message=(
                f"Recruiter {current_user.full_name} posted "
                f"'{template.title}'. You can now select this "
                f"interview in your Interview Setup."
            ),
            notification_type="new_interview",
            template_id=template.id,
        )

        db.add(notification)

    db.commit()
    db.refresh(template)

    for candidate in candidates:
        background_tasks.add_task(
            send_notification_email,
            candidate.email,
            "SmartHire AI - New Interview Available",
            (
                f"Hello {candidate.full_name},\n\n"
                f"Recruiter {current_user.full_name} has posted "
                f"a new interview: {template.title}.\n\n"
                f"Type: {template.interview_type}\n"
                f"Difficulty: {template.difficulty}\n"
                f"Domain: {template.domain}\n"
                f"Questions: {template.question_count}\n\n"
                "Log in to SmartHire AI and select this interview "
                "in your Interview Setup.\n\n"
                "Regards,\nSmartHire AI Team"
            ),
        )

    return {
        "message": "Interview template created successfully",
        "notified_candidates": len(candidates),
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
