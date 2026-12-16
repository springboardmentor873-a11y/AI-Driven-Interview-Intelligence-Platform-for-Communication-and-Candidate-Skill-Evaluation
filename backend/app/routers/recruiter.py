from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import live
from ..database import get_db
from ..models import InterviewSession, InterviewTemplate, Resume, User
from ..security import require_roles
from ..serializers import iso, resume_out, session_out, user_out
from ..services.analytics import candidate_analytics
from ..services.notify import audit, notify
from ..services.resume_parser import pretty
from .interviews import CreateIn, build_session

router = APIRouter(prefix="/api/recruiter", tags=["recruiter"])
staff = require_roles("recruiter", "admin")


class TemplateIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = ""
    interview_type: str = "mixed"
    domain: str = "general"
    difficulty: str = "medium"
    num_questions: int = Field(5, ge=1, le=15)
    time_per_question: int = Field(150, ge=30, le=600)
    custom_questions: list = []


class AssignIn(BaseModel):
    candidate_email: EmailStr
    scheduled_at: datetime | None = None
    message: str = ""


def _tpl_out(t: InterviewTemplate) -> dict:
    return {"id": t.id, "name": t.name, "description": t.description, "interview_type": t.interview_type,
            "domain": t.domain, "difficulty": t.difficulty, "num_questions": t.num_questions,
            "time_per_question": t.time_per_question, "custom_questions": t.custom_questions, "created_at": iso(t.created_at)}


@router.get("/candidates")
def ranking(user: User = Depends(staff), db: Session = Depends(get_db), search: str = "", min_sessions: int = 1):
    q = (db.query(User.id, User.name, User.email,
                  func.count(InterviewSession.id), func.avg(InterviewSession.overall_score),
                  func.max(InterviewSession.overall_score), func.avg(InterviewSession.communication_score),
                  func.avg(InterviewSession.confidence_score), func.avg(InterviewSession.technical_score),
                  func.avg(InterviewSession.professionalism_score), func.max(InterviewSession.completed_at))
         .join(InterviewSession, InterviewSession.user_id == User.id)
         .filter(User.role == "candidate", InterviewSession.status == "completed"))
    if search:
        like = f"%{search.lower()}%"
        q = q.filter(func.lower(User.name).like(like) | func.lower(User.email).like(like))
    rows = q.group_by(User.id, User.name, User.email).all()
    out = []
    for uid, name, email, n, avg, best, c, cf, t, p, last in rows:
        if n < min_sessions:
            continue
        r = db.query(Resume).filter(Resume.user_id == uid).order_by(Resume.created_at.desc()).first()
        latest = (db.query(InterviewSession).filter(InterviewSession.user_id == uid, InterviewSession.status == "completed")
                  .order_by(InterviewSession.completed_at.desc()).first())
        spark: list[float | None] = []
        if latest:
            for qq in sorted(latest.questions, key=lambda x: x.order):
                a = qq.answer
                sc = (a.scores or {}).get("overall") if a else None
                spark.append(round(sc, 1) if isinstance(sc, (int, float)) else None)
        out.append({"spark": spark, "latest_session_id": latest.id if latest else None,"id": uid, "name": name, "email": email, "sessions": n, "average": round(avg or 0, 1),
                    "best": round(best or 0, 1), "communication": round(c or 0, 1), "confidence": round(cf or 0, 1),
                    "technical": round(t or 0, 1), "professionalism": round(p or 0, 1), "last_interview": iso(last),
                    "primary_domain": r.primary_domain if r else None, "experience_years": r.experience_years if r else None})
    out.sort(key=lambda x: (-x["average"], -x["best"]))
    for i, row in enumerate(out, 1):
        row["rank"] = i
        row["percentile"] = round(100 * (len(out) - i + 1) / len(out)) if out else None
    return out


