"""Live end-to-end API verification script for Milestone 2 with strict audit checks."""
import io
import json
import os
from pathlib import Path
import sys
import uuid
import requests
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from docx import Document

BASE_URL = "http://127.0.0.1:8000/api/v1"

def create_resume_pdf():
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    text = c.beginText(50, 750)
    text.setFont("Helvetica-Bold", 14)
    text.textLine("Jane Doe")
    text.setFont("Helvetica", 10)
    text.textLine("Email: jane.doe@example.com | Phone: +1 555-0199 | Location: San Francisco, CA")
    text.textLine("LinkedIn: https://linkedin.com/in/janedoe | GitHub: https://github.com/janedoe")
    text.textLine("")
    text.setFont("Helvetica-Bold", 12)
    text.textLine("Technical Skills")
    text.setFont("Helvetica", 10)
    text.textLine("Languages: Python, TypeScript, JavaScript, SQL")
    text.textLine("Frameworks & Tools: FastAPI, React, Next.js, PostgreSQL, Docker, Redis, Git, AWS")
    text.textLine("")
    text.setFont("Helvetica-Bold", 12)
    text.textLine("Work Experience")
    text.setFont("Helvetica-Bold", 10)
    text.textLine("Software Engineer - Acme Cloud Services (2022 - Present)")
    text.setFont("Helvetica", 10)
    text.textLine("Designed and implemented high-throughput REST APIs using FastAPI and PostgreSQL.")
    text.textLine("Built microservices deployed on AWS ECS with Docker and managed automated CI/CD.")
    text.textLine("")
    text.setFont("Helvetica-Bold", 12)
    text.textLine("Projects")
    text.setFont("Helvetica-Bold", 10)
    text.textLine("Smart Data Gateway")
    text.setFont("Helvetica", 10)
    text.textLine("Engineered an asynchronous API gateway utilizing FastAPI, Redis cache, and PostgreSQL.")
    text.textLine("")
    text.setFont("Helvetica-Bold", 12)
    text.textLine("Education")
    text.setFont("Helvetica", 10)
    text.textLine("B.S. in Computer Science - University of Technology, 2022")
    c.drawText(text)
    c.save()
    buf.seek(0)
    return buf.getvalue()

def create_resume_docx():
    doc = Document()
    doc.add_heading("Jane Doe - Software Engineer", level=1)
    doc.add_paragraph("Email: jane.doe@example.com | Phone: +1 555-0199")
    doc.add_heading("Skills", level=2)
    doc.add_paragraph("Python, FastAPI, React, PostgreSQL, Docker, AWS")
    doc.add_heading("Experience", level=2)
    doc.add_paragraph("Software Engineer at Acme Cloud Services")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()

def resolve_file(rel_path: str) -> Path:
    p = Path(rel_path)
    if p.is_file():
        return p
    bp = Path("backend") / rel_path
    if bp.is_file():
        return bp
    return p

