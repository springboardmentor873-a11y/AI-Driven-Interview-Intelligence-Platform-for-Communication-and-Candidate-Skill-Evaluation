import os
import sys
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

# Ensure backend root is on Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole
from app.models.interview import InterviewSession, InterviewAnswer, PracticeQuestion
from app.services.ai_interview_generator import AIInterviewGeneratorService
from app.core.security import create_access_token

client = TestClient(app)

def run_e2e_interview_tests():
    print("=" * 80)
    print("SMARTHIRE AI: COMPLETE END-TO-END AI MOCK INTERVIEW TEST SUITE")
    print("=" * 80)

    init_db()
    db = SessionLocal()

    # -------------------------------------------------------------
    # 1. Candidate Authentication
    # -------------------------------------------------------------
    print("\n--- STEP 1: CANDIDATE LOGIN & AUTHENTICATION ---")
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "candidate@smarthire.ai", "password": "CandidatePass123!"}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    auth_data = login_resp.json()
    token = auth_data["access_token"]
    candidate_id = auth_data["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✓ Candidate logged in successfully: ID={candidate_id}, Email=candidate@smarthire.ai")

    # Edge Case: Invalid Authentication
    invalid_headers = {"Authorization": "Bearer invalid_or_expired_jwt_token_12345"}
    unauth_resp = client.get("/api/v1/interviews/my-history", headers=invalid_headers)
    assert unauth_resp.status_code == 401, f"Expected 401, got {unauth_resp.status_code}"
    print("✓ Edge Case: Invalid candidate authentication rejected with 401 Unauthorized")

    # -------------------------------------------------------------
    # 2. Configuration Validation & Missing Fields
    # -------------------------------------------------------------
    print("\n--- STEP 2: CONFIGURATION VALIDATION & MISSING FIELDS ---")
    # Empty job role
    err_resp = client.post(
        "/api/v1/interviews/generate",
        headers=headers,
        json={"job_role": "", "number_of_questions": 3}
    )
    assert err_resp.status_code in (422, 400), f"Expected validation failure, got {err_resp.status_code}"
    print("✓ Edge Case: Missing / empty job_role rejected by validation")

    # Invalid question count (e.g. 0 or negative)
    err_resp2 = client.post(
        "/api/v1/interviews/generate",
        headers=headers,
        json={"job_role": "Backend Developer", "number_of_questions": 0}
    )
    assert err_resp2.status_code in (422, 400)
    print("✓ Edge Case: Invalid question count rejected by validation")

    # -------------------------------------------------------------
    # 3. AI Service Failure & Fallback Resilience
    # -------------------------------------------------------------
    print("\n--- STEP 3: AI SERVICE FAILURE SIMULATION & FALLBACK ---")
    with patch.object(AIInterviewGeneratorService, "generate_interview", side_effect=RuntimeError("AI Provider Outage Simulation")):
        fallback_resp = client.post(
            "/api/v1/interviews/generate",
            headers=headers,
            json={
                "job_role": "DevOps Engineer",
                "required_skills": ["Kubernetes", "Terraform"],
                "number_of_questions": 3,
                "duration_minutes": 20
            }
        )
        assert fallback_resp.status_code == 201, f"Expected fallback 201, got {fallback_resp.status_code}: {fallback_resp.text}"
        fb_data = fallback_resp.json()
        assert len(fb_data["questions"]) > 0, "Fallback questions must be populated"
        assert fb_data["ai_provider"] == "curated_fallback_bank"
        print(f"✓ AI service failure handled gracefully: Switched to curated question bank ({len(fb_data['questions'])} questions returned)")

    # -------------------------------------------------------------
    # 4. Backend Receives Request, AI Generates Questions, Session Created
    # -------------------------------------------------------------
    print("\n--- STEP 4: INTERVIEW GENERATION & SESSION CREATION ---")
    gen_payload = {
        "job_role": "Senior Full Stack Engineer",
        "required_skills": ["FastAPI", "React", "PostgreSQL", "Docker", "Redis"],
        "interview_type": "mixed",
        "difficulty": "Senior",
        "number_of_questions": 4,
        "duration_minutes": 30
    }
    gen_resp = client.post("/api/v1/interviews/generate", headers=headers, json=gen_payload)
    assert gen_resp.status_code == 201, f"Generation failed: {gen_resp.text}"
    gen_data = gen_resp.json()
    session_id = gen_data["session_id"]
    questions = gen_data["questions"]
    assert len(questions) == 4, f"Expected 4 questions, got {len(questions)}"
    print(f"✓ Interview session created: ID={session_id}")
    print(f"✓ AI Engine generated {len(questions)} role-specific questions:")
    for idx, q in enumerate(questions):
        print(f"   [{idx + 1}] ({q['category']}) {q['question_text'][:75]}...")

    # Verify session in DB
    db_session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    assert db_session is not None, "Session must exist in database"
    assert db_session.user_id == candidate_id, "Session user_id must match authenticated candidate"
    assert db_session.role_title == "Senior Full Stack Engineer"
    print(f"✓ Database verification: Session record found with status='{db_session.status}', user_id={db_session.user_id}")

    # -------------------------------------------------------------
    # 5. Opening Interview Room & Initial State Retrieval
    # -------------------------------------------------------------
    print("\n--- STEP 5: INTERVIEW ROOM STATE RETRIEVAL ---")
    state_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers)
    assert state_resp.status_code == 200
    state = state_resp.json()
    assert state["status"] == "in_progress", f"Expected in_progress status, got {state['status']}"
    assert state["current_question_index"] == 0
    assert len(state["submitted_answers"]) == 0
    first_q = state["questions"][0]
    print(f"✓ Room opened successfully. First question: \"{first_q['question_text'][:80]}...\"")

    # Edge Case: Invalid Session ID
    fake_id = str(uuid.uuid4())
    not_found_resp = client.get(f"/api/v1/interviews/sessions/{fake_id}", headers=headers)
    assert not_found_resp.status_code == 404
    print(f"✓ Edge Case: Non-existent session ID ({fake_id}) returned 404 Not Found")

    # Edge Case: Empty Generated Questions Fallback
    empty_q_session = InterviewSession(
        user_id=candidate_id,
        role_title="Data Scientist",
        difficulty="Medium",
        status="generated",
        generated_questions="[]"
    )
    db.add(empty_q_session)
    db.commit()
    db.refresh(empty_q_session)

    empty_state_res = client.get(f"/api/v1/interviews/sessions/{empty_q_session.id}", headers=headers)
    assert empty_state_res.status_code == 200
    empty_state_data = empty_state_res.json()
    assert len(empty_state_data["questions"]) > 0, "Fallback questions must be retrieved when generated_questions is empty"
    print(f"✓ Edge Case: Empty generated questions handled: restored {len(empty_state_data['questions'])} fallback questions")

    # Edge Case: Unauthorized candidate attempting to access another candidate's session
    other_candidate = db.query(User).filter(User.id != candidate_id, User.role == UserRole.CANDIDATE.value).first()
    if other_candidate:
        other_tok = create_access_token(subject=str(other_candidate.id), role=other_candidate.role)
        other_headers = {"Authorization": f"Bearer {other_tok}"}
        forbidden_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=other_headers)
        assert forbidden_resp.status_code == 403, f"Expected 403, got {forbidden_resp.status_code}"
        print("✓ Edge Case: Cross-candidate session access correctly blocked with 403 Forbidden")

    # -------------------------------------------------------------
    # 6. Answer Submission, Persistence & Progress Tracking
    # -------------------------------------------------------------
    print("\n--- STEP 6: ANSWER SUBMISSION & DATABASE PERSISTENCE ---")
    # Submit Answer 1
    q1 = questions[0]
    ans1_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": "In our enterprise platform, I designed an asynchronous background event queue with Redis and FastAPI to decouple high-load ingestion from relational writes, reducing p99 latency by 60%.",
            "duration_seconds": 38
        }
    )
    assert ans1_resp.status_code == 200, f"Submit answer failed: {ans1_resp.text}"
    ans1_data = ans1_resp.json()
    assert ans1_data["score"] > 0
    print(f"✓ Question 1 Answer submitted. Score: {ans1_data['score']}/100, WPM: {ans1_data['wpm']}")

    # Verify DB persistence of Answer 1
    db.expire_all()
    db_ans1 = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == session_id,
        InterviewAnswer.question_text == q1["question_text"]
    ).first()
    assert db_ans1 is not None, "Answer 1 must be saved in database"
    assert "asynchronous background event queue" in db_ans1.transcript
    print(f"✓ Database verification: Answer 1 saved in InterviewAnswer table (ID={db_ans1.id})")

    # -------------------------------------------------------------
    # 7. Duplicate Answer Submission Protection
    # -------------------------------------------------------------
    print("\n--- STEP 7: DUPLICATE ANSWER SUBMISSION PROTECTION ---")
    ans1_duplicate = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": "Updated Answer 1: In our enterprise platform, I designed an asynchronous background event queue with Redis and FastAPI.",
            "duration_seconds": 30
        }
    )
    assert ans1_duplicate.status_code == 200
    # Confirm no duplicate row created in DB
    db.expire_all()
    ans_count = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session_id).count()
    assert ans_count == 1, f"Expected exactly 1 answer row, found {ans_count} (duplicate row was created!)"
    updated_ans = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session_id).first()
    assert "Updated Answer 1" in updated_ans.transcript
    print(f"✓ Duplicate submission handled cleanly: in-place update performed, total rows={ans_count}")

    # -------------------------------------------------------------
    # 8. Next Question & Progress Update
    # -------------------------------------------------------------
    print("\n--- STEP 8: ADVANCING QUESTIONS & PROGRESS UPDATES ---")
    state_after_q1 = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers).json()
    assert state_after_q1["current_question_index"] == 1, f"Expected index 1, got {state_after_q1['current_question_index']}"
    assert len(state_after_q1["submitted_answers"]) == 1
    print(f"✓ Progress verified: Moved to Question 2 (Index=1), 1/{len(questions)} answered (25%)")

    # Submit Answer 2
    q2 = questions[1]
    ans2_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q2["id"],
            "question_text": q2["question_text"],
            "category": q2["category"],
            "transcript": "For database consistency and distributed state, we implemented two-phase commits with idempotency keys to ensure transaction integrity across microservices.",
            "duration_seconds": 45
        }
    )
    assert ans2_resp.status_code == 200
    print(f"✓ Question 2 Answer submitted. Score: {ans2_resp.json()['score']}/100")

    # -------------------------------------------------------------
    # 9. Page Refresh Resilience During Active Interview
    # -------------------------------------------------------------
    print("\n--- STEP 9: PAGE REFRESH RESILIENCE ---")
    refresh_state = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers).json()
    assert refresh_state["current_question_index"] == 2
    assert len(refresh_state["submitted_answers"]) == 2
    assert refresh_state["status"] == "in_progress"
    print("✓ Page refresh simulation verified: resumes at Question 3 (Index=2), saved answers preserved")

    # -------------------------------------------------------------
    # 10. Early Completion Option (Before All Questions Answered)
    # -------------------------------------------------------------
    print("\n--- STEP 10: EARLY COMPLETION (FINISH INTERVIEW BEFORE ALL QUESTIONS) ---")
    finish_resp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers)
    assert finish_resp.status_code == 200, f"Complete failed: {finish_resp.text}"
    report_data = finish_resp.json()
    assert report_data["status"] == "completed"
    assert report_data["overall_score"] > 0
    print(f"✓ Early interview completion allowed: Status=completed, Score={report_data['overall_score']}%, Evaluated={len(report_data['questions_evaluated'])} questions")

    # Verify session status in DB
    db.expire_all()
    finished_db_session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    assert finished_db_session.status == "completed"
    assert finished_db_session.completed_at is not None
    print(f"✓ Database verified: session status='{finished_db_session.status}', completed_at={finished_db_session.completed_at}")

    # -------------------------------------------------------------
    # 11. Protection: Cannot Submit to Completed Session
    # -------------------------------------------------------------
    print("\n--- STEP 11: POST-COMPLETION MUTATION PROTECTION ---")
    post_finish_ans = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": questions[2]["id"],
            "question_text": questions[2]["question_text"],
            "category": questions[2]["category"],
            "transcript": "Attempting to submit answer after interview is already finalized.",
            "duration_seconds": 15
        }
    )
    assert post_finish_ans.status_code == 400, f"Expected 400 Bad Request, got {post_finish_ans.status_code}"
    print(f"✓ Post-completion answer attempt blocked: HTTP 400 ({post_finish_ans.json()['detail']})")

    # -------------------------------------------------------------
    # 12. Full Workflow with 100% Questions Answered
    # -------------------------------------------------------------
    print("\n--- STEP 12: FULL WORKFLOW (ALL QUESTIONS ANSWERED) ---")
    full_gen = client.post(
        "/api/v1/interviews/generate",
        headers=headers,
        json={
            "job_role": "Python Backend Engineer",
            "required_skills": ["Python", "FastAPI"],
            "interview_type": "technical",
            "difficulty": "Medium",
            "number_of_questions": 3,
            "duration_minutes": 20
        }
    ).json()
    full_session_id = full_gen["session_id"]
    full_questions = full_gen["questions"]

    for i, q in enumerate(full_questions):
        ans_res = client.post(
            f"/api/v1/interviews/sessions/{full_session_id}/submit-answer",
            headers=headers,
            json={
                "question_id": q["id"],
                "question_text": q["question_text"],
                "category": q["category"],
                "transcript": f"This is comprehensive answer {i+1} describing technical implementation, STAR structure, and measurable outcomes.",
                "duration_seconds": 35
            }
        )
        assert ans_res.status_code == 200

    full_complete = client.post(f"/api/v1/interviews/sessions/{full_session_id}/complete", headers=headers).json()
    assert full_complete["status"] == "completed"
    assert len(full_complete["questions_evaluated"]) == 3
    print(f"✓ Full session completed with 3/3 questions evaluated. Overall Score: {full_complete['overall_score']}%")

    # -------------------------------------------------------------
    # 13. Assessment Report API Verification
    # -------------------------------------------------------------
    print("\n--- STEP 13: ASSESSMENT REPORT RETRIEVAL ---")
    report_res = client.get(f"/api/v1/interviews/sessions/{full_session_id}/report", headers=headers)
    assert report_res.status_code == 200
    full_report = report_res.json()
    assert "metrics" in full_report
    assert "strengths" in full_report
    assert "improvements" in full_report
    print("✓ Full assessment report retrieved successfully with metrics, strengths, and improvements")

    # -------------------------------------------------------------
    # 14. Candidate History API Verification
    # -------------------------------------------------------------
    print("\n--- STEP 14: CANDIDATE HISTORY REFLECTION ---")
    history_res = client.get("/api/v1/interviews/my-history", headers=headers)
    assert history_res.status_code == 200
    history = history_res.json()
    matching = [s for s in history if s.get("session_id") == full_session_id or s.get("id") == full_session_id]
    assert len(matching) == 1, "Completed session must appear in candidate history"
    assert matching[0]["status"] == "completed"
    print(f"✓ Candidate history confirmed: session {full_session_id} is recorded as 'completed'")

    print("\n" + "=" * 80)
    print("ALL 14 WORKFLOW & EDGE CASE TESTS PASSED SUCCESSFULLY (100% GREEN)!")
    print("=" * 80)

if __name__ == "__main__":
    run_e2e_interview_tests()
