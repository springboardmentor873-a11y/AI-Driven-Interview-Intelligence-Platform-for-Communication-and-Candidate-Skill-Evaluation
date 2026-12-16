"""Live processing status (server-sent events) and stage retry."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..models import Answer, InterviewSession, Job, User
from ..pipeline import jobs as jobq
from ..security import get_current_user

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _authorised_job(db: Session, jid: int, user: User) -> Job:
    job = db.get(Job, jid)
    if not job:
        raise HTTPException(404, "Job not found")
    sid = job.session_id
    if job.answer_id:
        a = db.get(Answer, job.answer_id)
        sid = a.session_id if a else None
    s = db.get(InterviewSession, sid) if sid else None
    if not s or (s.user_id != user.id and user.role not in ("recruiter", "admin")):
        raise HTTPException(404, "Job not found")
    return job


@router.get("/{jid}")
def get_job(jid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return jobq.job_out(_authorised_job(db, jid, user))


@router.post("/{jid}/retry")
def retry_job(jid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = _authorised_job(db, jid, user)
    if job.status != "failed":
        raise HTTPException(409, "Only a failed job can be retried.")
    if job.answer_id:
        a = db.get(Answer, job.answer_id)
        if a:
            a.status = "processing"
    if job.session_id:
        s = db.get(InterviewSession, job.session_id)
        if s and job.kind == "session_report":
            s.report_status = "processing"
    db.commit()
    return jobq.job_out(jobq.retry(db, job))


@router.get("/{jid}/events")
async def job_events(jid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Streams the job's stage and progress until it finishes. The client reads it with fetch()."""
    if not settings.feature_live_status:
        raise HTTPException(404, "Live status is turned off (FEATURE_LIVE_STATUS); the page polls instead.")
    _authorised_job(db, jid, user)

    async def stream():
        last = None
        for _ in range(3600):  # at most about 30 minutes
            with SessionLocal() as s:
                job = s.get(Job, jid)
                payload = jobq.job_out(job) if job else {"status": "missing"}
            data = json.dumps(payload)
            if data != last:
                yield f"event: progress\ndata: {data}\n\n"
                last = data
            if payload.get("status") in ("done", "failed", "missing"):
                yield f"event: end\ndata: {data}\n\n"
                return
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
