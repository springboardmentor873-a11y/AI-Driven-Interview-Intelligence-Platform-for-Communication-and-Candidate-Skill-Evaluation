"""Seed data, retention job, reminders and environment documentation (ledger Q1, Q2, N1, L6)."""
import re
from datetime import timedelta
from pathlib import Path

from app.config import Settings
from app.database import SessionLocal
from app.models import Answer, InterviewSession, InterviewTemplate, Notification, User, utcnow
from app.services import storage


def test_seed_creates_roles_candidates_and_scored_interviews():
    from app.seed import CANDIDATES, run

    out = run()
    assert out["candidates"] == 12 and out["ready"] >= 15
    with SessionLocal() as db:
        roles = {u.role for u in db.query(User).all()}
        assert {"candidate", "recruiter", "admin"} <= roles
        names = [c[0] for c in CANDIDATES]
        seeded = db.query(User).filter(User.name.in_(names)).all()
        assert len(seeded) == 12
        assert db.query(InterviewTemplate).filter(InterviewTemplate.description.like("Fixed questions%")).count() >= 3
        for u in seeded:
            s = db.query(InterviewSession).filter(InterviewSession.user_id == u.id).first()
            assert s.report_status == "ready" and s.overall_score is not None and s.feedback["headline"]
            answers = db.query(Answer).filter(Answer.session_id == s.id).all()
            assert answers and all(a.transcript and a.scores.get("categories") for a in answers)
            assert s.breakdown.get("seeded") is True and "seed_note" not in s.breakdown
        # Uneven on purpose: scores spread across bands rather than three identical tiers
        overall = sorted(round(s.overall_score) for s in db.query(InterviewSession).filter(InterviewSession.overall_score.isnot(None)).all())
        assert len(set(overall)) >= 10


def test_retention_deletes_old_media_but_keeps_scores():
    from app.main import apply_retention

    with SessionLocal() as db:
        a = db.query(Answer).filter(Answer.status == "scored").first()
        key = f"audio/test/retention_{a.id}.wav"
        storage.save(key, b"RIFF0000WAVE", "audio/wav")
        a.audio_path, a.created_at = key, utcnow() - timedelta(days=400)
        db.commit()
        aid = a.id
    apply_retention()
    with SessionLocal() as db:
        a = db.get(Answer, aid)
        assert a.audio_path is None and not storage.exists(key) and a.scores


def test_reminders_are_sent_once():
    from app.main import send_due_reminders

    with SessionLocal() as db:
        u = db.query(User).filter(User.role == "candidate").first()
        s = InterviewSession(user_id=u.id, title="Reminder test", status="scheduled", scheduled_at=utcnow() + timedelta(minutes=10),
                             breakdown={}, feedback={}, integrity={})
        db.add(s)
        db.commit()
        sid = s.id
    assert send_due_reminders() >= 1
    assert send_due_reminders() == 0
    with SessionLocal() as db:
        assert db.query(Notification).filter(Notification.title.like("Reminder: 'Reminder test'%")).count() == 1
        assert db.get(InterviewSession, sid).reminder_sent


def test_env_example_documents_every_setting():
    env = (Path(__file__).resolve().parents[2] / ".env.example").read_text()
    documented = {m.group(1).lower() for m in re.finditer(r"^#?\s*([A-Z][A-Z0-9_]+)=", env, re.M)}
    missing = sorted(k for k in Settings.model_fields if k not in documented)
    assert not missing, f".env.example is missing: {missing}"
