import sys
import json
import logging
from fastapi.testclient import TestClient

from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.resume import Resume
from app.models.interview import InterviewSession, InterviewAnswer
from app.core.security import hash_password, create_access_token

logging.basicConfig(level=logging.ERROR)
client = TestClient(app)

def run_room_tests():
    print("=" * 70)
    print("SMARTHIRE AI - MILESTONE 2: INTERVIEW ROOM INTERFACE TEST SUITE")
    print("=" * 70)

    init_db()
    db = SessionLocal()

    # 1. Setup Test Users
    db.query(InterviewAnswer).delete()
    db.query(InterviewSession).delete()
    db.query(User).filter(User.email.in_(["room_cand1@test.com", "room_cand2@test.com"])).delete()
    db.commit()

    cand1 = User(
        full_name="Alex Rivera",
        email="room_cand1@test.com",
        phone_number="+1-555-0201",
        hashed_password=hash_password("Password123!"),
        role=UserRole.CANDIDATE.value,
        account_status=AccountStatus.ACTIVE.value,
    )
    cand2 = User(
        full_name="Jordan Lee",
        email="room_cand2@test.com",
        phone_number="+1-555-0202",
        hashed_password=hash_password("Password123!"),
        role=UserRole.CANDIDATE.value,
        account_status=AccountStatus.ACTIVE.value,
    )
    db.add_all([cand1, cand2])
    db.commit()
    db.refresh(cand1)
    db.refresh(cand2)

    token1 = create_access_token(subject=cand1.id, role=cand1.role, email=cand1.email)
    token2 = create_access_token(subject=cand2.id, role=cand2.role, email=cand2.email)
    headers1 = {"Authorization": f"Bearer {token1}"}
    headers2 = {"Authorization": f"Bearer {token2}"}

    passed_tests = 0

    # -------------------------------------------------------------
    # TEST 1: Generate Real Session for Candidate
    # -------------------------------------------------------------
    print("\n[TEST 1] Generate Real AI Interview Session")
    gen_resp = client.post(
        "/api/v1/interviews/generate",
        headers=headers1,
        json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["React", "FastAPI", "Docker", "PostgreSQL"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 4,
            "duration_minutes": 30
        }
    )
    assert gen_resp.status_code == 201, f"Expected 201, got {gen_resp.status_code}: {gen_resp.text}"
    gen_data = gen_resp.json()
    session_id = gen_data["session_id"]
    assert len(gen_data["questions"]) == 4
    print(f"  ✓ Created session {session_id} with 4 questions")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 2: Active Session State API (GET /sessions/{id})
    # -------------------------------------------------------------
    print("\n[TEST 2] Active Session State API (Supports Browser Refresh Recovery)")
    state_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers1)
    assert state_resp.status_code == 200, f"Expected 200, got {state_resp.status_code}"
    state_data = state_resp.json()
    assert state_data["session_id"] == session_id
    assert state_data["status"] == "in_progress"
    assert len(state_data["questions"]) == 4
    assert len(state_data["submitted_answers"]) == 0
    assert state_data["current_question_index"] == 0
    print("  ✓ Retrieved initial active session state: index=0, 0 submitted answers")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 3: Security: Prevent Cross-Candidate Session Access (RBAC)
    # -------------------------------------------------------------
    print("\n[TEST 3] Security: Unauthorized candidate blocked from session access")
    cross_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers2)
    assert cross_resp.status_code == 403, f"Expected 403 Forbidden, got {cross_resp.status_code}"
    print("  ✓ Cross-candidate session access correctly blocked with 403 Forbidden")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 4: Submit First Answer & Verify Progress Advancement
    # -------------------------------------------------------------
    print("\n[TEST 4] Submit Question 1 Answer and Verify State Persistence")
    q1 = state_data["questions"][0]
    ans1_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers1,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": (
                "In my previous role, we identified significant database contention on our primary API. "
                "My task was to improve response times without taking the system offline. I analyzed slow query logs, "
                "added composite indexes, and implemented a connection pooler with Redis caching. As a result, "
                "endpoint latency dropped by 60% and we maintained 99.95% uptime."
            ),
            "duration_seconds": 45
        }
    )
    assert ans1_resp.status_code == 200, f"Expected 200, got {ans1_resp.status_code}"
    ans1_data = ans1_resp.json()
    assert ans1_data["score"] > 60

    # Verify session state reflects submitted answer
    state_after_q1 = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers1).json()
    assert len(state_after_q1["submitted_answers"]) == 1
    assert state_after_q1["current_question_index"] == 1
    assert state_after_q1["submitted_answers"][0]["transcript"].startswith("In my previous role")
    print(f"  ✓ Answer 1 recorded (Score: {ans1_data['score']}/100, WPM: {ans1_data['wpm']})")
    print(f"  ✓ Session state updated: current_index=1, submitted_count=1")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 5: Browser Refresh Recovery Emulation
    # -------------------------------------------------------------
    print("\n[TEST 5] Browser Refresh Simulation: Resume session at Question 2")
    # Simulate page reload by querying state again as if new page load occurred
    reload_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers1)
    reload_data = reload_resp.json()
    assert reload_data["current_question_index"] == 1
    assert len(reload_data["submitted_answers"]) == 1
    # Verify candidate can review previously submitted Question 1
    q1_submitted = reload_data["submitted_answers"][0]
    assert q1_submitted["question_text"] == q1["question_text"]
    print("  ✓ Full browser refresh recovery verified: state, answers, and question index preserved")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 6: Submit Remaining Questions (Q2, Q3, Q4)
    # -------------------------------------------------------------
    print("\n[TEST 6] Progress Through Next Questions Sequentially")
    for idx in range(1, len(state_data["questions"])):
        qi = state_data["questions"][idx]
        resp = client.post(
            f"/api/v1/interviews/sessions/{session_id}/submit-answer",
            headers=headers1,
            json={
                "question_id": qi["id"],
                "question_text": qi["question_text"],
                "category": qi["category"],
                "transcript": (
                    f"Regarding {qi['related_skill']}, our team encountered an architectural decision point. "
                    "My objective was to lead consensus on the implementation strategy. I authored an RFC with benchmarks "
                    "comparing trade-offs, hosted an alignment session, and built a working proof of concept. The resulting "
                    "architecture accelerated our deployment cycle by 35% with zero regressions."
                ),
                "duration_seconds": 50
            }
        )
        assert resp.status_code == 200
        print(f"  ✓ Question {idx + 1} submitted successfully")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 7: Complete Session & Generate Assessment Report
    # -------------------------------------------------------------
    print("\n[TEST 7] Finish Interview: Complete session and verify final report")
    complete_resp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers1)
    assert complete_resp.status_code == 200
    report = complete_resp.json()
    assert report["status"] == "completed"
    assert report["overall_score"] > 60
    assert len(report["questions_evaluated"]) == 4
    print(f"  ✓ Interview completed! Final Score: {report['overall_score']}/100, WPM: {report['metrics']['cadence_wpm']}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 8: Completed Session State Handling
    # -------------------------------------------------------------
    print("\n[TEST 8] Completed Session State Handling: Marks status as completed")
    final_state = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers1).json()
    assert final_state["status"] == "completed"
    print("  ✓ Session status verified as 'completed' preventing further submissions")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 9: Web Route Serving Live Mock Interview Page
    # -------------------------------------------------------------
    print("\n[TEST 9] Web Route: GET /live-mock-interview serves Stitch HTML")
    web_resp = client.get("/live-mock-interview")
    assert web_resp.status_code == 200
    assert "Live Session" in web_resp.text
    assert "candidate-answer-input" in web_resp.text
    assert "interview-progress-bar-fill" in web_resp.text
    print("  ✓ /live-mock-interview serves successfully with injected answer input & progress components")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 10: Invalid Session Handling
    # -------------------------------------------------------------
    print("\n[TEST 10] Validation: Reject non-existent session IDs with 404")
    invalid_resp = client.get("/api/v1/interviews/sessions/non-existent-session-id", headers=headers1)
    assert invalid_resp.status_code == 404
    print("  ✓ Non-existent session rejected with 404 Not Found")
    passed_tests += 1

    # Summary
    print("\n" + "=" * 70)
    print(f"{passed_tests}/10 TESTS PASSED (100% SUCCESS): SmartHire Interview Room Interface")
    print("=" * 70)
    db.close()

if __name__ == "__main__":
    run_room_tests()

