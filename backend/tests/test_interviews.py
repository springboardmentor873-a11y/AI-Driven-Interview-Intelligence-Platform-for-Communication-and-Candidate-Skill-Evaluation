def test_generate_questions_endpoint(client):
    # 1. Register candidate
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "interview_candidate@smarthire.ai",
            "password": "Password123!",
            "full_name": "Interview Tester",
            "role": "candidate"
        }
    )
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Test generate-questions API
    resp = client.post(
        "/api/v1/interviews/generate-questions",
        headers=headers,
        json={
            "interview_type": "technical",
            "difficulty": "mid",
            "domain": "Software Engineering",
            "num_questions": 4
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "questions" in data
    assert len(data["questions"]) == 4
    for q in data["questions"]:
        assert "question" in q
        assert "expected_keywords" in q

def test_interview_session_workflow(client):
    # 1. Register candidate
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "workflow_candidate@smarthire.ai",
            "password": "Password123!",
            "full_name": "Workflow Tester",
            "role": "candidate"
        }
    )
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create interview session
    create_resp = client.post(
        "/api/v1/interviews/sessions",
        headers=headers,
        json={
            "title": "Full Stack Engineer Mock Assessment",
            "interview_type": "technical",
            "difficulty": "mid"
        }
    )
    assert create_resp.status_code == 201
    session_data = create_resp.json()
    assert session_data["status"] == "pending"
    assert len(session_data["questions"]) >= 3
    session_id = session_data["id"]

    # 3. Start interview session
    start_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/start",
        headers=headers
    )
    assert start_resp.status_code == 200
    assert start_resp.json()["status"] == "in_progress"

    # 4. Submit answer to question 1
    q1_id = session_data["questions"][0]["id"]
    ans_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/answer",
        headers=headers,
        json={
            "question_id": q1_id,
            "answer_text": "In asynchronous programming, non-blocking I/O operations allow the event loop to continue processing other tasks concurrently.",
            "duration_seconds": 45,
            "audio_present": True,
            "video_present": True
        }
    )
    assert ans_resp.status_code == 200
    assert ans_resp.json()["responses_count"] == 1

    # 5. Complete session
    comp_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/complete",
        headers=headers
    )
    assert comp_resp.status_code == 200
    completed_data = comp_resp.json()
    assert completed_data["status"] == "completed"
    assert completed_data["overall_score"] > 0
    assert len(completed_data["strengths"]) > 0

def test_resume_to_question_pipeline(client, tmp_path):
    """End-to-end: upload resume → manually set skills → create session → verify skill-tailored questions."""
    import io

    # 1. Register candidate
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "pipeline_candidate@smarthire.ai",
            "password": "Password123!",
            "full_name": "Pipeline Tester",
            "role": "candidate"
        }
    )
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Upload a plain-text resume with known skills
    resume_text = (
        "Senior Software Engineer with 5 years of experience in Python, FastAPI, React, and Docker."
    )
    upload_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("resume.txt", io.BytesIO(resume_text.encode("utf-8")), "text/plain")}
    )
    assert upload_resp.status_code == 201
    resume_id = upload_resp.json()["resume"]["id"]

    # 4. Create interview session linked to resume — should generate skill-tailored questions
    create_resp = client.post(
        "/api/v1/interviews/sessions",
        headers=headers,
        json={
            "title": "Resume Pipeline Mock Interview",
            "interview_type": "technical",
            "difficulty": "mid",
            "resume_id": resume_id
        }
    )
    assert create_resp.status_code == 201
    session_data = create_resp.json()
    questions = session_data["questions"]
    assert len(questions) >= 3

    # 5. Verify at least one question is sourced from resume skill tailoring
    sources = [q.get("source", "") for q in questions]
    has_tailored = any("Tailored from Resume Skill" in s for s in sources)
    assert has_tailored, f"Expected skill-tailored questions but got sources: {sources}"

    # 6. Start, answer, and complete the full session for scoring verification
    session_id = session_data["id"]
    client.post(f"/api/v1/interviews/sessions/{session_id}/start", headers=headers)

    for q in questions[:2]:
        client.post(
            f"/api/v1/interviews/sessions/{session_id}/answer",
            headers=headers,
            json={
                "question_id": q["id"],
                "answer_text": "Python GIL prevents true multithreading for CPU-bound tasks. Use multiprocessing or asyncio for I/O-bound concurrency. Event loop handles non-blocking operations efficiently.",
                "duration_seconds": 60,
                "audio_present": True,
                "video_present": True
            }
        )

    comp_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/complete",
        headers=headers
    )
    assert comp_resp.status_code == 200
    result = comp_resp.json()
    assert result["status"] == "completed"
    assert result["overall_score"] > 0
    assert result["communication_score"] > 0
    assert result["technical_score"] > 0
    assert result["confidence_score"] > 0
    assert result["professionalism_score"] > 0
    assert len(result["strengths"]) > 0
    assert len(result["weaknesses"]) > 0
    assert len(result["improvement_suggestions"]) > 0
