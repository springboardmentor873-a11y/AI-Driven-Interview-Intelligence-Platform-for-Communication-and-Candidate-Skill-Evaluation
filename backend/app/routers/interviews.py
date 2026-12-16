from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import live
from ..config import settings
from ..database import get_db
from ..models import (
    Answer,
    AnswerAttempt,
    Decision,
    InterviewSession,
    InterviewTemplate,
    Job,
    Question,
    Resume,
    ScoreOverride,
    ShareLink,
    User,
    utcnow,
)
from ..pipeline import jobs as jobq
from ..pipeline import rubric
from ..pipeline.evidence import TextIndex
from ..pipeline.star import detect as star_detect
from ..pipeline.stt import transcript_from_segments
from ..pipeline.worker import chunk_key, chunk_prefix
from ..ratelimit import limit
from ..security import get_current_user
from ..serializers import iso, question_out, session_out, user_out
from ..services import storage
from ..services.llm import llm
from ..services.notify import audit
from ..services.question_bank import DOMAIN_LABELS
from ..services.question_gen import generate_followup, generate_questions
from ..services.reports import build_pdf
from ..services.settings_store import get_setting, normalized_weights
from ..services.text_utils import keyword_hits
from ..uploads import check_media, read_limited

router = APIRouter(prefix="/api/interviews", tags=["interviews"])
ai_limit = Depends(limit("rate_limit_ai"))
TYPES = {"hr", "technical", "behavioral", "aptitude", "mixed"}
DIFFS = {"easy", "medium", "hard"}
MAX_CHUNK = 2 * 1024 * 1024
MAX_CHUNKS_PER_SEGMENT = 1200
CONSENT_TEXT = (
    "SmartHire records your microphone during each answer and transcribes it. If you turn the camera on, eye contact "
    "and head position are measured in your browser and only summary numbers are sent; video is saved only if you "
    "choose to save a recording. Expression, accent and appearance are never scored. Audio is kept for {audio} days and "
    "saved video for {video} days, then deleted automatically. Your report is visible to you{recruiter}. You can delete "
    "this interview or your whole account at any time from your account page."
)


class CreateIn(BaseModel):
    interview_type: str = "mixed"
    domain: str = "general"
    difficulty: str = "medium"
    num_questions: int = Field(5, ge=1, le=15)
    time_per_question: int | None = Field(None, ge=30, le=600)
    resume_id: int | None = None
    template_id: int | None = None
    adaptive: bool = True
    title: str | None = None
    mode: str = "practice"


class ConsentIn(BaseModel):
    accepted: bool
    camera: bool = True


class VisionIn(BaseModel):
    frames: int = 0
    face_presence_ratio: float = 0
    eye_contact_ratio: float = 0
    head_forward_ratio: float = 0
    lookaway_ratio: float | None = None
    expressions: dict = {}  # informational only, never scored
    first_speech_latency_sec: float | None = None
    long_pauses: int = 0


class BrowserSegment(BaseModel):
    text: str = Field("", max_length=4000)
    t0: float | None = None
    t1: float | None = None
    confidence: float | None = None


class SubmitIn(BaseModel):
    manifest: dict[str, int] = {}
    browser_segments: list[BrowserSegment] = []
    typed_text: str | None = Field(None, max_length=8000)
    duration_sec: float = Field(0, ge=0, le=3600)
    vision: VisionIn = VisionIn()


class IntegrityIn(BaseModel):
    type: str = Field(max_length=40)
    question_id: int | None = None
    detail: str = Field("", max_length=200)


class LiveIn(BaseModel):
    question_index: int = 0
    question_text: str = ""
    eye_contact: float | None = None
    face_present: bool | None = None
    words_so_far: int = 0


