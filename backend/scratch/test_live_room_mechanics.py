import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.core.security import create_access_token
from app.models.user import User, UserRole
from app.models.interview import InterviewSession, InterviewAnswer
from app.database.database import SessionLocal, init_db

client = TestClient(app)

def test_interview_room_mechanics():
    init_db()
    db = SessionLocal()
    candidate = db.query(User).filter(User.email == "candidate@smarthire.ai").first()
    assert candidate is not None, "Candidate user must exist"

    token = create_access_token(subject=str(candidate.id), role=candidate.role)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Generate interview
    gen_resp = client.post(
        "/api/v1/interviews/generate",
        headers=headers,
        json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["Python", "FastAPI", "React"],
            "interview_type": "technical",
            "difficulty": "Medium",
            "number_of_questions": 3,
            "duration_minutes": 20
        }
    )
    assert gen_resp.status_code == 201, f"Generate failed: {gen_resp.text}"
    session_data = gen_resp.json()
    session_id = session_data["session_id"]
    questions = session_data["questions"]
    assert len(questions) == 3
    print(f"✓ 1. Created session {session_id} with {len(questions)} questions")

    # 2. Get active session state (simulates page load)
    state_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers)
    assert state_resp.status_code == 200
    state = state_resp.json()
    assert state["status"] == "in_progress"
    assert len(state["questions"]) == 3
    assert len(state["submitted_answers"]) == 0
    print(f"✓ 2. Loaded session state successfully; status={state['status']}")

    # 3. Submit first answer
    q1 = questions[0]
    ans1_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": "I designed a scalable asynchronous microservices architecture using FastAPI, background task queues with Celery, and Redis for high-frequency caching.",
            "duration_seconds": 45
        }
    )
    assert ans1_resp.status_code == 200
    ans1_data = ans1_resp.json()
    assert ans1_data["score"] > 0
    print(f"✓ 3. Submitted answer 1: score={ans1_data['score']}, WPM={ans1_data.get('wpm')}")

    # 4. Duplicate submission prevention: Submitting answer again for question 1 should update existing answer, not create duplicate
    ans1_dupe = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": "Updated refined answer: I designed a scalable asynchronous microservices architecture using FastAPI and Redis caching.",
            "duration_seconds": 30
        }
    )
    assert ans1_dupe.status_code == 200
    # Check database row count for this session
    answers_in_db = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session_id).all()
    assert len(answers_in_db) == 1, f"Expected exactly 1 answer row due to duplicate prevention, found {len(answers_in_db)}"
    assert "Updated refined answer" in answers_in_db[0].transcript
    print(f"✓ 4. Duplicate prevention verified: Updated existing answer in-place, total answers = {len(answers_in_db)}")

    # 5. Page refresh recovery: Verify saved answers preserved on session fetch
    refresh_resp = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers)
    assert refresh_resp.status_code == 200
    refresh_state = refresh_resp.json()
    assert len(refresh_state["submitted_answers"]) == 1
    assert refresh_state["current_question_index"] == 1
    print("✓ 5. Page refresh recovery verified: state and saved answers preserved")

    # 6. Unauthorized access prevention: Another user cannot access or submit
    other_candidate = db.query(User).filter(User.email != candidate.email, User.role == UserRole.CANDIDATE.value).first()
    if other_candidate:
        other_token = create_access_token(subject=str(other_candidate.id), role=other_candidate.role)
        other_headers = {"Authorization": f"Bearer {other_token}"}
        unauth_get = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=other_headers)
        assert unauth_get.status_code == 403
        unauth_post = client.post(
            f"/api/v1/interviews/sessions/{session_id}/submit-answer",
            headers=other_headers,
            json={
                "question_id": questions[1]["id"],
                "question_text": questions[1]["question_text"],
                "category": questions[1]["category"],
                "transcript": "Unauthorized answer",
                "duration_seconds": 10
            }
        )
        assert unauth_post.status_code == 403
        print("✓ 6. Unauthorized access prevented: Cross-candidate access returns 403 Forbidden")

    # 7. Submit remaining questions
    for idx in range(1, len(questions)):
        q = questions[idx]
        ans = client.post(
            f"/api/v1/interviews/sessions/{session_id}/submit-answer",
            headers=headers,
            json={
                "question_id": q["id"],
                "question_text": q["question_text"],
                "category": q["category"],
                "transcript": f"This is my detailed structured response for question {idx+1} covering core concepts, challenges, and architectural outcomes.",
                "duration_seconds": 40
            }
        )
        assert ans.status_code == 200

    # 8. Complete interview
    comp_resp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers)
    assert comp_resp.status_code == 200
    report = comp_resp.json()
    assert report["overall_score"] > 0
    avg_wpm = report.get("metrics", {}).get("average_wpm", 130)
    print(f"✓ 7. Completed interview: overall_score={report['overall_score']}, pace={avg_wpm} WPM")

    # 9. Verify session status in DB is "completed"
    session_row = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    assert session_row.status == "completed"
    assert session_row.completed_at is not None
    print(f"✓ 8. DB status verified as 'completed' with completed_at={session_row.completed_at}")

    # 10. Verify cannot submit answers after completion (blocks post-completion changes)
    post_comp_ans = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "question_text": q1["question_text"],
            "category": q1["category"],
            "transcript": "Late answer after finish",
            "duration_seconds": 10
        }
    )
    assert post_comp_ans.status_code == 400
    print(f"✓ 9. Post-completion protection verified: submission rejected with 400 ({post_comp_ans.json()['detail']})")

    # 11. Retrieve report
    rep_resp = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
    assert rep_resp.status_code == 200
    assert rep_resp.json()["session_id"] == session_id
    print("✓ 10. Assessment report retrieved successfully")

    print("\n==================================================")
    print("ALL INTERVIEW ROOM MECHANICS VERIFIED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    test_interview_room_mechanics()
