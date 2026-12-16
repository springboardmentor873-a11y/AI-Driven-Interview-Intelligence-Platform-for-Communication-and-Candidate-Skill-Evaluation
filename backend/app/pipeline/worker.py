"""Pipeline stages for one answer, and the session report roll-up.

Run as a standalone worker with:  python -m app.pipeline.worker
"""
from __future__ import annotations

import copy
import logging
import signal
import time

import numpy as np
from sqlalchemy.orm import Session

from ..models import Answer, InterviewSession, Job, Question, ScoreOverride, User, utcnow
from ..services import storage
from ..services.settings_store import get_setting, normalized_weights
from . import audio, features, prosody, rubric, star, stt, vad
from .evidence import TextIndex
from .feedback import answer_feedback, recommendation, session_feedback
from .jobs import RetryLater
from .judge import judge
from .scoring import CATEGORY_PARAMETERS, aggregate, apply_overrides, build_answer_scores

log = logging.getLogger("smarthire.worker")


def chunk_prefix(s: InterviewSession, a: Answer) -> str:
    return f"audio/{s.user_id}/{s.id}/a{a.id}/"


def chunk_key(s: InterviewSession, a: Answer, seg: int, idx: int) -> str:
    return f"{chunk_prefix(s, a)}s{seg}/{idx:05d}.webm"


def wav_key(s: InterviewSession, a: Answer) -> str:
    return f"{chunk_prefix(s, a)}answer.wav"


def _log(a: Answer, entry: dict) -> None:
    a.provider_log = [e for e in (a.provider_log or []) if e.get("stage") != entry.get("stage")] + [entry]


def _pcm(a: Answer) -> np.ndarray:
    if a.audio_path and storage.exists(a.audio_path):
        return audio.from_wav_bytes(storage.read(a.audio_path))
    return np.zeros(0, dtype=np.float32)


def process_answer_stage(db: Session, job: Job, stage: str) -> None:
    a = db.get(Answer, job.answer_id)
    if a is None:
        raise RuntimeError("answer no longer exists")
    s = db.get(InterviewSession, a.session_id)
    q = db.get(Question, a.question_id)
    if s is None or q is None:
        raise RuntimeError("interview or question no longer exists")
    if stage == "assemble":
        t0 = time.perf_counter()
        segs = []
        for seg, count in sorted((a.segments or {}).items(), key=lambda kv: int(kv[0])):
            parts = [storage.read(chunk_key(s, a, int(seg), i)) for i in range(int(count)) if storage.exists(chunk_key(s, a, int(seg), i))]
            segs.append(b"".join(parts))
        pcm = audio.assemble(segs)
        if pcm.size:
            key = wav_key(s, a)
            storage.save(key, audio.to_wav_bytes(pcm), "audio/wav")
            a.audio_path = key
            a.duration_sec = max(a.duration_sec or 0, round(len(pcm) / audio.SR, 2))
        _log(a, {"stage": "assemble", "provider": "pyav", "model": None, "latency_ms": int((time.perf_counter() - t0) * 1000),
                 "segments": len(segs), "audio_seconds": round(len(pcm) / audio.SR, 2)})
        db.commit()
    elif stage == "transcribe":
        t = stt.transcribe(_pcm(a), a.browser_segments or [])
        a.words, a.transcript, a.word_level = t.words, t.text, t.word_level
        a.transcript_source = t.provider[:20]
        _log(a, t.log_entry())
        db.commit()
    elif stage == "analyse":
        pcm = _pcm(a)
        v = vad.detect(pcm) if pcm.size else None
        pr = prosody.analyse(pcm) if pcm.size else None
        m = features.compute(a.words or [], a.duration_sec or 0, v, pr, a.word_level)
        m["waveform"] = audio.waveform_peaks(pcm)
        m["typed"] = a.transcript_source == "typed"
        a.speech_metrics = m
        if v:
            _log(a, {"stage": "vad", "provider": v["provider"], "model": "silero_vad.onnx" if v["provider"] == "silero-vad" else None,
                     "latency_ms": v["latency_ms"]})
        if pr:
            _log(a, {"stage": "prosody", "provider": pr["provider"], "model": pr.get("version"), "latency_ms": pr["latency_ms"]})
        _log(a, {"stage": "analyse", "provider": "smarthire-metrics", "model": "features v2", "latency_ms": 0})
        db.commit()
    elif stage == "score":
        comps = [c for c in rubric.for_category(db, q.category) if not (q.category == "aptitude" and c.key == "technical_accuracy")]
        ix = TextIndex(a.words or [])
        st = star.detect(ix) if q.category == "behavioral" and len(ix) else None
        use_llm = get_setting(db, "ai").get("use_llm_grading", True)
        j = judge(q, ix, a.speech_metrics or {}, st, comps, use_llm=use_llm)
        scores = build_answer_scores(q, a.words or [], a.speech_metrics or {}, a.vision_metrics or {}, a.duration_sec or 0, j, comps)
        a.judged = {**{k: v for k, v in j.items() if k != "provider"}, "star": st,
                    "rubric_version": rubric.RUBRIC_VERSION}
        a.scores = scores
        a.feedback = answer_feedback(q, scores, j, st)
        a.low_confidence = bool(j.get("low_confidence"))
        unverified = any(c.get("status") == "unverified" for c in (j.get("competencies") or {}).values())
        a.needs_review = a.low_confidence or unverified
        a.status = "scored"
        _log(a, j["provider"])
        db.commit()


