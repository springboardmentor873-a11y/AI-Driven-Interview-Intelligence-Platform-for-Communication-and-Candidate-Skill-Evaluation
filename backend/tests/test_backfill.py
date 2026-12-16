"""Backfill of interviews scored before evidence receipts."""
from app.database import SessionLocal
from app.models import Answer, InterviewSession, Question, User
from app.pipeline import backfill
from app.pipeline import jobs as jobq
from app.security import hash_password


def _old_session(db, transcript):
    u = User(email=f"legacy{abs(hash(transcript)) % 99999}@example.com", name="Legacy Person", role="candidate",
             hashed_password=hash_password("Secret123"))
    db.add(u)
    db.flush()
    s = InterviewSession(user_id=u.id, title="Old interview", interview_type="technical", domain="general", difficulty="medium",
                         status="completed", report_status="ready")
    db.add(s)
    db.flush()
    q = Question(session_id=s.id, order=0, text="Explain caching.", category="technical", expected_keywords=["cache"], ideal_answer="x")
    db.add(q)
    db.flush()
    # old format: transcript and a flat score dict, no word timings, no parameter evidence
    a = Answer(question_id=q.id, session_id=s.id, status="scored", transcript=transcript, duration_sec=40,
               scores={"overall": 70, "communication": 72}, words=[])
    db.add(a)
    db.commit()
    return s, a


def test_backfill_rebuilds_old_answers_with_evidence_and_marks_unrecoverable_ones_legacy(client):
    with SessionLocal() as db:
        s1, a1 = _old_session(db, "I would add a cache in front of the database because reads dominate, then measure the hit rate "
                                  "and set an expiry so stale data does not linger. As a result latency dropped by half.")
        _s2, a2 = _old_session(db, "")
        assert backfill.needs_backfill(a1) and backfill.needs_backfill(a2)
        counts = backfill.run(db)
        assert counts["requeued"] >= 1 and counts["legacy"] >= 1
        jobq.drain_for_tests(db)
        db.refresh(a1)
        db.refresh(a2)
        assert a1.words and a1.status == "scored"
        params = {k: p for c in a1.scores["categories"].values() for k, p in c["parameters"].items()}
        assert params["technical_accuracy"]["evidence"], "rebuilt answers cite evidence"
        assert a2.scores.get("legacy") is True
        assert not backfill.needs_backfill(a1) and not backfill.needs_backfill(a2)
        assert db.get(InterviewSession, s1.id).report_status == "ready"
