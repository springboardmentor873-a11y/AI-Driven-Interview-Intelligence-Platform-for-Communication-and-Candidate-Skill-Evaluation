import os
import sys
import json
import uuid
from datetime import datetime, timedelta, timezone

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.interview import InterviewSession, QuestionAnswerEvaluation
from app.models.session import UserSession
from app.core.security import hash_password


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    temp_user_id = None
    session_ids = []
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
        email = f"progress_test_{suffix}@example.com"
        pwd = "TestPass123!"
        u = User(
            full_name=f"Progress User {suffix}",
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

        # 0 interviews -> comparison_available=False
        r0 = c.get("/api/v1/interviews/analytics/progress-tracking", headers=h)
        check("0 interviews: comparison_available=False", r0.status_code == 200 and r0.json()["comparison_available"] is False, r0.text)

        base_t = datetime.now(timezone.utc) - timedelta(days=10)
        sessions_spec = [
            # Interview 1: avg = (40 + 40)/2 = 40
            (0, [("Python", 4.0, "Partially Correct", []), ("React", 4.0, "Incorrect", ["React hooks inside loop"])]),
            # Interview 2: avg = (60 + 40)/2 = 50
            (3, [("Python", 6.0, "Partially Correct", []), ("React", 4.0, "Incorrect", ["React hooks inside loop"])]),
            # Interview 3: avg = (85 + 75)/2 = 80
            (6, [("Python", 8.5, "Correct", []), ("React", 7.5, "Correct", [])]),
        ]

        for offset_days, q_specs in sessions_spec:
            s = InterviewSession(
                user_id=temp_user_id,
                title=f"Mock Session +{offset_days}d",
                role_title="Full Stack Engineer",
                interview_type="Technical",
                difficulty="Intermediate",
                status="completed",
                created_at=base_t + timedelta(days=offset_days),
                completed_at=base_t + timedelta(days=offset_days, minutes=20),
            )
            db.add(s)
            db.commit()
            db.refresh(s)
            session_ids.append(s.id)

            for qi, (skill, score10, status_val, mistakes) in enumerate(q_specs):
                db.add(QuestionAnswerEvaluation(
                    session_id=s.id,
                    user_id=temp_user_id,
                    question_index=qi,
                    question_text=f"{skill} question {qi+1}",
                    category="Technical",
                    difficulty="Intermediate",
                    related_skill=skill,
                    candidate_answer="Actual candidate answer text",
                    evaluation_status=status_val,
                    score_out_of_10=score10,
                    criteria_scores=json.dumps({
                        "technical_correctness": score10,
                        "answer_relevance": score10,
                        "conceptual_understanding": score10,
                        "completeness": score10,
                        "explanation_quality": score10,
                        "problem_solving": score10,
                    }),
                    technical_mistakes=json.dumps(mistakes),
                    evaluation_source="deterministic_rubric",
                ))
            db.commit()

        res = c.get("/api/v1/interviews/analytics/progress-tracking", headers=h)
        check("GET /analytics/progress-tracking succeeds (200)", res.status_code == 200, res.text)
        d = res.json()

        check("comparison_available=True with 3 valid sessions", d["comparison_available"] is True and d["valid_interviews_count"] == 3, str(d))
        ov = d["improvements"]["overall"]
        check(
            "Overall score improvement 40 -> 80 (+40 pts, +100.0%)",
            ov["first"] == 40.0 and ov["latest"] == 80.0 and ov["delta_points"] == 40.0 and ov["improvement_percentage"] == 100.0,
            str(ov),
        )
        check("Weak topics improved includes Python & React", len(d["weak_topics_improved"]) == 2, str(d["weak_topics_improved"]))
        check("Repeated mistake detected across 2 sessions", any(m["occurrences"] == 2 for m in d["repeated_mistakes"]), str(d["repeated_mistakes"]))
        check("Repeated incorrect topic detected (React)", any(x["topic"] == "React" and x["incorrect_sessions"] == 2 for x in d["repeated_incorrect_answers"]), str(d["repeated_incorrect_answers"]))

        # Cross-candidate privacy
        other_login = c.post("/api/v1/auth/login", json={"email": "candidate@smarthire.ai", "password": "CandidatePass123!"})
        oh = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
        priv = c.get(f"/api/v1/interviews/analytics/progress-tracking?candidate_id={temp_user_id}", headers=oh)
        check("Cross-candidate progress request blocked (403)", priv.status_code == 403)

    finally:
        if session_ids:
            db.query(QuestionAnswerEvaluation).filter(QuestionAnswerEvaluation.session_id.in_(session_ids)).delete(synchronize_session=False)
            db.query(InterviewSession).filter(InterviewSession.id.in_(session_ids)).delete(synchronize_session=False)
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
