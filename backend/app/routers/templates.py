from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import InterviewTemplate, InterviewType, Difficulty, Role, User
from ..schemas import TemplateIn, TemplateOut
from ..services.resume_parser import DOMAINS

router = APIRouter(prefix="/api/templates", tags=["templates"])


def _out(t: InterviewTemplate, db: Session) -> TemplateOut:
    creator = db.get(User, t.created_by)
    out = TemplateOut.model_validate(t)
    out.creator_name = creator.full_name if creator else ""
    return out


@router.get("", response_model=list[TemplateOut])
def list_templates(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = db.scalars(select(InterviewTemplate).order_by(InterviewTemplate.id.desc())).all()
    return [_out(t, db) for t in rows]


@router.post("", response_model=TemplateOut, status_code=201)
def create_template(data: TemplateIn, db: Session = Depends(get_db),
                    user: User = Depends(require_roles(Role.recruiter, Role.admin))):
    if data.domain not in DOMAINS:
        raise HTTPException(422, f"domain must be one of: {', '.join(DOMAINS)}")
    t = InterviewTemplate(created_by=user.id, title=data.title.strip(),
                          interview_type=InterviewType(data.interview_type),
                          difficulty=Difficulty(data.difficulty), domain=data.domain,
                          num_questions=data.num_questions, duration_minutes=data.duration_minutes)
    db.add(t)
    db.commit()
    db.refresh(t)
    return _out(t, db)


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: int, db: Session = Depends(get_db),
                    user: User = Depends(require_roles(Role.recruiter, Role.admin))):
    t = db.get(InterviewTemplate, template_id)
    if not t:
        raise HTTPException(404, "Template not found")
    if t.created_by != user.id and user.role != Role.admin:
        raise HTTPException(403, "You can only delete your own templates")
    db.delete(t)
    db.commit()
