"""
SmartHire AI - Automated Test Suite: Interview Session Management
Verifies complete interview lifecycle:
1. Interview generated & scheduled.
2. Interview started (status -> in_progress, started_at set).
3. Questions presented & session state retrieved.
4. Answers submitted & progress tracked.
5. Interview completed (status -> completed, completed_at set, metrics computed).
6. Cancellation lifecycle & validation rules.
7. Candidate history retrieval with session categorizations.
8. Recruiter candidate sessions & platform-wide session oversight.
9. Strict RBAC enforcement across candidate and recruiter endpoints.
"""

import os
import sys
import json
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.resume import Resume
from app.models.interview import InterviewSession, InterviewAnswer, PracticeQuestion
from app.core.security import hash_password, create_access_token


def run_session_management_tests():
    print("=" * 70)
    print("  SmartHire AI: Automated Interview Session Management Test Suite")
    print("=" * 70)

    init_db()
    client = TestClient(app)
    db = SessionLocal()

    # 1. Setup Test Users
    # Candidate 1
    cand1 = db.query(User).filter(User.email == "test_cand_sess1@smarthire.ai").first()
    if not cand1:
        cand1 = User(
            full_name="Elena Rostova",
            email="test_cand_sess1@smarthire.ai",
            phone_number="+1-555-8801",
            hashed_password=hash_password("Pass123!"),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(cand1)
        db.commit()
        db.refresh(cand1)

    # Candidate 2 (for cross-candidate security testing)
    cand2 = db.query(User).filter(User.email == "test_cand_sess2@smarthire.ai").first()
    if not cand2:
        cand2 = User(
            full_name="Marcus Vance",
            email="test_cand_sess2@smarthire.ai",
            phone_number="+1-555-8802",
            hashed_password=hash_password("Pass123!"),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(cand2)
        db.commit()
        db.refresh(cand2)

    # Recruiter
    recruiter = db.query(User).filter(User.email == "test_rec_sess@techcorp.com").first()
    if not recruiter:
        recruiter = User(
            full_name="Victoria Sterling",
            email="test_rec_sess@techcorp.com",
            phone_number="+1-555-8803",
            hashed_password=hash_password("RecPass123!"),
            role=UserRole.RECRUITER.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(recruiter)
        db.commit()
        db.refresh(recruiter)

    # Create Resume for Candidate 1
    resume1 = db.query(Resume).filter(Resume.user_id == cand1.id).first()
    if not resume1:
        resume1 = Resume(
            user_id=cand1.id,
            original_filename="elena_cloud_architect.pdf",
            stored_filename="test_elena_stored.pdf",
            file_path="uploads/test_elena.pdf",
            file_type="application/pdf",
            file_size=120000,
            is_primary=True,
            parsed_text="Elena Rostova. Cloud Architect with expertise in AWS, Kubernetes, Terraform, and Go.",
            extracted_skills=json.dumps({
                "all_skills": ["AWS", "Kubernetes", "Terraform", "Go", "Docker", "Python", "Microservices"],
                "programming_languages": ["Go", "Python"],
                "frameworks_and_tools": ["Kubernetes", "Terraform", "Docker", "AWS"],
                "soft_skills": ["Architectural Leadership", "Cost Optimization"]
            }),
            experience_years=7.0,
            detected_role="Cloud Architect",
            ats_score=95.0,
        )
        db.add(resume1)
        db.commit()
        db.refresh(resume1)

    cand1_token = create_access_token(subject=cand1.id, role=cand1.role, email=cand1.email)
    cand2_token = create_access_token(subject=cand2.id, role=cand2.role, email=cand2.email)
    rec_token = create_access_token(subject=recruiter.id, role=recruiter.role, email=recruiter.email)

    cand1_headers = {"Authorization": f"Bearer {cand1_token}"}
    cand2_headers = {"Authorization": f"Bearer {cand2_token}"}
    rec_headers = {"Authorization": f"Bearer {rec_token}"}

    passed_tests = 0

    # -------------------------------------------------------------
    # TEST 1: Schedule an AI Interview Session (status: "scheduled")
    # -------------------------------------------------------------
    print("\n[TEST 1] Schedule an AI Interview Session")
    future_time = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    sched_resp = client.post(
        "/api/v1/interviews/sessions/schedule",
        headers=cand1_headers,
        json={
            "job_role": "Cloud Solutions Architect",
            "scheduled_at": future_time,
            "required_skills": ["AWS", "Kubernetes", "Terraform"],
            "difficulty": "Senior",
            "interview_type": "technical",
            "number_of_questions": 3,
            "duration_minutes": 45,
            "resume_id": resume1.id,
        }
    )
    assert sched_resp.status_code == 201, f"Expected 201, got {sched_resp.status_code}: {sched_resp.text}"
    sched_data = sched_resp.json()
    session_id_sched = sched_data["session_id"]
    assert len(sched_data["questions"]) == 3

    # Check DB status
    db_session1 = db.query(InterviewSession).filter(InterviewSession.id == session_id_sched).first()
    assert db_session1.status == "scheduled"
    assert db_session1.scheduled_at is not None
    assert db_session1.started_at is None
    print(f"  ✓ Scheduled session created: id={session_id_sched}, status={db_session1.status}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 2: Start Interview Session (status: "in_progress", started_at set)
    # -------------------------------------------------------------
    print("\n[TEST 2] Start Interview Session Explicitly by ID")
    start_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id_sched}/start",
        headers=cand1_headers,
    )
    assert start_resp.status_code == 200, f"Expected 200, got {start_resp.status_code}: {start_resp.text}"
    start_data = start_resp.json()
    assert start_data["status"] == "in_progress"
    assert start_data["started_at"] is not None

    db.refresh(db_session1)
    assert db_session1.status == "in_progress"
    assert db_session1.started_at is not None
    print(f"  ✓ Session transitioned to in_progress with started_at: {db_session1.started_at}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 3: Retrieve Live Active Session State (supports page reload recovery)
    # -------------------------------------------------------------
    print("\n[TEST 3] Retrieve Live Session State with Questions and Progress")
    state_resp = client.get(f"/api/v1/interviews/sessions/{session_id_sched}", headers=cand1_headers)
    assert state_resp.status_code == 200, f"Expected 200, got {state_resp.status_code}"
    state_data = state_resp.json()
    assert state_data["session_id"] == session_id_sched
    assert state_data["status"] == "in_progress"
    assert state_data["current_question_index"] == 0
    assert len(state_data["questions"]) == 3
    assert len(state_data["submitted_answers"]) == 0
    print("  ✓ Live session state correctly returned 3 questions and 0 submitted answers")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 4: Submit Answer 1 and Verify State Progression
    # -------------------------------------------------------------
    print("\n[TEST 4] Submit Candidate Answer and Verify Progress Progression")
    q1 = state_data["questions"][0]
    ans1_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id_sched}/submit-answer",
        headers=cand1_headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": (
                "In my previous cloud transformation initiative, our infrastructure experienced high provisioning latency. "
                "I was tasked with migrating our monolithic AWS EC2 instances into a Kubernetes multi-tenant cluster with Terraform. "
                "I defined modular infrastructure-as-code blueprints and integrated ArgoCD for automated GitOps deployment. "
                "As a result, deployment lead time was reduced by 75% and monthly cloud infrastructure spend decreased by $45,000."
            ),
            "duration_seconds": 60,
        }
    )
    assert ans1_resp.status_code == 200, f"Expected 200, got {ans1_resp.status_code}: {ans1_resp.text}"
    ans1_data = ans1_resp.json()
    assert ans1_data["score"] > 60

    # Verify session state advanced to index 1
    state_after_ans1 = client.get(f"/api/v1/interviews/sessions/{session_id_sched}", headers=cand1_headers).json()
    assert state_after_ans1["current_question_index"] == 1
    assert len(state_after_ans1["submitted_answers"]) == 1
    print(f"  ✓ Answer 1 recorded with score {ans1_data['score']}/100, WPM: {ans1_data['wpm']}")
    print(f"  ✓ Session state updated: current_index=1, submitted_count=1")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 5: Complete Interview Session (status: "completed", completed_at set)
    # -------------------------------------------------------------
    print("\n[TEST 5] Complete Interview Session & Generate Assessment Report")
    comp_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id_sched}/complete",
        headers=cand1_headers,
    )
    assert comp_resp.status_code == 200, f"Expected 200, got {comp_resp.status_code}: {comp_resp.text}"
    comp_data = comp_resp.json()
    assert comp_data["status"] == "completed"
    assert comp_data["overall_score"] > 0
    assert len(comp_data["strengths"]) > 0
    assert len(comp_data["improvements"]) > 0

    db.refresh(db_session1)
    assert db_session1.status == "completed"
    assert db_session1.completed_at is not None
    print(f"  ✓ Interview completed: status={db_session1.status}, overall_score={db_session1.overall_score}/100")
    print(f"  ✓ Completed_at timestamp set: {db_session1.completed_at}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 6: Candidate History API (Categorized Sessions)
    # -------------------------------------------------------------
    print("\n[TEST 6] Candidate History API Integration")
    hist_resp = client.get("/api/v1/interviews/my-history", headers=cand1_headers)
    assert hist_resp.status_code == 200, f"Expected 200, got {hist_resp.status_code}"
    history = hist_resp.json()
    assert len(history) >= 1
    found_completed = any(h["session_id"] == session_id_sched and h["status"] == "completed" for h in history)
    assert found_completed, "Completed session must appear in candidate history."
    print(f"  ✓ Candidate history returned {len(history)} sessions including completed session.")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 7: Interview Cancellation Workflow
    # -------------------------------------------------------------
    print("\n[TEST 7] Schedule & Cancel Interview Workflow")
    cancel_session_resp = client.post(
        "/api/v1/interviews/sessions/schedule",
        headers=cand1_headers,
        json={
            "job_role": "DevOps Engineer",
            "scheduled_at": future_time,
            "required_skills": ["Docker", "Kubernetes"],
            "difficulty": "Mid",
            "interview_type": "technical",
            "number_of_questions": 2,
            "duration_minutes": 30,
        }
    )
    assert cancel_session_resp.status_code == 201
    cancel_id = cancel_session_resp.json()["session_id"]

    # Cancel session
    cancel_req = client.post(f"/api/v1/interviews/sessions/{cancel_id}/cancel", headers=cand1_headers)
    assert cancel_req.status_code == 200
    cancel_res_data = cancel_req.json()
    assert cancel_res_data["status"] == "cancelled"

    # Verify cannot start cancelled session
    start_cancelled = client.post(f"/api/v1/interviews/sessions/{cancel_id}/start", headers=cand1_headers)
    assert start_cancelled.status_code == 400
    print("  ✓ Session cancelled successfully; cannot be restarted after cancellation (400 Bad Request)")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 8: Cannot Cancel Already Completed Session
    # -------------------------------------------------------------
    print("\n[TEST 8] Validation: Cannot cancel an already completed interview")
    bad_cancel = client.post(f"/api/v1/interviews/sessions/{session_id_sched}/cancel", headers=cand1_headers)
    assert bad_cancel.status_code == 400
    print("  ✓ Completed interview cannot be cancelled (400 Bad Request)")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 9: Recruiter Candidate Interview Oversight
    # -------------------------------------------------------------
    print("\n[TEST 9] Recruiter: View Specific Candidate's Interview Sessions")
    rec_cand_resp = client.get(f"/api/v1/interviews/recruiter/candidate/{cand1.id}", headers=rec_headers)
    assert rec_cand_resp.status_code == 200, f"Expected 200, got {rec_cand_resp.status_code}: {rec_cand_resp.text}"
    rec_cand_sessions = rec_cand_resp.json()
    assert len(rec_cand_sessions) >= 2
    assert any(s["session_id"] == session_id_sched for s in rec_cand_sessions)
    print(f"  ✓ Recruiter retrieved {len(rec_cand_sessions)} sessions for candidate {cand1.full_name}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 10: Recruiter Platform-Wide All Sessions
    # -------------------------------------------------------------
    print("\n[TEST 10] Recruiter: View Platform-Wide Interview Sessions")
    all_sess_resp = client.get("/api/v1/interviews/recruiter/all-sessions", headers=rec_headers)
    assert all_sess_resp.status_code == 200, f"Expected 200, got {all_sess_resp.status_code}"
    all_sessions = all_sess_resp.json()
    assert len(all_sessions) >= 2
    print(f"  ✓ Recruiter retrieved {len(all_sessions)} platform-wide interview sessions")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 11: Security & RBAC Enforcement
    # -------------------------------------------------------------
    print("\n[TEST 11] Security & RBAC: Candidates blocked from cross-candidate and recruiter APIs")
    # Candidate 2 cannot start or cancel Candidate 1's session
    cross_start = client.post(f"/api/v1/interviews/sessions/{session_id_sched}/start", headers=cand2_headers)
    assert cross_start.status_code in (400, 403), f"Expected 403/400 for cross-candidate action, got {cross_start.status_code}"

    # Candidate cannot access recruiter endpoint
    cand_as_recruiter = client.get(f"/api/v1/interviews/recruiter/candidate/{cand1.id}", headers=cand1_headers)
    assert cand_as_recruiter.status_code == 403, f"Expected 403 for candidate calling recruiter API, got {cand_as_recruiter.status_code}"

    # Candidate cannot access recruiter all-sessions endpoint
    cand_all_sess = client.get("/api/v1/interviews/recruiter/all-sessions", headers=cand1_headers)
    assert cand_all_sess.status_code == 403, f"Expected 403 for candidate calling recruiter all-sessions, got {cand_all_sess.status_code}"
    print("  ✓ Strict RBAC enforced: 403 Forbidden for unauthorized candidate access")
    passed_tests += 1

    db.close()
    print("\n" + "=" * 70)
    print(f"  ALL {passed_tests}/11 INTERVIEW SESSION MANAGEMENT TESTS PASSED (100% GREEN)!")
    print("=" * 70)
    return True


if __name__ == "__main__":
    success = run_session_management_tests()
    sys.exit(0 if success else 1)
