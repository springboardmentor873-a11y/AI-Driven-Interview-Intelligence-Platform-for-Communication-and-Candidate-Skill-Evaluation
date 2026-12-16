import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Resume, User
from ..ratelimit import limit
from ..security import get_current_user
from ..serializers import resume_out
from ..services import storage
from ..services.notify import audit
from ..services.resume_parser import parse_resume
from ..uploads import check_document, read_limited

router = APIRouter(prefix="/api/resumes", tags=["resumes"])
ALLOWED = {".pdf": "application/pdf", ".txt": "text/plain",
           ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
MAX_RESUMES = 10


@router.post("", dependencies=[Depends(limit("rate_limit_ai"))])
async def upload_resume(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, "Upload a PDF, DOCX or TXT resume")
    if db.query(Resume).filter(Resume.user_id == user.id).count() >= MAX_RESUMES:
        raise HTTPException(400, f"You can keep up to {MAX_RESUMES} resumes. Delete an old one first.")
    data = await read_limited(file, 8 * 1024 * 1024)
    check_document(data, suffix)
    key = f"resumes/{user.id}/{uuid.uuid4().hex}{suffix}"
    storage.save(key, data, ALLOWED[suffix])
    try:
        with storage.as_local_file(key, suffix) as path:
            parsed = parse_resume(path)
    except Exception as exc:
        storage.delete(key)
        raise HTTPException(422, f"Could not read this resume: {str(exc)[:200]}") from exc
    name = Path(file.filename or "resume").name[:200]
    r = Resume(user_id=user.id, filename=name, path=key, **parsed_fields(parsed))
    db.add(r)
    db.commit()
    audit(db, user.id, "resume_upload", r.filename)
    return resume_out(r)


def parsed_fields(p: dict) -> dict:
    keys = ["text", "candidate_name", "skills", "technologies", "education", "experience", "experience_years",
            "primary_domain", "summary", "parser"]
    return {k: p.get(k) for k in keys}


@router.get("")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.created_at.desc()).all()
    return [resume_out(r) for r in rows]


@router.get("/{resume_id}")
def get_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Resume, resume_id)
    if not r or (r.user_id != user.id and user.role == "candidate"):
        raise HTTPException(404, "Resume not found")
    return resume_out(r, full=True)


@router.delete("/{resume_id}")
def delete_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Resume not found")
    storage.delete(r.path)
    db.delete(r)
    db.commit()
    return {"ok": True}
