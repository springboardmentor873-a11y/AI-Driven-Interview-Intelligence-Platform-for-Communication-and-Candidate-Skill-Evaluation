import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..config import settings
from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import (Answer, Difficulty, InterviewSession, InterviewTemplate, InterviewType,
                      Question, Resume, Role, SessionStatus, User)
from ..schemas import (AnswerIn, AnswerOut, QuestionOut, SessionCreate, SessionDetail, SessionSummary)
from ..services.question_generator import DIFFICULTIES, TYPES, generate_questions
from ..services.resume_parser import DOMAINS, analyze_resume

router = APIRouter(prefix="/api/interviews", tags=["interviews"])
now = lambda: datetime.now(timezone.utc)


# ---------- helpers ----------
def _summary(db: Session, s: InterviewSession) -> dict:
    cand = db.get(User, s.candidate_id)
    n = db.scalar(select(func.count(Question.id)).where(Question.session_id == s.id)) or 0
    return dict(id=s.id, candidate_id=s.candidate_id, candidate_name=cand.full_name if cand else "",
                interview_type=s.interview_type.value, difficulty=s.difficulty.value, domain=s.domain,
                status=s.status.value, num_questions=n, created_at=s.created_at, started_at=s.started_at,
                ended_at=s.ended_at, has_video=bool(s.video_path), has_audio=bool(s.audio_path))


def _detail(db: Session, s: InterviewSession) -> SessionDetail:
    qs = db.scalars(select(Question).where(Question.session_id == s.id).order_by(Question.order_index)).all()
    answers = db.scalars(select(Answer).where(Answer.question_id.in_([q.id for q in qs]))).all() if qs else []
    return SessionDetail(**_summary(db, s), resume_id=s.resume_id, template_id=s.template_id,
                         questions=[QuestionOut.model_validate(q) for q in qs],
                         answers=[AnswerOut.model_validate(a) for a in answers])


def _load(db: Session, session_id: int, user: User, owner_only: bool = False) -> InterviewSession:
    s = db.get(InterviewSession, session_id)
    is_staff = user.role in (Role.recruiter, Role.admin)
    if not s or (s.candidate_id != user.id and (owner_only or not is_staff)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Interview not found")
    return s


def _require_status(s: InterviewSession, *allowed: SessionStatus):
    if s.status not in allowed:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Interview is {s.status.value}; this action needs: {', '.join(a.value for a in allowed)}")


MAGIC = [(0, b"\x1a\x45\xdf\xa3", "webm"), (4, b"ftyp", "mp4"), (0, b"OggS", "ogg")]
MEDIA_TYPES = {"webm": "video/webm", "mp4": "video/mp4", "ogg": "audio/ogg"}


async def _save_recording(session_id: int, upload: UploadFile, kind: str) -> str:
    head = await upload.read(16)
    ext = next((e for off, sig, e in MAGIC if head[off:off + len(sig)] == sig), None)
    if not ext:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{kind} file is not a supported recording (webm/mp4/ogg)")
    folder = Path(settings.UPLOAD_DIR) / "recordings"
    folder.mkdir(parents=True, exist_ok=True)
    rel = f"recordings/{session_id}-{kind}-{uuid.uuid4().hex[:10]}.{ext}"
    dest = Path(settings.UPLOAD_DIR) / rel
    limit = settings.MAX_RECORDING_MB * 1024 * 1024
    size = len(head)
    try:
        with open(dest, "wb") as f:
            f.write(head)
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                        f"{kind} is larger than {settings.MAX_RECORDING_MB} MB")
                f.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    return rel


def _unlink(rel: str | None):
    if rel:
        (Path(settings.UPLOAD_DIR) / rel).unlink(missing_ok=True)


# ---------- endpoints ----------
@router.get("/options")
def options(_: User = Depends(get_current_user)):
    return {"types": TYPES, "difficulties": DIFFICULTIES, "domains": DOMAINS}


