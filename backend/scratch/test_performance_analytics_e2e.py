import os
import sys
import json
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.interview import (
    InterviewSession,
    InterviewAnswer,
    QuestionAnswerEvaluation,
    VocalEmotionAnalysis,
)
from app.models.session import UserSession
from app.core.security import hash_password


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    temp_user_id = None
    session_id = None
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        suffix = uuid.uuid4().hex[:8]
        email = f"analytics_test_{suffix}@example.com"
        pwd = "TestPass123!"
        u = User(
            full_name=f"Analytics Test {suffix}",
            email=email,
            hashed_password=hash_password(pwd),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        temp_user_id = u.id

        login = c.post("/api/v1/auth/login", json={"email": email, "password": pwd})
        h = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 1. Insufficient data check (0 completed interviews)
        r0 = c.get("/api/v1/interviews/analytics/performance-summary", headers=h)
        check("Empty candidate returns 200 with data_complete=False", r0.status_code == 200 and r0.json()["data_complete"] is False, r0.text)

        # 2. Completed session with 4 evaluated answers (NO speech telemetry yet)
        questions = [
            {"id": "q1", "question_text": "Explain list vs tuple in Python and memory allocation.", "category": "Technical", "difficulty": "Beginner", "related_skill": "Python", "expected_answer_points": ["Lists are mutable, tuples are immutable.", "Tuples use less memory."]},
            {"id": "q2", "question_text": "How do React hooks rules prevent bugs?", "category": "Technical", "difficulty": "Intermediate", "related_skill": "React", "expected_answer_points": ["Call hooks at top level.", "Order must stay deterministic."]},
            {"id": "q3", "question_text": "Explain PostgreSQL indexing trade-offs.", "category": "Technical", "difficulty": "Intermediate", "related_skill": "PostgreSQL", "expected_answer_points": ["Speeds up reads.", "Slows down writes."]},
        ]
        sess = InterviewSession(
            user_id=temp_user_id,
            title="Analytics Verification Session",
            role_title="Full Stack Engineer",
            interview_type="Technical",
            difficulty="Intermediate",
            status="completed",
            generated_questions=json.dumps(questions),
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
        session_id = sess.id

        db.add(InterviewAnswer(
            session_id=session_id,
            question_text=questions[0]["question_text"],
            category="Technical",
            transcript="In Python, lists are mutable whereas tuples are immutable. Because tuples are fixed size, they allocate less memory and iterate faster.",
        ))
        db.add(InterviewAnswer(
            session_id=session_id,
            question_text=questions[1]["question_text"],
            category="Technical",
            transcript="You can call React hooks inside a loop or if condition.",
        ))
        # q3 intentionally unanswered
        db.commit()

        ev = c.post(f"/api/v1/interviews/sessions/{session_id}/evaluate-answers", headers=h)
        check("Question-wise evaluation runs cleanly", ev.status_code == 200, ev.text)

        # Check analytics WITHOUT speech telemetry
        r1 = c.get("/api/v1/interviews/analytics/performance-summary", headers=h)
        d1 = r1.json()
        check("Without speech telemetry: data_complete=False & speech_data_available=False", r1.status_code == 200 and d1["data_complete"] is False and d1["confidence"]["speech_data_available"] is False, str(d1.get("confidence")))
        check("Overall counts accurate (3 total, 1 unanswered)", d1["overall"]["total_questions_asked"] == 3 and d1["overall"]["unanswered_questions"] == 1, str(d1["overall"]))
        check("Technical misunderstood concept surfaced (React hook)", len(d1["technical"]["misunderstood_concepts"]) >= 1, str(d1["technical"]))
        check("Communication & Problem-Solving sections populated", d1["communication"]["score"] >= 0 and d1["problem_solving"]["score"] >= 0, str(d1["communication"]))

        # 3. Add consented speech telemetry -> MUST become data_complete=True with exact 30/25/20/15/10 score
        db.add(VocalEmotionAnalysis(
            session_id=session_id,
            analysis_scope="session",
            consent_granted=1,
            speaking_confidence_indicator=80.0,
            vocal_energy_score=76.0,
            speech_variation_score=72.0,
            speaking_consistency_score=84.0,
            silence_ratio=0.18,
            duration_seconds=90.0,
        ))
        db.commit()

        r2 = c.get("/api/v1/interviews/analytics/performance-summary", headers=h)
        d2 = r2.json()
        cs = d2["category_scores"]
        expected = round(
            cs["technical_knowledge"] * 0.30
            + cs["communication_skills"] * 0.25
            + cs["problem_solving"] * 0.20
            + cs["confidence_professionalism"] * 0.15
            + cs["answer_relevance"] * 0.10,
            1,
        )
        check("With consented speech telemetry: data_complete=True", d2["data_complete"] is True and d2["confidence"]["speech_data_available"] is True, str(d2["confidence"]))
        check("Exact 30/25/20/15/10 weighted overall score matches", abs(d2["overall"]["score"] - expected) <= 0.1, f"got={d2['overall']['score']} expected={expected}")

        # 4. Cross-candidate privacy guard
        other_login = c.post("/api/v1/auth/login", json={"email": "candidate@smarthire.ai", "password": "CandidatePass123!"})
        oh = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
        priv = c.get(f"/api/v1/interviews/analytics/performance-summary?candidate_id={temp_user_id}", headers=oh)
        check("Cross-candidate analytics request blocked (403)", priv.status_code == 403, f"got {priv.status_code}")

        print(f"\nFull 5-Pillar Scores: {cs} -> Overall: {d2['overall']['score']}/100 ({d2['overall']['rating']})")

    finally:
        if session_id:
            db.query(VocalEmotionAnalysis).filter(VocalEmotionAnalysis.session_id == session_id).delete(synchronize_session=False)
            db.query(QuestionAnswerEvaluation).filter(QuestionAnswerEvaluation.session_id == session_id).delete(synchronize_session=False)
            db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session_id).delete(synchronize_session=False)
            db.query(InterviewSession).filter(InterviewSession.id == session_id).delete(synchronize_session=False)
        if temp_user_id:
            db.query(UserSession).filter(UserSession.user_id == temp_user_id).delete(synchronize_session=False)
            db.query(User).filter(User.id == temp_user_id).delete(synchronize_session=False)
        db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