def build_session(db: Session, user: User, body: CreateIn, assigned_by: int | None = None, status: str = "created",
                  scheduled_at=None) -> InterviewSession:
    tpl = db.get(InterviewTemplate, body.template_id) if body.template_id else None
    itype = (tpl.interview_type if tpl else body.interview_type).lower()
    domain = tpl.domain if tpl else body.domain
    diff = (tpl.difficulty if tpl else body.difficulty).lower()
    n = tpl.num_questions if tpl else body.num_questions
    if itype not in TYPES or diff not in DIFFS:
        raise HTTPException(400, "Invalid interview type or difficulty")
    resume = None
    if body.resume_id:
        resume = db.get(Resume, body.resume_id)
        if not resume or resume.user_id != user.id:
            raise HTTPException(404, "Resume not found")
    else:
        resume = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.created_at.desc()).first()
    cfg = get_setting(db, "interview")
    tpq = (tpl.time_per_question if tpl else body.time_per_question) or None
    qs, source = generate_questions(itype, domain, diff, n, resume, tpl.custom_questions if tpl else None, tpq)
    title = body.title or (tpl.name if tpl else f"{itype.title()} interview, {DOMAIN_LABELS.get(domain, domain)}")
    mode = "assessment" if assigned_by else (body.mode if body.mode in ("practice", "assessment") else "practice")
    s = InterviewSession(user_id=user.id, resume_id=resume.id if resume else None, template_id=tpl.id if tpl else None,
                         assigned_by=assigned_by, title=title, interview_type=itype, domain=domain, difficulty=diff,
                         time_per_question=tpq or cfg.get("default_time_per_question", 150), mode=mode,
                         adaptive=body.adaptive and cfg.get("adaptive_followups", True), status=status,
                         scheduled_at=scheduled_at, breakdown={"question_source": source}, integrity={"events": []})
    db.add(s)
    db.flush()
    for i, q in enumerate(qs):
        db.add(Question(session_id=s.id, order=i, text=q["text"], category=q["category"], skill=q.get("skill"),
                        difficulty=q.get("difficulty", diff), expected_keywords=q.get("expected_keywords", []),
                        ideal_answer=q.get("ideal_answer", ""), correct_answer=q.get("correct_answer"),
                        time_limit_sec=q.get("time_limit_sec", 150)))
    db.commit()
    db.refresh(s)
    return s


def _get_session(db: Session, sid: int, user: User, allow_staff: bool = False) -> InterviewSession:
    s = db.get(InterviewSession, sid)
    if not s:
        raise HTTPException(404, "Interview not found")
    if s.user_id != user.id and not (allow_staff and user.role in ("recruiter", "admin")):
        raise HTTPException(404, "Interview not found")
    return s


def _get_answer(db: Session, s: InterviewSession, aid: int) -> Answer:
    a = db.get(Answer, aid)
    if not a or a.session_id != s.id:
        raise HTTPException(404, "Answer not found")
    return a


def _require_consent(s: InterviewSession) -> None:
    if not s.consent_at:
        raise HTTPException(403, "Recording has not been consented to for this interview. Review and accept the consent notice first.")


def _answered(q: Question) -> bool:
    return q.answer is not None and q.answer.status != "recording"


def _next_question(s: InterviewSession) -> Question | None:
    return next((q for q in s.questions if not _answered(q)), None)


def consent_text(s: InterviewSession) -> str:
    return CONSENT_TEXT.format(audio=settings.retention_audio_days, video=settings.retention_recording_days,
                               recruiter=" and to the recruiter who assigned this interview" if s.assigned_by else
                               " and, if you apply through a recruiter, to their hiring team")


@router.get("/options")
def options():
    return {"types": sorted(TYPES), "difficulties": ["easy", "medium", "hard"], "domains": DOMAIN_LABELS,
            "ai_provider": llm.provider(), "whisper": llm.whisper_available}


