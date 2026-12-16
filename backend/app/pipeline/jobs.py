"""Database-backed job queue with resumable stages.

Postgres claims jobs with SELECT ... FOR UPDATE SKIP LOCKED, so any number of API processes and workers can
run side by side. SQLite (development) claims with a conditional UPDATE. Each stage records its status, so a
failed job retried by a recruiter or candidate resumes at the stage that failed.
"""
from __future__ import annotations

import logging
import os
import socket
import threading
import time
import traceback
from datetime import timedelta

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, engine
from ..models import Answer, InterviewSession, Job, utcnow

log = logging.getLogger("smarthire.jobs")
WORKER_ID = f"{socket.gethostname()}:{os.getpid()}"
ANSWER_STAGES = ["assemble", "transcribe", "analyse", "score"]
REPORT_STAGES = ["collect", "score", "feedback"]
DEEPFACE_STAGES = ["frames", "expressions"]
KIND_STAGES = {"answer": ANSWER_STAGES, "session_report": REPORT_STAGES, "deepface": DEEPFACE_STAGES}
STAGE_LABELS = {"assemble": "Preparing audio", "transcribe": "Transcribing", "analyse": "Analysing speech",
                "score": "Scoring", "collect": "Waiting for answers", "feedback": "Writing feedback",
                "frames": "Sampling video frames", "expressions": "Reading expressions (informational)"}
STALE_AFTER = timedelta(minutes=10)


class RetryLater(Exception):
    """Raised by a stage that is waiting for other work (does not count as a failed attempt)."""


def _stages(names: list[str]) -> list[dict]:
    return [{"name": n, "label": STAGE_LABELS[n], "status": "pending"} for n in names]


def enqueue(db: Session, kind: str, answer_id: int | None = None, session_id: int | None = None) -> Job:
    names = KIND_STAGES[kind]
    existing = db.query(Job).filter(Job.kind == kind, Job.answer_id == answer_id, Job.session_id == session_id,
                                    Job.status.in_(["queued", "running"])).first()
    if existing:
        return existing
    job = Job(kind=kind, answer_id=answer_id, session_id=session_id, stages=_stages(names), status="queued",
              stage="queued", run_after=utcnow())
    db.add(job)
    db.commit()
    return job


def retry(db: Session, job: Job) -> Job:
    """Requeue a failed job. Stages already done are kept and skipped."""
    stages = [dict(s, status="pending", error=None) if s["status"] in ("failed", "running") else s for s in job.stages]
    job.stages, job.status, job.error, job.attempts = stages, "queued", None, 0
    job.run_after, job.locked_by, job.locked_at = utcnow(), None, None
    db.commit()
    return job


def _claim(db: Session) -> Job | None:
    now = utcnow()
    db.execute(update(Job).where(Job.status == "running", Job.locked_at < now - STALE_AFTER)
               .values(status="queued", locked_by=None))
    db.commit()
    if engine.dialect.name == "postgresql":
        row = db.execute(text(
            "SELECT id FROM jobs WHERE status='queued' AND run_after <= :now ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1"
        ), {"now": now}).first()
        if not row:
            db.rollback()
            return None
        db.execute(update(Job).where(Job.id == row[0]).values(status="running", locked_by=WORKER_ID, locked_at=now))
        db.commit()
        return db.get(Job, row[0])
    for (jid,) in db.execute(select(Job.id).where(Job.status == "queued", Job.run_after <= now).order_by(Job.id).limit(5)):
        res = db.execute(update(Job).where(Job.id == jid, Job.status == "queued")
                         .values(status="running", locked_by=WORKER_ID, locked_at=now))
        db.commit()
        if getattr(res, "rowcount", 0):
            return db.get(Job, jid)
    return None


def _set_stage(db: Session, job: Job, name: str, status: str, error: str | None = None) -> None:
    stages = []
    for s in job.stages:
        s = dict(s)
        if s["name"] == name:
            s["status"] = status
            if status == "running":
                s["started"] = utcnow().isoformat()
            if status in ("done", "failed"):
                s["finished"] = utcnow().isoformat()
            s["error"] = error
        stages.append(s)
    job.stages = stages
    job.stage = name
    done = sum(1 for s in stages if s["status"] == "done")
    job.progress = round(done / len(stages), 2)
    job.locked_at = utcnow()
    db.commit()