def mark_failed(db: Session, job: Job, msg: str) -> None:
    if job.answer_id:
        a = db.get(Answer, job.answer_id)
        if a:
            a.status = "failed"
    if job.session_id:
        s = db.get(InterviewSession, job.session_id)
        if s:
            s.report_status = "failed"


# ----- session roll-up ----------------------------------------------------------

def _skipped_scores(q: Question) -> dict:
    ev = [{"start": 0, "end": 0, "i0": 0, "i1": 0, "quote": "(no answer recorded)", "label": "skipped"}]

    def p(score, reason):
        return {"score": score, "basis": "measured", "status": "ok" if score is not None else "insufficient",
                "reason": reason, "evidence": ev if score is not None else []}

    cats: dict[str, dict] = {}
    for cat, keys in CATEGORY_PARAMETERS.items():
        params = {k: p(None, "Question skipped.") for k in keys}
        cats[cat] = {"parameters": params}
    cats["technical"]["parameters"]["answer_completeness"] = p(0.0, "Question skipped.")
    cats["technical"]["parameters"]["keyword_relevance"] = p(0.0, "Question skipped.")
    cats["communication"]["parameters"]["response_completeness"] = p(0.0, "Question skipped.")
    cats["professionalism"]["parameters"]["interview_etiquette"] = p(25.0, "Question skipped.")
    from .scoring import category_score

    for c in cats.values():
        c["score"] = category_score(c["parameters"])
    return {"categories": cats, "overall": None, "overall_status": "insufficient", "rating": None, "skipped": True}


def report_items(db: Session, s: InterviewSession) -> list[dict]:
    overrides = db.query(ScoreOverride).filter(ScoreOverride.session_id == s.id, ScoreOverride.answer_id.isnot(None)).all()
    by_answer: dict[int, list] = {}
    for o in overrides:
        if o.answer_id is not None:
            by_answer.setdefault(o.answer_id, []).append(o)
    items = []
    for q in s.questions:
        a = q.answer
        base = {"question_id": q.id, "order": q.order + 1, "question": q.text, "category": q.category, "skill": q.skill,
                "is_followup": q.is_followup}
        if a is None or a.status in ("recording",):
            if q.is_followup:
                continue
            items.append({**base, "transcript": "", "words": [], "scores": _skipped_scores(q), "skipped": True, "star": None})
        elif a.status == "scored":
            sc = apply_overrides(copy.deepcopy(a.scores or {}), by_answer.get(a.id, []))
            items.append({**base, "transcript": a.transcript, "words": a.words or [], "scores": sc,
                          "star": (a.judged or {}).get("star"), "answer_id": a.id})
    return items