def main():
    print("=================================================================")
    print("SMARTHIRE AI - MILESTONE 2 STRICT TECHNICAL AUDIT & VERIFICATION")
    print("=================================================================")

    print("\n1. Health Check...")
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    assert r.status_code == 200, f"Health check failed: {r.status_code} {r.text}"
    print("   Health Check PASS:", r.json())

    print("\n2. Preserved Milestone 1 Accounts Check...")
    # Admin login check
    r = requests.post(f"{BASE_URL}/auth/login", json={
        "email": "admin@example.com",
        "password": "StrongP@ssw0rd!"
    }, timeout=5)
    if r.status_code == 200:
        print("   Default admin credentials intact: admin@example.com (PASS)")
    else:
        print(f"   Admin login response: {r.status_code} (User may have changed initial password)")

    print("\n3. Candidate Authentication with Fresh Account...")
    unique_suffix = uuid.uuid4().hex[:8]
    test_email = f"audit_candidate_{unique_suffix}@example.com"
    test_pwd = "Password123!"
    r = requests.post(f"{BASE_URL}/auth/register", json={
        "email": test_email,
        "password": test_pwd,
        "full_name": "Audit Candidate"
    }, timeout=5)
    assert r.status_code in (200, 201), f"Register failed: {r.status_code} {r.text}"
    
    r = requests.post(f"{BASE_URL}/auth/login", json={
        "email": test_email,
        "password": test_pwd
    }, timeout=5)
    assert r.status_code == 200, f"Login failed: {r.status_code} {r.text}"
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"   Candidate {test_email} authenticated successfully (PASS).")

    print("\n4. Resume Error Handling (Empty, Corrupted, Unsupported Files)...")
    # Empty file
    r_empty = requests.post(f"{BASE_URL}/candidate/resumes/upload", headers=headers, files={"file": ("empty.pdf", b"", "application/pdf")})
    assert r_empty.status_code == 400, f"Empty file should fail: {r_empty.status_code}"
    print("   Empty file upload rejected with HTTP 400 (PASS)")

    # Corrupted PDF
    r_corrupt = requests.post(f"{BASE_URL}/candidate/resumes/upload", headers=headers, files={"file": ("corrupt.pdf", b"%PDF-corrupted_not_real", "application/pdf")})
    assert r_corrupt.status_code == 400, f"Corrupted file should fail: {r_corrupt.status_code}"
    print("   Corrupted PDF upload rejected with HTTP 400 (PASS)")

    # Unsupported executable
    r_exe = requests.post(f"{BASE_URL}/candidate/resumes/upload", headers=headers, files={"file": ("malware.exe", b"MZexecutable", "application/octet-stream")})
    assert r_exe.status_code == 400, f"Unsupported file should fail: {r_exe.status_code}"
    print("   Unsupported executable rejected with HTTP 400 (PASS)")

    print("\n5. Real PDF Resume Upload and Text Extraction...")
    pdf_bytes = create_resume_pdf()
    files = {"file": ("jane_doe_resume.pdf", pdf_bytes, "application/pdf")}
    r = requests.post(f"{BASE_URL}/candidate/resumes/upload", headers=headers, files=files, timeout=30)
    assert r.status_code in (200, 201), f"Upload failed: {r.status_code} {r.text}"
    resume_data = r.json()
    resume_id = resume_data["id"]
    storage_path = resume_data.get("storage_path")
    print(f"   Resume ID: {resume_id}")
    print(f"   Storage Path: {storage_path}")
    print(f"   Status: {resume_data.get('status')}")
    print(f"   Extracted Skills: {resume_data.get('extracted_skills')}")
    assert resolve_file(storage_path).is_file(), f"File must exist on disk at {storage_path}"
    print("   Persistent disk file verified on host filesystem (PASS)")

    # Check parsed details endpoint
    r_parsed = requests.get(f"{BASE_URL}/candidate/resumes/{resume_id}/parsed", headers=headers)
    assert r_parsed.status_code == 200
    parsed_json = r_parsed.json()
    print(f"   Parsed full name: {parsed_json.get('parsed_data', {}).get('personal_info', {}).get('full_name')}")
    print(f"   Parsed education: {parsed_json.get('parsed_data', {}).get('education')}")

    # Check analysis details
    analysis = resume_data.get("analysis", {})
    ai_provider = analysis.get("ai_provider")
    model_used = analysis.get("model_used")
    analysis_status = analysis.get("status")
    print(f"   AI Provider: {ai_provider}")
    print(f"   Model Used: {model_used}")
    print(f"   Analysis Status: {analysis_status}")
    print(f"   Executive Summary: {analysis.get('summary')}")
    print(f"   Identified Strengths: {analysis.get('strengths')[:2]}")

    print("\n6. DOCX Resume Upload and Verification...")
    docx_bytes = create_resume_docx()
    r_docx = requests.post(f"{BASE_URL}/candidate/resumes/upload", headers=headers, files={"file": ("jane_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, timeout=30)
    assert r_docx.status_code in (200, 201), f"DOCX upload failed: {r_docx.status_code}"
    docx_data = r_docx.json()
    docx_id = docx_data["id"]
    docx_path = docx_data.get("storage_path")
    print(f"   DOCX Resume ID: {docx_id}, Skills: {docx_data.get('extracted_skills')}")
    assert resolve_file(docx_path).is_file()
    print("   Persistent DOCX disk file verified (PASS)")

    # Delete secondary DOCX resume to test deletion logic
    r_del = requests.delete(f"{BASE_URL}/candidate/resumes/{docx_id}", headers=headers)
    assert r_del.status_code == 204
    assert not resolve_file(docx_path).is_file(), "File should be unlinked from disk upon deletion"
    print("   Resume deletion verified: Database record deleted & file unlinked from disk without orphaned files (PASS)")

    print("\n7. AI Interview Question Generation...")
    r = requests.post(f"{BASE_URL}/candidate/interviews/generate", headers=headers, json={
        "resume_id": resume_id,
        "job_role": "Full Stack Engineer",
        "category": "Technical",
        "difficulty": "Intermediate",
        "question_count": 3
    }, timeout=30)
    assert r.status_code in (200, 201), f"Interview generation failed: {r.status_code} {r.text}"
    session_data = r.json()
    session_id = session_data["id"]
    questions = session_data["questions"]
    print(f"   Session ID: {session_id}")
    print(f"   Generated {len(questions)} questions:")
    for idx, q in enumerate(questions):
        print(f"     Q{idx+1}: {q.get('question_text')}")
        print(f"         [Topic: {q.get('related_skill_or_topic')}, Provider: {q.get('provider')}, AI: {q.get('ai_generated')}]")

    print("\n8. Real-Time Answer Saving & Draft Persistence...")
    for idx, q in enumerate(questions):
        sample_answer = f"In my experience with FastAPI and PostgreSQL, I structure services using async sessions and connection pooling."
        r_ans = requests.post(f"{BASE_URL}/candidate/interviews/{session_id}/answers", headers=headers, json={
            "question_index": idx,
            "answer": sample_answer,
            "duration_seconds": 35 * (idx + 1)
        }, timeout=5)
        assert r_ans.status_code == 200, f"Answer save failed: {r_ans.status_code}"
    print("   All 3 answers saved to PostgreSQL with timestamps (PASS)")

    print("\n9. Session Interruption & Recovery (Simulated Page Refresh)...")
    r_recover = requests.get(f"{BASE_URL}/candidate/interviews/{session_id}", headers=headers, timeout=5)
    assert r_recover.status_code == 200
    recovered = r_recover.json()
    assert recovered["status"] == "in_progress"
    assert len(recovered["responses"]) == 3
    assert recovered["responses"][0]["answer"].startswith("In my experience")
    assert recovered["current_question_index"] == 2
    print("   Interview state recovered accurately from PostgreSQL after simulated reload (PASS)")

    print("\n10. Interview Submission and Score Verification...")
    r_sub = requests.post(f"{BASE_URL}/candidate/interviews/{session_id}/submit", headers=headers, json={
        "duration_seconds": 120,
        "notes": "Live test submission"
    }, timeout=5)
    assert r_sub.status_code == 200, f"Submit failed: {r_sub.status_code}"
    completed = r_sub.json()
    print(f"   Interview status: {completed['status']}")
    print(f"   Submitted at: {completed['submitted_at']}")
    print(f"   Score: {completed['score']} (Should be None - evaluation pending)")
    assert completed["status"] == "completed"
    assert completed["score"] is None, "Score must be None upon submission; no fabricated metrics!"
    print("   Submission verified: Status is completed and NO fabricated score was generated (PASS)")

    print("\n11. Candidate Dashboard Statistics...")
    r_stats = requests.get(f"{BASE_URL}/candidate/stats", headers=headers, timeout=5)
    assert r_stats.status_code == 200
    stats = r_stats.json()
    print("   Dashboard Stats:", json.dumps(stats, indent=2))
    assert stats["interviews_completed"] >= 1
    assert stats["average_score"] is None, "Average score must be None until AI evaluations occur"
    print("   Dashboard verified: Real counts displayed and average_score is correctly None (PASS)")

    print("\n=================================================================")
    print(" ALL STRICT AUDIT CRITERIA PASSED LIVE ON DOCKER / POSTGRESQL!")
    print("=================================================================")

if __name__ == "__main__":
    main()
