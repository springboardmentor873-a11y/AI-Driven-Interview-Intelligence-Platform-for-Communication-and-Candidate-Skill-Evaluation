"""Comprehensive automated tests for Milestone 2 - Resume Parsing & Interview Engine."""

import asyncio
import io
from pathlib import Path

from docx import Document

from tests.auth.helpers import (
    bearer,
    user_with_token,
)


def _create_sample_pdf(content: str = "Sample Resume Text") -> bytes:
    """Generate in-memory valid PDF with text content."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(100, 750, content)
    c.save()
    buf.seek(0)
    return buf.getvalue()


def _create_sample_docx(content: str = "Sample Resume Text") -> bytes:
    """Generate in-memory valid DOCX with text content."""
    doc = Document()
    doc.add_heading("Jane Doe - Software Engineer", level=1)
    doc.add_paragraph(content)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()


# --- Milestone 2 Resume & Interview Tests ---


async def test_candidate_can_upload_pdf_resume(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_upload@example.com")

    # Real rich resume text with skills and projects
    resume_text = (
        "Jane Doe | jane.doe@example.com | (555) 234-5678\n"
        "Education: Bachelor of Technology in Computer Science 2024\n"
        "Skills: Python, FastAPI, React, PostgreSQL, Docker, Git, Machine Learning\n"
        "Experience: Software Engineer Intern at Tech Corp 2023 - 2024\n"
        "Projects: SmartHire AI Platform - Built candidate interview intelligence "
        "platform using Python and React."
    )
    pdf_bytes = _create_sample_pdf(resume_text)

    files = {"file": ("jane_doe_resume.pdf", pdf_bytes, "application/pdf")}
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files=files,
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["filename"] == "jane_doe_resume.pdf"
    assert data["status"] == "parsed"
    assert "Python" in data["extracted_skills"]
    assert "PostgreSQL" in data["extracted_skills"]
    assert data["parsed_data"] is not None
    assert data["analysis"] is not None

    resume_id = data["id"]

    # Verify download original file
    file_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_id}/file",
        headers=bearer(token),
    )
    assert file_res.status_code == 200
    assert file_res.headers["content-type"] == "application/pdf"

    # Verify parsed endpoint
    parsed_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_id}/parsed",
        headers=bearer(token),
    )
    assert parsed_res.status_code == 200
    parsed_body = parsed_res.json()
    assert parsed_body["parsed_data"]["personal_info"]["email"] == "jane.doe@example.com"
    assert "Python" in parsed_body["extracted_skills"]

    # Verify analysis endpoint
    analysis_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_id}/analysis",
        headers=bearer(token),
    )
    assert analysis_res.status_code == 200
    analysis_body = analysis_res.json()
    assert "summary" in analysis_body
    assert len(analysis_body["strengths"]) > 0


async def test_candidate_can_upload_docx_resume(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_docx@example.com")

    docx_text = (
        "John Smith | john.smith@example.com | 9876543210\n"
        "Bachelor of Engineering 2023\n"
        "Skills: Java, Spring Boot, MySQL, AWS, Kubernetes\n"
        "Projects: Cloud Banking Engine - Scalable microservices in Java."
    )
    docx_bytes = _create_sample_docx(docx_text)

    docx_mime = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    files = {"file": ("john_smith.docx", docx_bytes, docx_mime)}
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files=files,
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["filename"] == "john_smith.docx"
    assert data["status"] == "parsed"
    assert "Java" in data["extracted_skills"]


async def test_upload_rejects_unsupported_extensions(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_bad@example.com")

    files = {"file": ("malicious.exe", b"MZexecutabledata", "application/octet-stream")}
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files=files,
    )
    assert res.status_code == 400
    assert "Unsupported file format" in res.text


async def test_upload_rejects_empty_file(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_empty@example.com")
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert res.status_code == 400
    assert "empty" in res.text.lower()


async def test_upload_rejects_corrupted_pdf(client, session):
    user, token = await user_with_token(
        client, session, ("candidate",), "cand_corrupt_pdf@example.com"
    )
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={
            "file": (
                "corrupted.pdf",
                b"%PDF-1.4\ncorrupted_not_a_real_pdf_stream",
                "application/pdf",
            )
        },
    )
    assert res.status_code == 400
    assert "Corrupted or invalid PDF" in res.text


async def test_upload_rejects_corrupted_docx(client, session):
    user, token = await user_with_token(
        client, session, ("candidate",), "cand_corrupt_docx@example.com"
    )
    docx_mime = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={"file": ("corrupted.docx", b"PK\x03\x04corrupted_not_a_zip", docx_mime)},
    )
    assert res.status_code == 400
    assert "Corrupted or invalid DOCX" in res.text


async def test_upload_detects_scanned_pdf(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_scanned@example.com")

    # PDF with almost no text (simulating image-only scan)
    scanned_bytes = _create_sample_pdf(" ")

    files = {"file": ("scanned_resume.pdf", scanned_bytes, "application/pdf")}
    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files=files,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "failed_ocr_required"
    assert "OCR" in data["error_message"]


async def test_candidate_can_delete_resume(client, session):
    user, token = await user_with_token(client, session, ("candidate",), "cand_del@example.com")
    pdf_bytes = _create_sample_pdf("Simple Resume Content For Deletion Test")

    res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={"file": ("to_delete.pdf", pdf_bytes, "application/pdf")},
    )
    resume_id = res.json()["id"]
    storage_path = res.json()["storage_path"]
    assert storage_path is not None
    assert await asyncio.to_thread(Path(storage_path).is_file)

    # Delete it
    del_res = await client.delete(
        f"/api/v1/candidate/resumes/{resume_id}",
        headers=bearer(token),
    )
    assert del_res.status_code == 204

    # Confirm it's gone from DB and unlinked from persistent disk
    get_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_id}",
        headers=bearer(token),
    )
    assert get_res.status_code == 404
    assert not await asyncio.to_thread(Path(storage_path).is_file)


# --------------------------------------------------------------------------- Interview Engine


async def test_candidate_can_generate_and_complete_interview(client, session, monkeypatch):
    import json

    from app.ai.gemini import GeminiService

    async def _fake_run_generate_content(self, contents, *, temperature, timeout_seconds=None):
        prompt_str = str(contents)
        if "STRUCTURED EXTRACTED DETAILS" in prompt_str:
            return json.dumps({
                "summary": (
                    "Backend engineer experienced with Python, FastAPI, PostgreSQL, and Docker."
                ),
                "experience_level": "Mid-Level",
                "categorized_technical_skills": {
                    "programming_languages": ["Python"],
                    "frameworks_and_libraries": ["FastAPI"],
                    "databases": ["PostgreSQL"],
                    "cloud_and_devops": ["Docker"],
                    "ai_ml_data": [],
                    "tools_and_platforms": [],
                },
                "non_technical_skills": ["Problem Solving"],
                "strengths": ["Python async services and PostgreSQL indexing"],
                "skill_gaps": ["Kubernetes orchestration"],
                "recommended_roles": ["Python Developer", "Backend Engineer"],
            }), "gemini-3.5-flash-lite"
        if "REQUIRED NUMBER OF QUESTIONS" in prompt_str.upper():
            return json.dumps([
                {
                    "question_text": (
                        "How do you manage async connection pooling in Python and FastAPI?"
                    ),
                    "category": "Technical",
                    "difficulty": "Intermediate",
                    "related_skill_or_topic": "Python",
                    "question_order": 1,
                    "evaluation_guidance": (
                        "Discuss event loop non-blocking I/O and SQLAlchemy pool sizing."
                    ),
                },
                {
                    "question_text": "How do you diagnose slow queries and scale PostgreSQL?",
                    "category": "Technical",
                    "difficulty": "Intermediate",
                    "related_skill_or_topic": "PostgreSQL",
                    "question_order": 2,
                    "evaluation_guidance": "Cover EXPLAIN ANALYZE, indexing, and pgbouncer.",
                },
                {
                    "question_text": (
                        "Explain container security hardening in Docker "
                        "for Smart Analytics Platform."
                    ),
                    "category": "Technical",
                    "difficulty": "Intermediate",
                    "related_skill_or_topic": "Docker",
                    "question_order": 3,
                    "evaluation_guidance": (
                        "Cover non-root users, minimal base images, and secret handling."
                    ),
                },
            ]), "gemini-3.5-flash-lite"
        return json.dumps({
            "overall_score": 53,
            "technical_proficiency": 78,
            "communication_and_clarity": 80,
            "problem_solving": 75,
            "relevance_and_depth": 76,
            "summary": (
                "Strong answers on Python async handling and PostgreSQL scaling; "
                "third question unanswered."
            ),
            "key_strengths": ["Clear async I/O explanation", "Solid PostgreSQL pooling knowledge"],
            "key_gaps": ["Complete all interview prompts"],
            "recommended_topics": ["Docker Security"],
            "next_steps": ["Practice full timed sessions"],
            "question_evaluations": [
                {
                    "question_order": 1,
                    "question": (
                        "How do you manage async connection pooling in Python and FastAPI?"
                    ),
                    "category": "Technical",
                    "status": "answered",
                    "score": 8,
                    "what_went_well": "Explained asyncio and connection pooling accurately.",
                    "areas_for_improvement": "Quantify pool overflow settings.",
                    "suggestions": "Discuss pool_pre_ping.",
                    "sample_strong_answer": (
                        "Configure SQLAlchemy AsyncEngine pool_size and max_overflow safely."
                    ),
                },
                {
                    "question_order": 2,
                    "question": "How do you diagnose slow queries and scale PostgreSQL?",
                    "category": "Technical",
                    "status": "answered",
                    "score": 8,
                    "what_went_well": "Referenced EXPLAIN plans, indexing, and pgbouncer.",
                    "areas_for_improvement": "Note composite index selectivity.",
                    "suggestions": "Include read replica trade-offs.",
                    "sample_strong_answer": (
                        "Inspect pg_stat_statements, EXPLAIN ANALYZE, and pool connections."
                    ),
                },
                {
                    "question_order": 3,
                    "question": (
                        "Explain container security hardening in Docker "
                        "for Smart Analytics Platform."
                    ),
                    "category": "Technical",
                    "status": "unanswered",
                    "score": 0,
                    "what_went_well": "No response was submitted for this question.",
                    "areas_for_improvement": "Question left unanswered.",
                    "suggestions": "Explain non-root users.",
                    "sample_strong_answer": (
                        "Run containers as non-root with pinned digests and dropped capabilities."
                    ),
                },
            ],
        }), "gemini-3.5-flash-lite"

    monkeypatch.setattr(GeminiService, "_run_generate_content", _fake_run_generate_content)
    user, token = await user_with_token(client, session, ("candidate",), "cand_iv@example.com")

    # First upload resume
    resume_text = (
        "Alice Cooper | alice@example.com\n"
        "Skills: Python, FastAPI, PostgreSQL, Docker\n"
        "Projects: Smart Analytics Platform"
    )
    pdf_bytes = _create_sample_pdf(resume_text)
    upload_res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={"file": ("alice.pdf", pdf_bytes, "application/pdf")},
    )
    resume_id = upload_res.json()["id"]

    # 1. Generate interview questions tailored to resume
    gen_res = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(token),
        json={
            "job_role": "Python Developer",
            "category": "Technical",
            "difficulty": "Intermediate",
            "question_count": 3,
            "resume_id": resume_id,
        },
    )
    assert gen_res.status_code == 201, gen_res.text
    session_data = gen_res.json()
    assert session_data["status"] == "in_progress"
    assert session_data["question_count"] == 3
    assert len(session_data["questions"]) == 3
    interview_id = session_data["id"]

    # Verify questions are personalized
    questions = session_data["questions"]
    topics = [q["related_skill_or_topic"] for q in questions]
    assert any("Python" in t or "Smart Analytics" in t or "PostgreSQL" in t for t in topics)

    # 2. Save answers
    ans_res = await client.post(
        f"/api/v1/candidate/interviews/{interview_id}/answers",
        headers=bearer(token),
        json={
            "question_index": 0,
            "answer": (
                "In Python, I utilize asyncio and FastAPI for non-blocking asynchronous "
                "request handling and connection pooling."
            ),
            "duration_seconds": 45,
        },
    )
    assert ans_res.status_code == 200
    updated_session = ans_res.json()
    assert updated_session["responses"][0]["answer"].startswith("In Python")
    assert updated_session["responses"][0]["duration_seconds"] == 45

    # 3. Save second answer
    await client.post(
        f"/api/v1/candidate/interviews/{interview_id}/answers",
        headers=bearer(token),
        json={
            "question_index": 1,
            "answer": (
                "For PostgreSQL scaling, I use indexed columns, query explain plans, "
                "and connection pooling with pg_bouncer."
            ),
            "duration_seconds": 90,
        },
    )

    # 4. Verify progress persists on GET interview
    get_iv = await client.get(
        f"/api/v1/candidate/interviews/{interview_id}",
        headers=bearer(token),
    )
    assert get_iv.status_code == 200
    assert get_iv.json()["responses"][1]["answer"].startswith("For PostgreSQL")

    # 5. Submit interview
    submit_res = await client.post(
        f"/api/v1/candidate/interviews/{interview_id}/submit",
        headers=bearer(token),
        json={"duration_seconds": 150, "notes": "Great practice session"},
    )
    assert submit_res.status_code == 200
    completed_data = submit_res.json()
    assert completed_data["status"] == "completed"
    assert completed_data["submitted_at"] is not None
    assert completed_data["evaluation_status"] == "completed"
    assert completed_data["score"] is not None
    assert 0 <= completed_data["score"] <= 100

    # Verify structured evaluation content
    evaluation = completed_data["evaluation"]
    assert evaluation is not None
    assert "overall_score" in evaluation
    assert "technical_proficiency" in evaluation
    assert "communication_and_clarity" in evaluation
    assert "problem_solving" in evaluation
    assert "summary" in evaluation
    assert len(evaluation["question_evaluations"]) == 3

    # Check question-level feedback: question 1 & 2 were answered, question 3 was unanswered
    q_evals = evaluation["question_evaluations"]
    assert q_evals[0]["status"] == "answered"
    assert q_evals[0]["score"] > 0
    assert q_evals[1]["status"] == "answered"
    assert q_evals[1]["score"] > 0
    assert q_evals[2]["status"] == "unanswered"
    assert q_evals[2]["score"] == 0
    assert "sample_strong_answer" in q_evals[2]

    # 6. Check evaluation endpoint
    eval_res = await client.get(
        f"/api/v1/candidate/interviews/{interview_id}/evaluation",
        headers=bearer(token),
    )
    assert eval_res.status_code == 200
    eval_payload = eval_res.json()
    assert eval_payload["evaluation"]["overall_score"] == completed_data["score"]

    # 7. Check evaluate retry endpoint
    retry_res = await client.post(
        f"/api/v1/candidate/interviews/{interview_id}/evaluate",
        headers=bearer(token),
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["evaluation_status"] == "completed"

    # 8. Check stats reflects completed session and actual average score
    stats_res = await client.get("/api/v1/candidate/stats", headers=bearer(token))
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["interviews_completed"] >= 1
    assert stats["resumes_uploaded"] >= 1
    assert stats["average_score"] is not None


# --- Candidate Isolation & Security ---


async def test_candidate_cannot_access_other_candidates_resume(client, session):
    user_a, token_a = await user_with_token(client, session, ("candidate",), "cand_a@example.com")
    user_b, token_b = await user_with_token(client, session, ("candidate",), "cand_b@example.com")

    # User A uploads resume
    pdf_bytes = _create_sample_pdf("Confidential Resume of User A")
    upload_res = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token_a),
        files={"file": ("user_a.pdf", pdf_bytes, "application/pdf")},
    )
    resume_a_id = upload_res.json()["id"]

    # User B attempts to access User A's resume
    get_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_a_id}",
        headers=bearer(token_b),
    )
    assert get_res.status_code == 404

    # User B attempts to download User A's file
    file_res = await client.get(
        f"/api/v1/candidate/resumes/{resume_a_id}/file",
        headers=bearer(token_b),
    )
    assert file_res.status_code == 404

    # User B attempts to delete User A's resume
    del_res = await client.delete(
        f"/api/v1/candidate/resumes/{resume_a_id}",
        headers=bearer(token_b),
    )
    assert del_res.status_code == 404


async def test_candidate_cannot_access_or_modify_other_candidates_interview(client, session):
    user_a, token_a = await user_with_token(
        client, session, ("candidate",), "cand_session_a@example.com"
    )
    user_b, token_b = await user_with_token(
        client, session, ("candidate",), "cand_session_b@example.com"
    )

    # User A starts interview
    gen_res = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(token_a),
        json={"job_role": "Backend Engineer", "category": "Technical", "question_count": 3},
    )
    interview_a_id = gen_res.json()["id"]

    # User B tries to view User A's session
    get_res = await client.get(
        f"/api/v1/candidate/interviews/{interview_a_id}",
        headers=bearer(token_b),
    )
    assert get_res.status_code == 404

    # User B tries to submit an answer to User A's session
    ans_res = await client.post(
        f"/api/v1/candidate/interviews/{interview_a_id}/answers",
        headers=bearer(token_b),
        json={"question_index": 0, "answer": "Malicious override attempt"},
    )
    assert ans_res.status_code == 404


async def test_gemini_ai_generation_and_fallback_tracking():
    """Verify Gemini AI service correctly identifies live AI vs fallback without deception."""
    from app.ai.gemini import GeminiService

    # 1. Test unconfigured fallback behavior
    unconfigured_service = GeminiService()
    unconfigured_service._client = None
    unconfigured_service.api_key = ""

    fallback_questions = await unconfigured_service.generate_interview_questions(
        job_role="Full Stack Engineer",
        category="Technical",
        difficulty="Mid-Level",
        question_count=2,
    )
    assert len(fallback_questions) == 2
    for q in fallback_questions:
        # Fallback questions must NEVER be falsely marked as AI-generated
        assert q["ai_generated"] is False
        assert q["provider"] == "rule_based_fallback"

    fallback_analysis = await unconfigured_service.analyze_resume(
        "Raw resume text", {"all_skills": ["Python", "FastAPI"]}
    )
    assert fallback_analysis["ai_provider"] == "rule_based_fallback"
    assert fallback_analysis["status"] == "unconfigured"

    # Test interview evaluation in unconfigured fallback
    fallback_eval = await unconfigured_service.evaluate_interview_answers(
        job_role="Full Stack Engineer",
        category="Technical",
        difficulty="Mid-Level",
        questions=[
            {"question_text": "What is event bubbling?", "related_skill_or_topic": "DOM Events"},
            {"question_text": "Explain async/await.", "related_skill_or_topic": "Async JS"},
        ],
        responses=[
            {
                "answer": (
                    "Event bubbling is when an event triggers on a child element and "
                    "propagates up through parents in the DOM tree."
                )
            },
            {"answer": ""},  # unanswered
        ],
    )
    assert fallback_eval["ai_provider"] == "rule_based_fallback"
    assert fallback_eval["overall_score"] is not None
    assert len(fallback_eval["question_evaluations"]) == 2
    assert fallback_eval["question_evaluations"][0]["status"] == "answered"
    assert fallback_eval["question_evaluations"][0]["score"] > 0
    assert fallback_eval["question_evaluations"][1]["status"] == "unanswered"
    assert fallback_eval["question_evaluations"][1]["score"] == 0
    assert fallback_eval["question_evaluations"][1]["sample_strong_answer"] != ""

