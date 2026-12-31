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
from app.models.session import UserSession
from app.models.interview import (
    InterviewSession,
    InterviewAnswer,
    QuestionAnswerEvaluation,
    FillerWordAnalysis,
    InterviewEvaluation,
)
from app.models.notification import Notification
from app.core.security import hash_password


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    temp_user_ids = []
    session_ids = []
    passed = []
    failed = []

    def check(step: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {step}")
            passed.append(step)
        else:
            print(f"[FAIL] {step} -- {detail}")
            failed.append((step, detail))

    try:
        suf = uuid.uuid4().hex[:8]
        pwd = "PipelinePass123!"
        user_a = User(
            full_name=f"Pipeline CandA {suf}",
            email=f"pipe_a_{suf}@example.com",
            hashed_password=hash_password(pwd),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        user_b = User(
            full_name=f"Pipeline CandB {suf}",
            email=f"pipe_b_{suf}@example.com",
            hashed_password=hash_password(pwd),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add_all([user_a, user_b])
        db.commit()
        db.refresh(user_a)
        db.refresh(user_b)
        temp_user_ids.extend([user_a.id, user_b.id])

        ha = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': user_a.email, 'password': pwd}).json()['access_token']}"}
        hb = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': user_b.email, 'password': pwd}).json()['access_token']}"}

        # 1 & 2. Generate Interview 1 -> verify questions stored
        g1 = c.post("/api/v1/interviews/generate", headers=ha, json={
            "job_role": "Backend Engineer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "difficulty": "Beginner",
            "interview_type": "Technical",
            "number_of_questions": 3,
            "duration_minutes": 20,
        })
        check("1. Generate Interview 1 (201)", g1.status_code == 201, g1.text)
        s1_id = g1.json()["session_id"]
        q1_list = g1.json()["questions"]
        session_ids.append(s1_id)

        db.expire_all()
        db_s1 = db.query(InterviewSession).filter(InterviewSession.id == s1_id).first()
        check("2. All 3 generated questions stored in DB", bool(db_s1 and len(json.loads(db_s1.generated_questions or "[]")) == 3))

        # 3. Submit actual answers for Q1 & Q2 (leave Q3 unanswered)
        for idx in (0, 1):
            sub = c.post(f"/api/v1/interviews/sessions/{s1_id}/submit-answer", headers=ha, json={
                "question_text": q1_list[idx]["question_text"],
                "category": q1_list[idx]["category"],
                "transcript": "It is a basic concept used in backend systems.",
                "duration_seconds": 30,
            })
            check(f"3. Submit Answer {idx+1} for Interview 1", sub.status_code in (200, 201), sub.text)

        ans_count = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == s1_id).count()
        check("3b. Actual candidate answers persisted in DB (2 saved)", ans_count == 2, f"count={ans_count}")

        # 4. Complete Interview 1 -> MUST AUTO-EVALUATE without manual /evaluate-answers call!
        comp1 = c.post(f"/api/v1/interviews/sessions/{s1_id}/complete", headers=ha)
        check("4. Complete Interview 1 (200)", comp1.status_code == 200, comp1.text)

        qeval_rows_1 = db.query(QuestionAnswerEvaluation).filter(QuestionAnswerEvaluation.session_id == s1_id).all()
        check("4b. AUTO-EVALUATION persisted all 3 questions on /complete", len(qeval_rows_1) == 3, f"count={len(qeval_rows_1)}")
        unanswered_1 = [r for r in qeval_rows_1 if r.evaluation_status == "Unanswered"]
        check("4c. Skipped Q3 marked Unanswered (0.0/10)", len(unanswered_1) == 1 and unanswered_1[0].score_out_of_10 == 0.0, str([(r.evaluation_status, r.score_out_of_10) for r in qeval_rows_1]))

        # 5 & 6. Performance Analytics & feedback
        pa1 = c.get("/api/v1/interviews/analytics/performance-summary", headers=ha)
        check("5. Performance summary returns 200 with real overall score", pa1.status_code == 200 and pa1.json()["overview"]["total_completed_interviews"] == 1, pa1.text)
        check("6. Personalized recommendations generated", len(pa1.json().get("recommendations", [])) >= 1)

        # 7 & 8. Dashboard HTML + persistence across refresh
        html_res = c.get("/analytics")
        pa1_refresh = c.get("/api/v1/interviews/analytics/performance-summary", headers=ha)
        check("7. Analytics dashboard page serves 200", html_res.status_code == 200)
        check("8. Analytics persists identically after refresh", pa1_refresh.json()["overall"]["score"] == pa1.json()["overall"]["score"])

        # 9. Complete Interview 2 with stronger answers -> verify Progress Tracking!
        g2 = c.post("/api/v1/interviews/generate", headers=ha, json={
            "job_role": "Backend Engineer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "difficulty": "Beginner",
            "interview_type": "Technical",
            "number_of_questions": 3,
            "duration_minutes": 20,
        })
        s2_id = g2.json()["session_id"]
        q2_list = g2.json()["questions"]
        session_ids.append(s2_id)

        for idx, q in enumerate(q2_list):
            c.post(f"/api/v1/interviews/sessions/{s2_id}/submit-answer", headers=ha, json={
                "question_text": q["question_text"],
                "category": q["category"],
                "transcript": (
                    f"First, regarding {q['question_text'][:50]}, I carefully evaluate technical trade-offs and design "
                    "for maintainability. Because production systems need reliability, Python lists are mutable while tuples "
                    "are immutable and use less memory. In FastAPI, Pydantic validates requests using type hints and Depends "
                    "yields/closes SQLAlchemy database sessions cleanly to avoid connection leaks. In PostgreSQL, B-Tree "
                    "indexes speed up reads, though too many indexes slow down INSERT/UPDATE writes and add storage overhead. "
                    "Therefore, I always measure query plans with EXPLAIN ANALYZE before adding indexes."
                ),
                "duration_seconds": 55,
            })

        comp2 = c.post(f"/api/v1/interviews/sessions/{s2_id}/complete", headers=ha)
        check("9. Complete Interview 2 (200)", comp2.status_code == 200, comp2.text)

        prog = c.get("/api/v1/interviews/analytics/progress-tracking", headers=ha)
        pd = prog.json()
        check(
            "9b. Progress tracking compares Interview 1 vs Interview 2 with positive improvement",
            prog.status_code == 200
            and pd["comparison_available"] is True
            and pd["valid_interviews_count"] == 2
            and pd["improvements"]["overall"]["delta_points"] > 0,
            str(pd.get("improvements")),
        )

        # 10. Cross-candidate isolation (Candidate B -> Candidate A)
        check("10a. Candidate B blocked from A's performance-summary (403)", c.get(f"/api/v1/interviews/analytics/performance-summary?candidate_id={user_a.id}", headers=hb).status_code == 403)
        check("10b. Candidate B blocked from A's progress-tracking (403)", c.get(f"/api/v1/interviews/analytics/progress-tracking?candidate_id={user_a.id}", headers=hb).status_code == 403)
        check("10c. Candidate B blocked from A's question-evaluations (403)", c.get(f"/api/v1/interviews/sessions/{s1_id}/question-evaluations", headers=hb).status_code == 403)

        ov_imp = pd["improvements"]["overall"]
        print(f"\nProgress Result: Interview 1 ({ov_imp['first']}) -> Interview 2 ({ov_imp['latest']}) | Delta: +{ov_imp['delta_points']} pts (+{ov_imp['improvement_percentage']}%)")

    finally:
        if session_ids:
            db.query(QuestionAnswerEvaluation).filter(QuestionAnswerEvaluation.session_id.in_(session_ids)).delete(synchronize_session=False)
            db.query(FillerWordAnalysis).filter(FillerWordAnalysis.session_id.in_(session_ids)).delete(synchronize_session=False)
            db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id.in_(session_ids)).delete(synchronize_session=False)
            db.query(InterviewAnswer).filter(InterviewAnswer.session_id.in_(session_ids)).delete(synchronize_session=False)
            db.query(InterviewSession).filter(InterviewSession.id.in_(session_ids)).delete(synchronize_session=False)
        if temp_user_ids:
            db.query(Notification).filter(Notification.user_id.in_(temp_user_ids)).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(temp_user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(temp_user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
