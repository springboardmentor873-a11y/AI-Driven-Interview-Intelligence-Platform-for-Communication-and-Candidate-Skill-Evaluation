import os, shutil
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import evaluation, nlp, providers, questions, reports, vision
from ..cache import cache_delete_prefix
from ..config import settings
from ..deps import audit, current_user, get_db, require_roles
from ..models import aware, Evaluation, Interview, InterviewTemplate, Resume, Turn, User
from ..notify import notify

router = APIRouter(prefix="/api/interviews", tags=["interviews"])
Type = Literal["technical", "hr", "behavioral", "aptitude"]
Level = Literal["easy", "medium", "hard"]


class CreateIn(BaseModel):
    type: Type = "technical"
    domain: str = Field(default="general", min_length=1, max_length=60)
    difficulty: Level = "medium"
    num_questions: int = Field(default=5, ge=1, le=15)
    duration_minutes: int = Field(default=20, ge=5, le=90)
    resume_id: int | None = None
    template_id: int | None = None
    scheduled_at: datetime | None = None


class ConsentIn(BaseModel):
    recording: bool = False
    behavioral_analysis: bool = False
    share_with_recruiters: bool = False
    acknowledged_limitations: bool


class Signals(BaseModel):
    eye_contact_ratio: float | None = Field(default=None, ge=0, le=1)
    engagement: float | None = Field(default=None, ge=0, le=1)
    attention: float | None = Field(default=None, ge=0, le=1)
    hesitation_latency_seconds: float | None = Field(default=None, ge=0, le=600)


class AnswerIn(BaseModel):
    transcript: str = Field(max_length=10000)
    duration_seconds: float = Field(ge=0, le=1800)
    input_mode: Literal["typed", "spoken"] = "typed"
    pause_count: int | None = Field(default=None, ge=0, le=500)
    asr_confidence: float | None = Field(default=None, ge=0, le=1)
    speech_duration_seconds: float | None = Field(default=None, ge=0, le=1800)
    word_details: list[dict] | None = None
    acoustic: dict | None = None
    reference_text: str | None = Field(default=None, max_length=2000)
    pronunciation: dict | None = None
    signals: Signals | None = None


def media_path(iid: int) -> str: return os.path.join(settings.media_dir, str(iid))
def purge_media(iid: int):
    from ..storage import get_media_storage
    get_media_storage().delete_interview_media(iid)


def own(db: Session, iid: int, u: User) -> Interview:
    iv = db.get(Interview, iid)
    if not iv or iv.user_id != u.id: raise HTTPException(404, "Interview not found")
    return iv


def view(iv: Interview, with_eval=False):
    d = {"id": iv.id, "type": iv.type, "domain": iv.domain, "difficulty": iv.difficulty, "current_difficulty": iv.current_difficulty,
         "status": iv.status, "num_questions": iv.num_questions, "current_index": iv.current_index,
         "duration_limit_seconds": iv.duration_limit_seconds,
         "scheduled_at": iv.scheduled_at, "consent": {"given": iv.consent_at is not None, "recording": iv.consent_recording,
         "behavioral": iv.consent_behavioral, "shared": iv.shared_with_recruiters}, "started_at": iv.started_at,
         "completed_at": iv.completed_at, "question_sources": sorted({q["source"] for q in iv.questions})}
    if with_eval and iv.evaluation:
        e = iv.evaluation
        d["evaluation"] = {"overall": e.overall, "rating": e.rating, "complete": e.complete, "coverage": e.coverage,
                           "categories": e.categories, "feedback": e.feedback}
    return d


@router.get("/health/providers")
def provider_health(_: User = Depends(current_user)):
    llm = providers.get_llm()
    return {"llm": {"provider": llm.name, "model": settings.ollama_model, "available": llm.available()},
            "stt": {"available": providers.stt_available(), "model": settings.whisper_model},
            "vision": {"available": vision.vision_available()},
            "text_fallback": True, "note": "When a service is unavailable the interview continues in text mode with template questions."}