@router.post("", response_model=SessionDetail, status_code=201)
def create_session(data: SessionCreate, db: Session = Depends(get_db),
                   user: User = Depends(require_roles(Role.candidate))):
    itype, diff, domain, n = data.interview_type, data.difficulty, data.domain, data.num_questions
    template = None
    if data.template_id:
        template = db.get(InterviewTemplate, data.template_id)
        if not template:
            raise HTTPException(404, "Template not found")
        itype, diff, domain, n = (template.interview_type.value, template.difficulty.value,
                                  template.domain, template.num_questions)
    if not itype:
        raise HTTPException(422, "Choose an interview type or a template")
    if domain not in DOMAINS:
        raise HTTPException(422, f"domain must be one of: {', '.join(DOMAINS)}")

    resume = None
    if data.resume_id:
        resume = db.get(Resume, data.resume_id)
        if not resume or resume.user_id != user.id:
            raise HTTPException(404, "Resume not found")
    else:
        resume = db.scalar(select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True)))
    parsed = None
    if resume:
        if resume.parsed_data is None and (resume.extracted_text or "").strip():
            resume.parsed_data = analyze_resume(resume.extracted_text)  # auto-analyse on first use
        parsed = resume.parsed_data

    questions = generate_questions(itype, diff, domain, n, parsed)
    session = InterviewSession(candidate_id=user.id, template_id=template.id if template else None,
                               resume_id=resume.id if resume else None,
                               interview_type=InterviewType(itype), difficulty=Difficulty(diff),
                               domain=domain, status=SessionStatus.scheduled)
    db.add(session)
    db.flush()
    for i, q in enumerate(questions, start=1):
        db.add(Question(session_id=session.id, order_index=i, text=q["text"], category=q["category"],
                        time_limit_seconds=q["time_limit_seconds"]))
    db.commit()
    db.refresh(session)
    return _detail(db, session)


@router.get("", response_model=list[SessionSummary])
def list_sessions(candidate_id: int | None = None, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    q = select(InterviewSession).order_by(InterviewSession.id.desc())
    if user.role == Role.candidate:
        q = q.where(InterviewSession.candidate_id == user.id)
    elif candidate_id:
        q = q.where(InterviewSession.candidate_id == candidate_id)
    return [_summary(db, s) for s in db.scalars(q).all()]


@router.get("/{session_id}", response_model=SessionDetail)
def get_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(db, _load(db, session_id, user))


@router.post("/{session_id}/start", response_model=SessionDetail)
def start(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _load(db, session_id, user, owner_only=True)
    _require_status(s, SessionStatus.scheduled)
    s.status, s.started_at = SessionStatus.in_progress, now()
    db.commit()
    return _detail(db, s)


@router.put("/{session_id}/questions/{question_id}/answer", response_model=AnswerOut)
def save_answer(session_id: int, question_id: int, data: AnswerIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    s = _load(db, session_id, user, owner_only=True)
    _require_status(s, SessionStatus.in_progress)
    q = db.get(Question, question_id)
    if not q or q.session_id != s.id:
        raise HTTPException(404, "Question not found")
    a = db.scalar(select(Answer).where(Answer.question_id == q.id)) or Answer(question_id=q.id)
    a.duration_seconds = min(data.duration_seconds, q.time_limit_seconds + 30)
    a.transcript = data.transcript
    words = len(data.transcript.split())
    a.words_per_minute = round(words / (a.duration_seconds / 60), 1) if words and a.duration_seconds > 0 else None
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.post("/{session_id}/recordings", response_model=SessionSummary)
async def upload_recordings(session_id: int, video: UploadFile | None = File(None),
                            audio: UploadFile | None = File(None), db: Session = Depends(get_db),
                            user: User = Depends(get_current_user)):
    s = _load(db, session_id, user, owner_only=True)
    _require_status(s, SessionStatus.in_progress, SessionStatus.completed)
    if not video and not audio:
        raise HTTPException(400, "Send a video and/or audio file")
    if video:
        old, s.video_path = s.video_path, await _save_recording(s.id, video, "video")
        _unlink(old)
    if audio:
        old, s.audio_path = s.audio_path, await _save_recording(s.id, audio, "audio")
        _unlink(old)
    db.commit()
    return _summary(db, s)


@router.get("/{session_id}/recording/{kind}")
def download_recording(session_id: int, kind: str, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    if kind not in ("video", "audio"):
        raise HTTPException(404, "Not found")
    s = _load(db, session_id, user)
    rel = s.video_path if kind == "video" else s.audio_path
    if not rel or not (Path(settings.UPLOAD_DIR) / rel).exists():
        raise HTTPException(404, "Recording not found")
    ext = rel.rsplit(".", 1)[-1]
    media = MEDIA_TYPES.get(ext, "application/octet-stream")
    if kind == "audio" and ext == "mp4":
        media = "audio/mp4"
    return FileResponse(Path(settings.UPLOAD_DIR) / rel, media_type=media)


@router.post("/{session_id}/complete", response_model=SessionDetail)
def complete(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _load(db, session_id, user, owner_only=True)
    _require_status(s, SessionStatus.in_progress)
    s.status, s.ended_at = SessionStatus.completed, now()
    db.commit()
    return _detail(db, s)


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _load(db, session_id, user, owner_only=True)
    _unlink(s.video_path)
    _unlink(s.audio_path)
    db.delete(s)
    db.commit()