def build_report(db: Session, s: InterviewSession, with_feedback: bool = True) -> dict:
    items = report_items(db, s)
    cat_over = {}
    for o in sorted(db.query(ScoreOverride).filter(ScoreOverride.session_id == s.id, ScoreOverride.answer_id.is_(None)).all(),
                    key=lambda o: o.version):
        if o.target.startswith("category."):
            cat_over[o.target.split(".", 1)[1]] = o.new_value
    weights = normalized_weights(db)
    agg = aggregate(items, weights, cat_over)
    s.communication_score, s.confidence_score = agg["communication"], agg["confidence"]
    s.technical_score, s.professionalism_score = agg["technical"], agg["professionalism"]
    s.overall_score, s.rating = agg["overall"], agg["rating"]
    prev = s.breakdown or {}
    s.breakdown = {**prev, "sub_scores": agg["sub_scores"], "weights": weights, "weights_used": agg["weights_used"],
                   "overall_status": agg["overall_status"], "partial": agg["partial"],
                   "missing_categories": agg["missing_categories"], "overridden": agg["overridden"],
                   "skipped": sum(1 for i in items if i.get("skipped")),
                   "low_confidence": sum(1 for q in s.questions if q.answer and q.answer.low_confidence),
                   "vision_used": any((q.answer.vision_metrics or {}).get("frames", 0) >= 10 for q in s.questions if q.answer),
                   "recommendation": recommendation(agg)}
    if with_feedback:
        s.feedback = session_feedback(agg, items, s)
    db.commit()
    return agg


def process_report_stage(db: Session, job: Job, stage: str) -> None:
    from ..services.notify import audit, notify

    s = db.get(InterviewSession, job.session_id)
    if s is None:
        raise RuntimeError("interview no longer exists")
    if stage == "collect":
        pending = [q for q in s.questions if q.answer and q.answer.status in ("uploaded", "processing")]
        if pending:
            raise RetryLater()
        for q in list(s.questions):
            if q.is_followup and (q.answer is None or q.answer.status == "recording"):
                s.questions.remove(q)
        db.commit()
    elif stage == "score":
        build_report(db, s, with_feedback=False)
    elif stage == "feedback":
        build_report(db, s, with_feedback=True)
        first = s.report_status != "ready"
        s.report_status = "ready"
        s.status, s.completed_at = "completed", s.completed_at or utcnow()
        db.commit()
        from ..trust import sign_session

        sign_session(db, s)
        owner = db.get(User, s.user_id)
        if first and owner is not None:
            label = f"{s.overall_score:.0f}/100 ({s.rating})" if s.overall_score is not None else "partial results"
            notify(db, owner, f"Your report is ready: {label}", (s.feedback or {}).get("headline", ""), "report",
                   f"/interviews/{s.id}/report", email=True)
            if s.assigned_by:
                rec = db.get(User, s.assigned_by)
                if rec:
                    notify(db, rec, f"{owner.name} completed '{s.title}'", f"Overall {label}. Review the evidence before deciding.",
                           "report", f"/interviews/{s.id}/report", email=True)
            audit(db, owner.id, "interview_report_ready", f"{s.id} score={s.overall_score}", target_type="session",
                  target_id=s.id, candidate_id=owner.id)


def main() -> None:
    from ..database import SessionLocal
    from .jobs import Worker

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with SessionLocal() as db:
        rubric.ensure_rubric(db)
    from ..config import settings

    w = Worker()
    w.start(settings.worker_concurrency)
    log.info("Pipeline worker started with %s thread(s)", settings.worker_concurrency)
    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(flag=True))
    try:
        while not stop["flag"]:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    w.stop()


if __name__ == "__main__":
    main()