@router.post("", dependencies=[ai_limit])
def create_interview(body: CreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = build_session(db, user, body)
    audit(db, user.id, "interview_create", f"{s.id} {s.interview_type}", "session", s.id, user.id)
    return session_out(s, with_questions=True)


@router.get("")
def list_interviews(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(InterviewSession).filter(InterviewSession.user_id == user.id).order_by(InterviewSession.created_at.desc()).all()
    return [session_out(s) for s in rows]


@router.get("/{sid}")
def get_interview(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    out = session_out(s, with_questions=True, reveal=s.status == "completed" or user.role != "candidate")
    out["consent_text"] = consent_text(s)
    cur = next((q.answer for q in s.questions if q.answer and q.answer.status == "recording"), None)
    out["resume_answer"] = {"answer_id": cur.id, "question_id": cur.question_id, "segments": cur.segments} if cur else None
    return out


@router.delete("/{sid}")
def delete_interview(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    storage.delete(s.recording_path)
    storage.delete_prefix(f"audio/{s.user_id}/{s.id}/")
    db.delete(s)
    db.commit()
    audit(db, user.id, "interview_delete", f"session {sid}", "session", sid, user.id)
    return {"ok": True}


@router.post("/{sid}/consent")
def give_consent(sid: int, body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    if not body.accepted:
        raise HTTPException(400, "You need to accept the notice to record answers. You can leave without recording.")
    s.consent_at, s.consent_version = utcnow(), settings.consent_version
    s.integrity = {**(s.integrity or {}), "camera_consented": body.camera, "events": (s.integrity or {}).get("events", [])}
    db.commit()
    audit(db, user.id, "recording_consent", f"session {s.id} version {settings.consent_version} camera={body.camera}",
          "session", s.id, user.id)
    return {"ok": True, "consent_at": iso(s.consent_at), "version": s.consent_version}


@router.post("/{sid}/start")
def start_interview(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    _require_consent(s)
    if s.report_status in ("processing", "ready") and s.status == "completed" and not any(
            q.answer and q.answer.status == "recording" for q in s.questions):
        raise HTTPException(400, "This interview is already completed")
    if s.status != "in_progress":
        s.status, s.started_at = "in_progress", s.started_at or utcnow()
        db.commit()
    nxt = _next_question(s)
    return {"session": session_out(s), "next_question": question_out(nxt) if nxt else None, "total": len(s.questions),
            "answered": sum(1 for q in s.questions if _answered(q)), "flags": settings.feature_flags}


@router.post("/{sid}/questions/{qid}/attempt")
def begin_attempt(sid: int, qid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Create (or resume) the answer being recorded for a question."""
    s = _get_session(db, sid, user)
    _require_consent(s)
    q = db.get(Question, qid)
    if not q or q.session_id != s.id:
        raise HTTPException(404, "Question not found")
    a = q.answer
    if a is None:
        a = Answer(question_id=q.id, session_id=s.id, status="recording", segments={}, browser_segments=[])
        db.add(a)
        db.commit()
    elif a.status != "recording":
        raise HTTPException(409, "This question has already been answered.")
    return {"answer_id": a.id, "segments": a.segments or {}, "attempt_no": a.attempt_no}


@router.put("/{sid}/answers/{aid}/segments/{seg}/chunks/{idx}")
async def upload_chunk(sid: int, aid: int, seg: int, idx: int, request: Request, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Idempotent chunk upload. Chunks are kept in IndexedDB until this returns, so retries are safe."""
    s = _get_session(db, sid, user)
    _require_consent(s)
    a = _get_answer(db, s, aid)
    if a.status != "recording":
        raise HTTPException(409, "This answer has already been submitted.")
    if not (0 <= seg < 50 and 0 <= idx < MAX_CHUNKS_PER_SEGMENT):
        raise HTTPException(400, "Chunk index out of range")
    data = await request.body()
    if not data:
        raise HTTPException(400, "Empty chunk")
    if len(data) > MAX_CHUNK:
        raise HTTPException(413, "Chunk larger than 2 MB")
    if idx == 0:
        check_media(data)
    storage.save(chunk_key(s, a, seg, idx), data, "audio/webm")
    return {"ok": True, "segment": seg, "index": idx}


def _decide_followup(db: Session, s: InterviewSession, q: Question, a: Answer, text: str) -> Question | None:
    cfg = get_setting(db, "interview")
    if not (settings.feature_followups and s.adaptive and cfg.get("adaptive_followups", True)):
        return None
    if q.is_followup or q.category == "aptitude":
        return None
    if any(x.parent_id == q.id for x in s.questions):
        return None  # at most one follow-up per question
    if sum(1 for x in s.questions if x.is_followup) >= int(cfg.get("max_followups", 2)):
        return None
    words = text.split()
    if len(words) < 5:
        return None
    hit, miss = keyword_hits(text, q.expected_keywords or [])
    coverage = len(hit) / len(q.expected_keywords) if q.expected_keywords else 1.0
    star_missing: list[str] = []
    if q.category == "behavioral":
        ix = TextIndex(transcript_from_segments([{"text": text, "t0": 0, "t1": len(words) / 2.4}]).words)
        star_missing = star_detect(ix)["missing"]
    reasons = []
    if coverage < 0.4:
        reasons.append(f"covered {len(hit)} of {len(q.expected_keywords)} key points")
    if len(words) < 35:
        reasons.append(f"only {len(words)} words")
    if len(star_missing) >= 2:
        reasons.append("STAR parts missing: " + ", ".join(star_missing))
    if not reasons:
        a.followup_log = {"decided": False, "reason": "answer covered the key points", "at": iso(utcnow())}
        return None
    f = generate_followup(q, text, miss, star_missing)
    if not f:
        return None
    for other in s.questions:
        if other.order > q.order:
            other.order += 1
    fq = Question(session_id=s.id, order=q.order + 1, text=f["text"], category=q.category, skill=q.skill,
                  difficulty=q.difficulty, expected_keywords=f.get("expected_keywords", []), ideal_answer=q.ideal_answer,
                  time_limit_sec=min(q.time_limit_sec, 120), is_followup=True, parent_id=q.id)
    db.add(fq)
    a.followup_log = {"decided": True, "reason": "; ".join(reasons), "question": f["text"],
                      "generated_by": llm.provider() if llm.available else "rules", "at": iso(utcnow())}
    return fq


@router.post("/{sid}/answers/{aid}/submit", dependencies=[ai_limit])
def submit_answer(sid: int, aid: int, body: SubmitIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    _require_consent(s)
    a = _get_answer(db, s, aid)
    if a.status != "recording":
        job = jobq.answer_job(db, a)
        return {"already_submitted": True, "job": jobq.job_out(job) if job else None}
    missing = [[int(seg), i] for seg, count in body.manifest.items() for i in range(int(count))
               if not storage.exists(chunk_key(s, a, int(seg), i))]
    if missing:
        return JSONResponse({"detail": f"{len(missing)} audio chunk(s) have not arrived yet. They will be re-sent.",
                             "missing": missing[:500]}, status_code=409)
    q = db.get(Question, a.question_id)
    if q is None:
        raise HTTPException(404, "Question not found")
    segs = [sg.model_dump() for sg in body.browser_segments if sg.text.strip()]
    if body.typed_text and body.typed_text.strip():
        segs = [{"text": body.typed_text.strip(), "t0": 0.0, "t1": max(body.duration_sec, len(body.typed_text.split()) / 2.4),
                 "confidence": None, "source": "typed"}]
    a.segments = {str(k): int(v) for k, v in body.manifest.items()}
    a.browser_segments = segs
    a.duration_sec = body.duration_sec
    vision = body.vision.model_dump()
    a.vision_metrics = vision
    a.transcript = " ".join(sg["text"] for sg in segs)
    a.status = "processing"
    fq = _decide_followup(db, s, q, a, a.transcript)
    db.commit()
    job = jobq.enqueue(db, "answer", answer_id=a.id)
    if s.report_status in ("ready", "stale", "failed"):
        s.report_status = "stale"
        db.commit()
    db.refresh(s)
    nxt = _next_question(s)
    return {"job": jobq.job_out(job), "followup_added": fq is not None,
            "followup_reason": (a.followup_log or {}).get("reason") if fq else None,
            "next_question": question_out(nxt) if nxt else None,
            "answered": sum(1 for x in s.questions if _answered(x)), "total": len(s.questions)}


@router.post("/{sid}/answers/{aid}/retry")
def retry_answer(sid: int, aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Practice mode: keep the scored attempt for comparison and record the question again."""
    if not settings.feature_retry_diff:
        raise HTTPException(404, "Retry is turned off")
    s = _get_session(db, sid, user)
    if s.mode != "practice":
        raise HTTPException(400, "Re-recording is only available in practice interviews.")
    a = _get_answer(db, s, aid)
    if a.status != "scored":
        raise HTTPException(409, "Wait for this answer to finish scoring before re-recording it.")
    db.add(AnswerAttempt(answer_id=a.id, attempt_no=a.attempt_no, snapshot={
        "transcript": a.transcript, "words": a.words, "speech_metrics": {k: v for k, v in (a.speech_metrics or {}).items() if k != "waveform"},
        "scores": a.scores, "judged": a.judged, "duration_sec": a.duration_sec, "provider_log": a.provider_log,
        "created_at": iso(a.updated_at or a.created_at)}))
    storage.delete_prefix(chunk_prefix(s, a))
    a.attempt_no += 1
    a.status, a.segments, a.browser_segments, a.audio_path = "recording", {}, [], None
    a.words, a.transcript, a.judged, a.scores, a.feedback, a.speech_metrics = [], "", {}, {}, {}, {}
    a.low_confidence = a.needs_review = False
    if s.report_status == "ready":
        s.report_status = "stale"
    s.status = "in_progress"
    db.commit()
    return {"answer_id": a.id, "attempt_no": a.attempt_no, "question": question_out(a.question)}


def _diff_view(snap: dict) -> dict:
    sc = snap.get("scores") or {}
    m = snap.get("speech_metrics") or {}
    return {
        "overall": sc.get("overall"), "rating": sc.get("rating"),
        "categories": {k: v.get("score") for k, v in (sc.get("categories") or {}).items()},
        "parameters": {f"{c}.{k}": p.get("score") for c, v in (sc.get("categories") or {}).items() for k, p in v.get("parameters", {}).items()},
        "metrics": {"wpm": m.get("wpm"), "filler_rate": m.get("filler_rate"), "word_count": m.get("word_count"),
                    "long_pauses": len(m.get("long_pauses") or []), "hedges": len(m.get("hedges") or []),
                    "grammar_issues": len(m.get("grammar_issues") or []), "first_speech_sec": m.get("first_speech_sec")},
        "transcript": snap.get("transcript", ""),
    }


@router.get("/{sid}/answers/{aid}/diff")
def answer_diff(sid: int, aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    a = _get_answer(db, s, aid)
    if not a.attempts:
        raise HTTPException(404, "There is no earlier attempt to compare with.")
    prev = a.attempts[-1]
    current = {"transcript": a.transcript, "speech_metrics": a.speech_metrics, "scores": a.scores}
    return {"question_id": a.question_id, "before": {"attempt_no": prev.attempt_no, **_diff_view(prev.snapshot)},
            "after": {"attempt_no": a.attempt_no, "status": a.status, **_diff_view(current)}}


def _staff_view(db: Session, user: User, s: InterviewSession, what: str) -> None:
    if user.id != s.user_id:
        audit(db, user.id, f"{what}_view", f"session {s.id}", "session", s.id, s.user_id)


@router.get("/{sid}/answers/{aid}/audio")
def answer_audio(sid: int, aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    a = _get_answer(db, s, aid)
    if not a.audio_path or not storage.exists(a.audio_path):
        raise HTTPException(404, "No audio is stored for this answer (it may have passed the retention period).")
    _staff_view(db, user, s, "audio")
    return Response(storage.read(a.audio_path), media_type="audio/wav")


def _vtt_time(t: float) -> str:
    h, rem = divmod(max(0.0, t), 3600)
    m, sec = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{sec:06.3f}"


@router.get("/{sid}/answers/{aid}/captions.vtt")
def answer_captions(sid: int, aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    a = _get_answer(db, s, aid)
    words = a.words or []
    lines = ["WEBVTT", ""]
    for i in range(0, len(words), 7):
        group = words[i : i + 7]
        lines += [f"{_vtt_time(group[0]['start'])} --> {_vtt_time(group[-1]['end'])}", " ".join(w["w"] for w in group), ""]
    return Response("\n".join(lines), media_type="text/vtt")


@router.post("/{sid}/integrity")
def integrity_event(sid: int, body: IntegrityIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Informational only. Never used in any score and never triggers an automatic outcome."""
    s = _get_session(db, sid, user)
    if body.type not in ("tab_hidden", "window_blur", "multiple_faces", "face_absent"):
        raise HTTPException(400, "Unknown signal type")
    integ = dict(s.integrity or {})
    events = list(integ.get("events", []))[-199:]
    events.append({"type": body.type, "question_id": body.question_id, "detail": body.detail, "at": iso(utcnow())})
    integ["events"] = events
    s.integrity = integ
    db.commit()
    return {"ok": True}


@router.post("/{sid}/live")
def live_heartbeat(sid: int, body: LiveIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    live.heartbeat(db, s.id, {"candidate": user.name, "candidate_id": user.id, "title": s.title, **body.model_dump()})
    return {"ok": True}


@router.post("/{sid}/complete")
def complete_interview(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    if not any(_answered(q) for q in s.questions):
        raise HTTPException(400, "Answer at least one question before finishing.")
    for q in s.questions:
        if q.answer is not None and q.answer.status == "recording":
            storage.delete_prefix(chunk_prefix(s, q.answer))
            db.delete(q.answer)
    s.report_status = "processing"
    db.commit()
    live.end(db, s.id)
    job = jobq.enqueue(db, "session_report", session_id=s.id)
    audit(db, user.id, "interview_complete", f"session {s.id}", "session", s.id, user.id)
    return {"status": "processing", "job": jobq.job_out(job)}


@router.get("/{sid}/status")
def processing_status(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    return {"report_status": s.report_status, "jobs": [jobq.job_out(j) for j in jobq.session_jobs(db, s)]}


@router.post("/{sid}/recording")
async def upload_recording(sid: int, file: UploadFile = File(...), user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    s = _get_session(db, sid, user)
    _require_consent(s)
    if not get_setting(db, "interview").get("store_recordings", True):
        raise HTTPException(403, "Saving recordings is turned off by your administrator")
    data = await read_limited(file, settings.max_upload_mb * 1024 * 1024)
    check_media(data)
    key = f"recordings/{s.user_id}/session_{s.id}.webm"
    storage.save(key, data, "video/webm")
    s.recording_path = key
    db.commit()
    if settings.feature_deepface:
        jobq.enqueue(db, "deepface", session_id=s.id)
    return {"ok": True, "size_mb": round(len(data) / 1e6, 1)}


@router.get("/{sid}/recording")
def get_recording(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    if not s.recording_path or not storage.exists(s.recording_path):
        raise HTTPException(404, "No recording for this interview")
    _staff_view(db, user, s, "recording")
    return Response(storage.read(s.recording_path), media_type="video/webm")


def answer_view(a: Answer | None) -> dict | None:
    if a is None:
        return None
    return {"id": a.id, "status": a.status, "attempt_no": a.attempt_no, "attempts": len(a.attempts),
            "transcript": a.transcript, "transcript_source": a.transcript_source, "words": a.words or [],
            "word_level": a.word_level, "duration_sec": a.duration_sec, "has_audio": bool(a.audio_path),
            "measured": a.speech_metrics or {}, "vision": dict((a.vision_metrics or {}).items()),
            "judged": a.judged or {}, "scores": a.scores or {}, "feedback": a.feedback or {},
            "provider_log": a.provider_log or [], "followup_log": a.followup_log or {},
            "low_confidence": a.low_confidence, "needs_review": a.needs_review,
            "legacy": bool((a.scores or {}).get("legacy")), "legacy_note": (a.scores or {}).get("legacy_note")}


def report_payload(db: Session, s: InterviewSession, viewer: User | None = None, shared: bool = False) -> dict:
    from ..pipeline.worker import report_items

    owner = db.get(User, s.user_id)
    if owner is None:
        raise HTTPException(404, "Interview not found")
    items = {i["question_id"]: i for i in report_items(db, s)}
    questions = []
    for q in s.questions:
        qo = question_out(q, reveal=True)
        qo["answer"] = answer_view(q.answer)
        if q.answer is not None and q.id in items:
            qo["answer"]["scores"] = items[q.id]["scores"]  # with recruiter overrides applied
        qo["skipped"] = bool(items.get(q.id, {}).get("skipped"))
        questions.append(qo)
    b = s.breakdown or {}
    overrides = db.query(ScoreOverride).filter(ScoreOverride.session_id == s.id).order_by(ScoreOverride.id).all()
    decisions = db.query(Decision).filter(Decision.session_id == s.id).order_by(Decision.id).all()
    staff = viewer is not None and viewer.role in ("recruiter", "admin")
    users = {u.id: u.name for u in db.query(User).filter(User.id.in_({o.user_id for o in overrides} | {d.user_id for d in decisions})).all()} if (overrides or decisions) else {}
    return {
        "session": {**session_out(s), "mode": s.mode, "report_status": s.report_status, "consent_at": iso(s.consent_at)},
        "candidate": {"id": owner.id, "name": owner.name} if shared else user_out(owner),
        "scores": {"communication": s.communication_score, "confidence": s.confidence_score, "technical": s.technical_score,
                   "professionalism": s.professionalism_score, "overall": s.overall_score, "rating": s.rating},
        "overall_status": b.get("overall_status", "ok"), "partial": b.get("partial", False),
        "missing_categories": b.get("missing_categories", []), "weights": b.get("weights") or normalized_weights(db),
        "weights_used": b.get("weights_used", {}), "sub_scores": b.get("sub_scores", {}),
        "category_overrides": b.get("overridden", {}), "vision_used": b.get("vision_used", False),
        "question_source": b.get("question_source"), "low_confidence_count": b.get("low_confidence", 0),
        "recommendation": b.get("recommendation") if staff else None, "feedback": s.feedback or {}, "questions": questions,
        "rubric": [rubric.as_dict(c) for c in sorted(db.query(rubric.Competency).all(), key=lambda c: c.id)],
        "overrides": [{"id": o.id, "answer_id": o.answer_id, "target": o.target, "old_value": o.old_value,
                       "new_value": o.new_value, "reason_code": o.reason_code, "note": o.note, "version": o.version,
                       "by": users.get(o.user_id or 0), "at": iso(o.created_at)} for o in overrides] if not shared else [],
        "decisions": [{"decision": d.decision, "note": d.note, "by": users.get(d.user_id or 0), "at": iso(d.created_at)}
                      for d in decisions] if staff else [],
        "integrity": (s.integrity or {}).get("events", []) if staff else [],
        "has_recording": bool(s.recording_path) and not shared,
        "deepface": (s.breakdown or {}).get("deepface") if staff else None,
        "shared": shared,
        "flags": settings.feature_flags,
        "verification": _verification(db, s),
    }


def _verification(db: Session, s: InterviewSession) -> dict | None:
    if not settings.feature_trust:
        return None
    from ..trust import verify_session

    v = verify_session(db, s)
    return {"status": v["status"], "signed_at": v.get("signed_at"), "code": v.get("code"), "changes": len(v.get("changes", []))}


@router.get("/{sid}/report")
def get_report(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    if s.report_status != "ready":
        return JSONResponse({"detail": "The report is still being prepared.", "report_status": s.report_status,
                             "jobs": [jobq.job_out(j) for j in jobq.session_jobs(db, s)]}, status_code=409)
    _staff_view(db, user, s, "report")
    return report_payload(db, s, user)


@router.get("/{sid}/report.pdf")
def get_report_pdf(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    if s.report_status != "ready":
        raise HTTPException(409, "The report is still being prepared.")
    _staff_view(db, user, s, "report_pdf")
    pdf = build_pdf(report_payload(db, s, user))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="smarthire_report_{s.id}.pdf"'})


def share_links_for(db: Session, s: InterviewSession) -> list[dict]:
    rows = db.query(ShareLink).filter(ShareLink.session_id == s.id).order_by(ShareLink.id.desc()).all()
    return [{"id": r.id, "expires_at": iso(r.expires_at), "revoked": r.revoked, "views": r.views,
             "created_at": iso(r.created_at)} for r in rows]


@router.get("/{sid}/jobs/latest", include_in_schema=False)
def latest_job(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    s = _get_session(db, sid, user, allow_staff=True)
    j = db.query(Job).filter(Job.session_id == s.id).order_by(Job.id.desc()).first()
    return jobq.job_out(j) if j else {}