@router.get("/candidates/{cid}")
def candidate_detail(cid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    c = db.get(User, cid)
    if not c or c.role != "candidate":
        raise HTTPException(404, "Candidate not found")
    sessions = db.query(InterviewSession).filter(InterviewSession.user_id == cid).order_by(InterviewSession.created_at.desc()).all()
    resume = db.query(Resume).filter(Resume.user_id == cid).order_by(Resume.created_at.desc()).first()
    return {"candidate": user_out(c), "analytics": candidate_analytics(db, cid),
            "sessions": [session_out(s) for s in sessions], "resume": resume_out(resume) if resume else None}


@router.get("/compare")
def compare(ids: str = Query(..., description="Comma-separated candidate ids"), user: User = Depends(staff),
            db: Session = Depends(get_db)):
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()][:5]
    except ValueError:
        raise HTTPException(400, "ids must be integers") from None
    result = []
    for cid in id_list:
        c = db.get(User, cid)
        if not c:
            continue
        a = candidate_analytics(db, cid)
        r = db.query(Resume).filter(Resume.user_id == cid).order_by(Resume.created_at.desc()).first()
        result.append({"id": cid, "name": c.name, "email": c.email, "averages": a["averages"], "sessions": a["total_sessions"],
                       "best": a["best_score"], "improvement": a["improvement"], "by_type": a["by_type"],
                       "weak_areas": [w["area"] for w in a["weak_area_prediction"][:3]],
                       "top_skills": ([pretty(t) for c, ts in (r.skills or {}).items() if c != "Soft Skills" for t in ts][:6] if r else []), "experience_years": r.experience_years if r else None})
    return result


@router.get("/templates")
def list_templates(user: User = Depends(staff), db: Session = Depends(get_db)):
    q = db.query(InterviewTemplate)
    if user.role != "admin":
        q = q.filter(InterviewTemplate.created_by == user.id)
    return [_tpl_out(t) for t in q.order_by(InterviewTemplate.created_at.desc()).all()]


@router.post("/templates")
def create_template(body: TemplateIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    t = InterviewTemplate(created_by=user.id, **body.model_dump())
    db.add(t)
    db.commit()
    audit(db, user.id, "template_create", t.name)
    return _tpl_out(t)


@router.put("/templates/{tid}")
def update_template(tid: int, body: TemplateIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    t = db.get(InterviewTemplate, tid)
    if not t or (t.created_by != user.id and user.role != "admin"):
        raise HTTPException(404, "Template not found")
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    db.commit()
    return _tpl_out(t)


@router.delete("/templates/{tid}")
def delete_template(tid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    t = db.get(InterviewTemplate, tid)
    if not t or (t.created_by != user.id and user.role != "admin"):
        raise HTTPException(404, "Template not found")
    db.delete(t)
    db.commit()
    return {"ok": True}


@router.post("/templates/{tid}/assign")
def assign_template(tid: int, body: AssignIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    t = db.get(InterviewTemplate, tid)
    if not t:
        raise HTTPException(404, "Template not found")
    cand = db.query(User).filter(User.email == body.candidate_email.lower()).first()
    if not cand or cand.role != "candidate":
        raise HTTPException(404, "No candidate account with that email. Ask them to sign up first.")
    sched = body.scheduled_at.replace(tzinfo=None) if body.scheduled_at else None
    s = build_session(db, cand, CreateIn(template_id=t.id), assigned_by=user.id,
                      status="scheduled" if sched else "created", scheduled_at=sched)
    when = f" scheduled for {sched:%d %b %Y, %H:%M} UTC" if sched else ""
    notify(db, cand, f"New interview assigned: {t.name}", f"{user.name} assigned you an interview{when}. {body.message}".strip(),
           "reminder", f"/interview/{s.id}", email=True)
    audit(db, user.id, "template_assign", f"template={t.id} candidate={cand.id} session={s.id}")
    return session_out(s)


@router.get("/live")
def live_sessions(user: User = Depends(staff), db: Session = Depends(get_db)):
    return live.active(db)


@router.get("/sessions")
def all_sessions(user: User = Depends(staff), db: Session = Depends(get_db), status: str | None = None, limit: int = 100):
    q = db.query(InterviewSession, User).join(User, User.id == InterviewSession.user_id)
    if status:
        q = q.filter(InterviewSession.status == status)
    rows = q.order_by(InterviewSession.created_at.desc()).limit(min(limit, 500)).all()
    return [{**session_out(s), "candidate": u.name, "candidate_email": u.email} for s, u in rows]