def run_job(db: Session, job: Job) -> None:
    from . import vision, worker

    handler = {"answer": worker.process_answer_stage, "session_report": worker.process_report_stage,
               "deepface": vision.process_deepface_stage}[job.kind]
    current = None
    try:
        for s in list(job.stages):
            if s["status"] == "done":
                continue
            current = s["name"]
            _set_stage(db, job, current, "running")
            handler(db, job, current)
            _set_stage(db, job, current, "done")
        job.status, job.stage, job.progress = "done", "done", 1.0
        job.locked_by = None
        db.commit()
    except RetryLater:
        db.rollback()
        job = db.get(Job, job.id) or job
        if current:
            _set_stage(db, job, current, "pending")
        job.status, job.run_after, job.locked_by = "queued", utcnow() + timedelta(seconds=1), None
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.get(Job, job.id) or job
        msg = f"{type(exc).__name__}: {str(exc)[:300]}"
        log.warning("Job %s failed at %s: %s\n%s", job.id, current, msg, traceback.format_exc())
        job.attempts = (job.attempts or 0) + 1
        if current:
            _set_stage(db, job, current, "failed", msg)
        if job.attempts < settings.job_max_attempts:
            job.stages = [dict(s, status="pending") if s["name"] == current else s for s in job.stages]
            job.status, job.run_after = "queued", utcnow() + timedelta(seconds=2 ** job.attempts)
        else:
            job.status, job.error = "failed", msg
            worker.mark_failed(db, job, msg)
        job.locked_by = None
        db.commit()


def run_pending(db: Session | None = None, max_jobs: int = 200, max_seconds: float = 120) -> int:
    """Process queued jobs until none are due. Used by tests, the seed script and the worker loop."""
    own = db is None
    db = db or SessionLocal()
    n, t0 = 0, time.monotonic()
    try:
        while n < max_jobs and time.monotonic() - t0 < max_seconds:
            job = _claim(db)
            if job is None:
                waiting = db.query(Job).filter(Job.status == "queued").count()
                if not waiting:
                    break
                time.sleep(0.2)
                continue
            run_job(db, job)
            n += 1
    finally:
        if own:
            db.close()
    return n


def drain_for_tests(db: Session) -> None:
    """Run jobs, including ones rescheduled while waiting on other jobs, until the queue is empty."""
    for _ in range(50):
        db.execute(update(Job).where(Job.status == "queued").values(run_after=utcnow()))
        db.commit()
        if not db.query(Job).filter(Job.status == "queued").count():
            return
        run_pending(db, max_seconds=60)


class Worker:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    def start(self, n: int = 1) -> None:
        for i in range(max(1, n)):
            t = threading.Thread(target=self._loop, name=f"pipeline-worker-{i}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                with SessionLocal() as db:
                    job = _claim(db)
                    if job is None:
                        self._stop.wait(0.5)
                        continue
                    run_job(db, job)
            except Exception as exc:  # keep the worker alive whatever happens
                log.warning("Worker loop error: %s", exc)
                self._stop.wait(2)


def session_jobs(db: Session, s: InterviewSession) -> list[Job]:
    ids = [q.answer.id for q in s.questions if q.answer is not None]
    q = db.query(Job).filter((Job.session_id == s.id) | (Job.answer_id.in_(ids) if ids else False))
    return q.order_by(Job.id).all()


def job_out(job: Job) -> dict:
    return {"id": job.id, "kind": job.kind, "status": job.status, "stage": job.stage,
            "stage_label": STAGE_LABELS.get(job.stage, job.stage.title()), "progress": job.progress,
            "stages": job.stages, "error": job.error, "answer_id": job.answer_id, "session_id": job.session_id,
            "attempts": job.attempts}


def answer_job(db: Session, answer: Answer) -> Job | None:
    return db.query(Job).filter(Job.answer_id == answer.id).order_by(Job.id.desc()).first()