@router.post("", status_code=201)
def create(body: CreateIn, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    if body.template_id:
        t = db.get(InterviewTemplate, body.template_id)
        if not t: raise HTTPException(404, "Template not found")
        body.type, body.domain, body.difficulty, body.num_questions, body.duration_minutes = t.type, t.domain, t.difficulty, t.num_questions, t.duration_minutes
    resume = None
    if body.resume_id:
        r = db.get(Resume, body.resume_id)
        if not r or r.user_id != u.id: raise HTTPException(404, "Resume not found")
        resume = r.parsed
    qs = questions.generate(body.type, body.domain, body.difficulty, body.num_questions, resume)
    iv = Interview(user_id=u.id, resume_id=body.resume_id, template_id=body.template_id, type=body.type, domain=body.domain,
                   difficulty=body.difficulty, current_difficulty=body.difficulty, num_questions=len(qs),
                   duration_limit_seconds=body.duration_minutes * 60, scheduled_at=body.scheduled_at, questions=qs)
    db.add(iv); db.flush()
    if body.scheduled_at: notify(db, u, "session_alert", "Interview scheduled", f"{iv.type.title()} interview scheduled for {body.scheduled_at:%Y-%m-%d %H:%M} UTC.")
    db.commit()
    return view(iv)


@router.get("")
def list_mine(
    q: str = "",
    status: str = "",
    interview_type: str = "",
    difficulty: str = "",
    sort: Literal["newest", "oldest", "highest_score"] = "newest",
    limit: int = Query(default=100, ge=1, le=200),
    u: User = Depends(require_roles("candidate")),
    db: Session = Depends(get_db),
):
    stmt = select(Interview).where(Interview.user_id == u.id)
    if status:
        stmt = stmt.where(Interview.status == status)
    if interview_type:
        stmt = stmt.where(Interview.type == interview_type)
    if difficulty:
        stmt = stmt.where(Interview.difficulty == difficulty)
    if sort == "oldest":
        stmt = stmt.order_by(Interview.id.asc())
    else:
        stmt = stmt.order_by(Interview.id.desc())
    items = [view(i, True) for i in db.scalars(stmt.limit(limit))]
    if q.strip():
        ql = q.strip().lower()
        items = [x for x in items if ql in x["domain"].lower() or ql in x["type"].lower() or ql in (x.get("evaluation", {}).get("rating") or "").lower()]
    if sort == "highest_score":
        items.sort(key=lambda x: (x.get("evaluation") is None, -(x.get("evaluation", {}).get("overall") or 0)))
    return items


@router.get("/compare")
def compare_mine(
    interview_ids: list[int] = Query(..., min_length=2, max_length=5),
    u: User = Depends(require_roles("candidate")),
    db: Session = Depends(get_db),
):
    rows = []
    for iid in interview_ids:
        iv = own(db, iid, u)
        if not iv.evaluation:
            raise HTTPException(409, f"Interview {iid} is not evaluated yet")
        ev = iv.evaluation
        rows.append({
            "interview_id": iv.id,
            "type": iv.type,
            "domain": iv.domain,
            "difficulty": iv.difficulty,
            "completed_at": iv.completed_at,
            "overall": ev.overall,
            "rating": ev.rating,
            "complete": ev.complete,
            "coverage": ev.coverage,
            "rubric_version": getattr(ev, "rubric_version", "1.0"),
            "categories": {k: v["score"] for k, v in ev.categories.items()},
        })
    return {"sessions": rows, "note": "Compare sessions with similar difficulty, type, and rubric coverage."}


@router.get("/{iid}")
def get(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    return view(own(db, iid, u), True)


@router.post("/{iid}/consent")
def consent(iid: int, body: ConsentIn, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if iv.status != "created": raise HTTPException(409, "Consent can only be set before the interview starts")
    if not body.acknowledged_limitations: raise HTTPException(422, "You must acknowledge the limitations of behavioural analysis")
    iv.consent_at, iv.consent_recording, iv.consent_behavioral, iv.shared_with_recruiters = datetime.now(timezone.utc), body.recording, body.behavioral_analysis, body.share_with_recruiters
    audit(db, u.id, "consent", f"interview={iid} rec={body.recording} beh={body.behavioral_analysis}"); db.commit()
    return view(iv)


@router.post("/{iid}/start")
def start(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if not iv.consent_at: raise HTTPException(403, "Consent is required before starting")
    if iv.status != "created": raise HTTPException(409, "Interview already started")
    iv.status, iv.started_at = "in_progress", datetime.now(timezone.utc); db.commit()
    return {"question": iv.questions[0]["text"], "question_source": iv.questions[0].get("source", "template"),
            "index": 0, "total": iv.num_questions, "deadline_seconds": iv.duration_limit_seconds}


@router.post("/{iid}/pause")
def pause(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if iv.status != "in_progress": raise HTTPException(409, "Only an in-progress interview can be paused")
    iv.status = "paused"
    audit(db, u.id, "interview_paused", str(iid)); db.commit()
    return view(iv)


@router.post("/{iid}/resume")
def resume_session(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if iv.status != "paused": raise HTTPException(409, "Interview is not paused")
    iv.status = "in_progress"
    audit(db, u.id, "interview_resumed", str(iid)); db.commit()
    idx = min(iv.current_index, max(0, len(iv.questions) - 1))
    q = iv.questions[idx] if iv.questions else {"text": "", "source": "template"}
    return {"question": q["text"], "question_source": q.get("source", "template"),
            "index": iv.current_index, "total": iv.num_questions, "status": iv.status}


@router.post("/{iid}/answer")
def answer(iid: int, body: AnswerIn, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if iv.status != "in_progress": raise HTTPException(409, "Interview is not in progress")
    q = iv.questions[iv.current_index]
    from .. import pronunciation
    m = nlp.text_metrics(body.transcript, body.duration_seconds, input_mode=body.input_mode, pause_count=body.pause_count)
    if body.input_mode == "spoken" and body.asr_confidence is not None:
        m["asr_confidence"] = body.asr_confidence
    if body.pronunciation:
        m["pronunciation"] = body.pronunciation
    else:
        m["pronunciation"] = pronunciation.assess_pronunciation(
            transcript=body.transcript,
            duration_s=body.duration_seconds,
            input_mode=body.input_mode,
            speech_duration_s=body.speech_duration_seconds,
            pause_count=body.pause_count,
            asr_confidence=body.asr_confidence,
            word_details=body.word_details,
            acoustic=body.acoustic,
            reference_text=body.reference_text,
        )
    sig = body.signals.model_dump(exclude_none=True) if (body.signals and iv.consent_behavioral) else {}
    db.add(Turn(interview_id=iv.id, idx=iv.current_index, question=q["text"], question_source=q["source"], keywords=q.get("keywords", []),
                transcript=body.transcript, duration_seconds=body.duration_seconds, signals=sig, metrics=m))
    iv.current_difficulty = questions.adapt_level(iv.current_difficulty, nlp.keyword_relevance(body.transcript, q.get("keywords", [])))
    elapsed = (datetime.now(timezone.utc) - aware(iv.started_at)).total_seconds()
    iv.current_index += 1
    done = iv.current_index >= iv.num_questions or elapsed >= iv.duration_limit_seconds
    nxt, nxt_src = None, None
    if not done:
        hist = [{"question": t.question, "transcript": t.transcript} for t in iv.turns]
        res_parsed = db.get(Resume, iv.resume_id).parsed if iv.resume_id and db.get(Resume, iv.resume_id) else None
        fu = questions.followup(q["text"], body.transcript, iv.current_difficulty, iv.domain, hist, res_parsed) if m["words"] >= 15 else None
        qs = list(iv.questions)
        if fu: qs[iv.current_index] = fu
        iv.questions = qs
        nxt = qs[iv.current_index]["text"]
        nxt_src = qs[iv.current_index].get("source", "template")
    db.commit()
    return {"metrics": m, "done": done, "next_question": nxt, "next_question_source": nxt_src,
            "index": iv.current_index, "difficulty": iv.current_difficulty,
            "behavioral_signals_stored": bool(sig)}


@router.post("/{iid}/transcribe")
async def transcribe(
    iid: int,
    file: UploadFile = File(...),
    reference_text: str | None = None,
    u: User = Depends(require_roles("candidate")),
    db: Session = Depends(get_db),
):
    from .. import pronunciation
    from ..concurrency import ai_slot
    iv = own(db, iid, u)
    if iv.status != "in_progress": raise HTTPException(409, "Interview is not in progress")
    if not providers.stt_available(): raise HTTPException(503, "Speech-to-text unavailable; use text input or browser speech recognition")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024: raise HTTPException(413, "Chunk too large")
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as f: f.write(data); p = f.name
    try:
        with ai_slot():
            res = providers.transcribe_file(p)
        if res is not None:
            res["pronunciation"] = pronunciation.assess_pronunciation(
                transcript=res.get("text", ""),
                duration_s=res.get("duration") or 0.0,
                input_mode="spoken",
                speech_duration_s=res.get("speech_duration"),
                pause_count=res.get("pause_count"),
                asr_confidence=res.get("asr_confidence"),
                word_details=res.get("word_details"),
                acoustic=res.get("acoustic"),
                reference_text=reference_text,
                audio_path=p,
                language=res.get("language"),
            )
    finally: os.unlink(p)
    return res


@router.post("/{iid}/analyze-frame")
async def analyze_webcam_frame(iid: int, file: UploadFile = File(...), u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u)
    if iv.status != "in_progress":
        raise HTTPException(409, "Interview is not in progress")
    if not iv.consent_behavioral:
        raise HTTPException(403, "Behavioral analysis consent not given")
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Frame too large")
    return vision.analyze_frame(data)


@router.websocket("/ws/{iid}")
async def ws_transcribe(websocket: WebSocket, iid: int):
    """Real-time audio chunk transcription over WebSocket (JWT via ?token=...)."""
    from ..security import decode_token
    from ..db import SessionLocal
    from ..models import RevokedToken

    token = websocket.query_params.get("token", "")
    payload = decode_token(token)
    if not payload:
        await websocket.close(code=4401)
        return
    with SessionLocal() as db:
        if db.get(RevokedToken, payload["jti"]):
            await websocket.close(code=4401)
            return
        iv = db.get(Interview, iid)
        if not iv or str(iv.user_id) != str(payload["sub"]):
            await websocket.close(code=4404)
            return

    await websocket.accept()
    import tempfile
    try:
        while True:
            chunk = await websocket.receive_bytes()
            if not providers.stt_available():
                await websocket.send_json({"error": "stt_unavailable", "text": ""})
                continue
            if len(chunk) > settings.max_upload_mb * 1024 * 1024:
                await websocket.send_json({"error": "chunk_too_large"})
                continue
            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as f:
                f.write(chunk)
                p = f.name
            try:
                res = providers.transcribe_file(p)
                await websocket.send_json(res or {"text": ""})
            finally:
                os.unlink(p)
    except WebSocketDisconnect:
        pass


@router.post("/{iid}/recording", status_code=201)
async def recording(iid: int, kind: Literal["audio", "video"], file: UploadFile = File(...), u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    from ..storage import ALLOWED_RECORDING_TYPES, get_media_storage
    iv = own(db, iid, u)
    if not iv.consent_recording: raise HTTPException(403, "Recording consent not given")
    ctype = (file.content_type or "application/octet-stream").split(";")[0].strip().lower()
    if ctype not in ALLOWED_RECORDING_TYPES:
        raise HTTPException(415, "Unsupported recording media type")
    data = await file.read()
    if len(data) > 200 * 1024 * 1024: raise HTTPException(413, "Recording too large")
    get_media_storage().save_recording(iid, kind, data)
    return {"stored": kind, "bytes": len(data)}


@router.post("/{iid}/complete")
def complete(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    from ..concurrency import ai_slot
    iv = own(db, iid, u)
    if iv.status == "completed": return view(iv, True)
    if iv.status not in ("in_progress", "paused") or not iv.turns: raise HTTPException(409, "Answer at least one question before completing")
    iv.status, iv.completed_at = "completed", datetime.now(timezone.utc)
    with ai_slot():
        r = evaluation.evaluate(iv, iv.turns)
    db.add(Evaluation(interview_id=iv.id, categories=r["categories"], overall=r["overall"], rating=r["rating"], coverage=r["coverage"], complete=r["complete"], rubric_version="1.0", feedback=r["feedback"]))
    notify(db, u, "report_ready", "Your interview report is ready", f"Overall: {r['overall']} ({r['rating']}){'' if r['complete'] else ' - provisional, some rubric inputs were unavailable'}")
    audit(db, u.id, "interview_completed", str(iid)); db.commit(); db.refresh(iv)
    cache_delete_prefix("analytics:")
    return view(iv, True)


@router.get("/{iid}/media")
def get_media(iid: int, kind: Literal["video", "audio"] = "video", u: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..storage import get_media_storage
    iv = db.get(Interview, iid)
    if not iv or not iv.consent_recording:
        raise HTTPException(404, "Recording not available")
    if not (iv.user_id == u.id or (u.role == "recruiter" and iv.shared_with_recruiters) or u.role == "admin"):
        raise HTTPException(404, "Recording not available")
    storage = get_media_storage()
    media_type = "video/webm" if kind == "video" else "audio/webm"
    path = storage.get_recording_path(iid, kind)
    if path:
        return FileResponse(path, media_type=media_type)
    raw = storage.get_recording_bytes(iid, kind)
    if raw:
        return Response(raw, media_type=media_type)
    raise HTTPException(404, "Recording file not found")


@router.get("/{iid}/report.pdf")
def report(iid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    iv = db.get(Interview, iid)
    if not iv or not iv.evaluation: raise HTTPException(404, "Report not available")
    if not (iv.user_id == u.id or (u.role == "recruiter" and iv.shared_with_recruiters) or u.role == "admin"):
        raise HTTPException(404, "Report not available")
    owner = db.get(User, iv.user_id)
    return Response(reports.interview_pdf(owner, iv, iv.evaluation), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="smarthire-report-{iid}.pdf"'})


@router.delete("/{iid}", status_code=204)
def delete(iid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    iv = own(db, iid, u); purge_media(iid); audit(db, u.id, "interview_deleted", str(iid)); db.delete(iv); db.commit()
    cache_delete_prefix("analytics:")
