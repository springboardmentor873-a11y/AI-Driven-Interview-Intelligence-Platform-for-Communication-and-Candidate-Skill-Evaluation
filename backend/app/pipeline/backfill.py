"""Backfill interviews scored before evidence receipts existed.

An answer needs backfill when it has no word timings or its scores are not in the evidence format
(categories with per-parameter evidence). If audio or any transcript is stored, the answer is re-queued
through the normal pipeline (assemble > transcribe > analyse > score) and its session report is rebuilt.
Typed or legacy transcripts get estimated word timings and are labelled that way. Answers with nothing to
rebuild from are marked legacy, and the report opens them in the legacy view with a note.

Runs once at start-up (marker in platform settings) and on demand: `python -m app.pipeline.backfill`.
Reports keep their "ready" status during the rebuild, so candidates are not notified a second time.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Answer, InterviewSession, PlatformSetting, utcnow
from . import jobs

log = logging.getLogger("smarthire.backfill")
MARKER = "backfill_receipts_v1"


def needs_backfill(a: Answer) -> bool:
    if a.status in ("recording", "uploaded", "processing") or (a.scores or {}).get("legacy"):
        return False
    cats = (a.scores or {}).get("categories") or {}
    has_params = any((c or {}).get("parameters") for c in cats.values())
    return not a.words or not has_params


def run(db: Session) -> dict:
    counts = {"checked": 0, "requeued": 0, "legacy": 0, "sessions": 0}
    sessions: set[int] = set()
    for a in db.query(Answer).all():
        counts["checked"] += 1
        if not needs_backfill(a):
            continue
        text = (a.transcript or "").strip()
        if a.audio_path or a.browser_segments or text:
            if not a.browser_segments and text:
                words = len(text.split())
                a.browser_segments = [{"text": text, "t0": 0.0, "t1": max(float(a.duration_sec or 0), words / 2.4),
                                       "confidence": None, "source": "typed" if a.transcript_source == "typed" else "legacy"}]
            a.status = "processing"
            db.commit()
            jobs.enqueue(db, "answer", answer_id=a.id)
            counts["requeued"] += 1
            sessions.add(a.session_id)
        else:
            a.scores = {**(a.scores or {}), "legacy": True,
                        "legacy_note": "Scored before evidence receipts and no transcript or audio is stored, so it cannot be rebuilt."}
            db.commit()
            counts["legacy"] += 1
    for sid in sessions:
        s = db.get(InterviewSession, sid)
        if s is not None and s.status == "completed":
            jobs.enqueue(db, "session_report", session_id=sid)
            counts["sessions"] += 1
    return counts


def run_once() -> dict | None:
    with SessionLocal() as db:
        if db.get(PlatformSetting, MARKER) is not None:
            return None
        counts = run(db)
        db.add(PlatformSetting(key=MARKER, value={"at": utcnow().isoformat(), **counts}))
        db.commit()
        if counts["requeued"] or counts["legacy"]:
            log.info("Backfill: %s", counts)
        return counts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as session:
        print(run(session))
