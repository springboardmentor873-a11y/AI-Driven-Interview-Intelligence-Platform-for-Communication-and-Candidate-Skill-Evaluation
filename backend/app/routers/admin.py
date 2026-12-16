from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import live
from ..config import settings
from ..database import get_db
from ..models import AuditLog, InterviewSession, Resume, User, utcnow
from ..security import hash_password, require_roles
from ..serializers import iso, user_out
from ..services.llm import llm
from ..services.notify import audit
from ..services.settings_store import DEFAULTS, get_setting, set_setting

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require_roles("admin")


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2)
    password: str = Field(min_length=8)
    role: str = "recruiter"


class UserPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    name: str | None = None


@router.get("/users")
def users(admin: User = Depends(admin_only), db: Session = Depends(get_db), role: str | None = None, search: str = ""):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if search:
        like = f"%{search.lower()}%"
        q = q.filter(func.lower(User.name).like(like) | func.lower(User.email).like(like))
    counts = dict(db.query(InterviewSession.user_id, func.count(InterviewSession.id)).group_by(InterviewSession.user_id).all())
    return [{**user_out(u), "sessions": counts.get(u.id, 0)} for u in q.order_by(User.created_at.desc()).all()]


@router.post("/users")
def create_user(body: UserCreate, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    if body.role not in ("candidate", "recruiter", "admin"):
        raise HTTPException(400, "Invalid role")
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(400, "Email already registered")
    u = User(email=body.email.lower(), name=body.name, hashed_password=hash_password(body.password), role=body.role)
    db.add(u)
    db.commit()
    audit(db, admin.id, "admin_create_user", f"{u.email} as {u.role}")
    return user_out(u)


@router.patch("/users/{uid}")
def patch_user(uid: int, body: UserPatch, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "You cannot demote or disable your own admin account")
    if body.role:
        if body.role not in ("candidate", "recruiter", "admin"):
            raise HTTPException(400, "Invalid role")
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.name:
        u.name = body.name
    db.commit()
    audit(db, admin.id, "admin_update_user", f"{u.email} role={u.role} active={u.is_active}")
    return user_out(u)


@router.delete("/users/{uid}")
def delete_user(uid: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Erasure on request (for example a grievance raised by email). Removes all of the user's data and files."""
    from .auth import erase_user

    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id:
        raise HTTPException(400, "Delete your own account from the Account page")
    erase_user(db, u)
    audit(db, admin.id, "data_erased", f"account {uid}, by an admin")
    return {"ok": True}


@router.get("/setup")
def setup(admin: User = Depends(admin_only)):
    """Production readiness for the admin Setup pill. The same rules gate /api/ready in production."""
    return {"environment": settings.environment, "items": settings.setup_checklist()}


@router.post("/verify-records")
def verify_records(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Recompute the audit chain and name the first broken entry, if any."""
    from ..trust import verify_chain

    if not settings.feature_trust:
        raise HTTPException(404, "Record verification is turned off (FEATURE_TRUST)")
    result = verify_chain(db)
    audit(db, admin.id, "records_verified", "pass" if result["ok"] else f"fail at entry {result['first_broken']['id']}")
    return result


@router.get("/health-check")
def config_check(admin: User = Depends(admin_only)):
    from ..services import storage

    try:
        store = storage.check()
        store_ok = True
    except Exception as exc:
        store, store_ok = str(exc)[:200], False
    return {"environment": settings.environment, "problems": settings.production_problems(),
            "storage": {"backend": settings.storage_backend, "ok": store_ok, "detail": store},
            "email": "smtp" if settings.smtp_host else "log only (SMTP not configured)",
            "google_sign_in": bool(settings.google_client_id), "ai_provider": llm.provider(), "whisper": llm.whisper_available}


@router.get("/stats")
def stats(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    since = utcnow() - timedelta(days=30)
    by_role = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    by_status = dict(db.query(InterviewSession.status, func.count(InterviewSession.id)).group_by(InterviewSession.status).all())
    by_type = {t: {"count": n, "avg": round(a or 0, 1)} for t, n, a in
               db.query(InterviewSession.interview_type, func.count(InterviewSession.id), func.avg(InterviewSession.overall_score))
               .filter(InterviewSession.status == "completed").group_by(InterviewSession.interview_type).all()}
    completed = db.query(InterviewSession).filter(InterviewSession.status == "completed", InterviewSession.completed_at >= since).all()
    daily: dict[str, int] = {}
    for s in completed:
        if s.completed_at is None:
            continue
        k = s.completed_at.strftime("%Y-%m-%d")
        daily[k] = daily.get(k, 0) + 1
    dist = {"Excellent": 0, "Good": 0, "Average": 0, "Needs Improvement": 0, "Poor": 0}
    for (r,) in db.query(InterviewSession.rating).filter(InterviewSession.rating.isnot(None)).all():
        if r:
            dist[r] = dist.get(r, 0) + 1
    avg = db.query(func.avg(InterviewSession.overall_score)).filter(InterviewSession.status == "completed").scalar()
    return {"users": by_role, "total_users": sum(by_role.values()), "sessions": by_status,
            "resumes": db.query(func.count(Resume.id)).scalar(), "average_score": round(avg or 0, 1),
            "by_type": by_type, "daily_completed": dict(sorted(daily.items())), "rating_distribution": dist,
            "live_now": len(live.active(db)),
            "active_users_30d": db.query(func.count(func.distinct(AuditLog.user_id))).filter(AuditLog.created_at >= since).scalar()}


@router.get("/activity")
def activity(admin: User = Depends(admin_only), db: Session = Depends(get_db), limit: int = 100):
    rows = (db.query(AuditLog, User).outerjoin(User, User.id == AuditLog.user_id)
            .order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all())
    return [{"id": a.id, "user": u.email if u else None, "action": a.action, "detail": a.detail, "created_at": iso(a.created_at),
             "hash": (a.entry_hash or "")[:12], "erased": a.erased}
            for a, u in rows]


@router.get("/settings")
def get_settings(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return {k: get_setting(db, k) for k in DEFAULTS}


@router.put("/settings/{key}")
def put_setting(key: str, value: dict, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    if key not in DEFAULTS:
        raise HTTPException(404, "Unknown setting")
    if key == "scoring_weights":
        try:
            vals = {k: float(value[k]) for k in DEFAULTS[key]}
        except (KeyError, ValueError, TypeError):
            raise HTTPException(400, "Provide numeric weights for communication, confidence, technical and professionalism") from None
        if any(v < 0 for v in vals.values()) or sum(vals.values()) <= 0:
            raise HTTPException(400, "Weights must be positive")
        value = vals
    out = set_setting(db, key, value)
    audit(db, admin.id, "settings_update", f"{key}={value}")
    return out


@router.get("/ai-status")
def ai_status(admin: User = Depends(admin_only)):
    from .. import providers

    return {**providers.status(), "provider": llm.provider(), "model": llm.model_name(), "whisper": llm.whisper_available,
            "configured": {"openai": bool(settings.openai_api_key), "anthropic": bool(settings.anthropic_api_key),
                           "groq": bool(settings.groq_api_key), "ollama": bool(settings.ollama_url)},
            "llm_provider_setting": settings.llm_provider, "flags": settings.feature_flags,
            "vision": "MediaPipe Face Landmarker runs in the candidate's browser; no video leaves the device unless recording upload is enabled."}
