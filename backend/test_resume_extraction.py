import os
import sys
import json
import io
import unittest
from pathlib import Path

# Setup SQLite in-memory test environment
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import pypdf

from app.main import app
from app.database.database import Base, get_db, seed_default_data
from app.models.user import User, UserRole
from app.models.resume import Resume
from app.models.profile import CandidateProfile

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
Base.metadata.create_all(bind=test_engine)

with TestingSessionLocal() as session:
    seed_default_data(session)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def generate_sample_pdf(content: str) -> bytes:
    """Generates a valid, readable PDF file in-memory using pypdf writer."""
    # Write a simple PDF with standard layout
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, ArrayObject, DecodedStreamObject, create_string_object

    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792) # Standard Letter size

    # Insert text content stream
    content_lines = content.split("\n")
    stream_lines = ["BT", "/F1 11 Tf", "50 740 Td", "14 TL"]
    for line in content_lines:
        clean_l = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_lines.append(f"({clean_l}) '")
    stream_lines.append("ET")
    stream_content = "\n".join(stream_lines).encode("latin-1", errors="replace")

    # Add default font resource
    font_dict = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    resources = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): font_dict
        })
    })
    page[NameObject("/Resources")] = resources

    # Create stream object
    stream_obj = DecodedStreamObject()
    stream_obj.set_data(stream_content)
    page[NameObject("/Contents")] = writer._add_object(stream_obj)

    out_io = io.BytesIO()
    writer.write(out_io)
    return out_io.getvalue()


def run_resume_module_tests():
    print("\n" + "=" * 70)
    print("RUNNING MILESTONE 2: RESUME UPLOAD & AI SKILL EXTRACTION TEST SUITE")
    print("=" * 70)

    # 1. Candidate Login
    cand_login = client.post("/api/v1/auth/login", json={
        "email": "candidate@smarthire.ai",
        "password": "CandidatePass123!",
    })
    assert cand_login.status_code == 200, f"Login failed: {cand_login.text}"
    token = cand_login.json()["access_token"]
    cand_id = cand_login.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f" PASS: Authenticated candidate (ID: {cand_id})")

    # 2. Build Realistic Resume Document Content
    resume_text = (
        "Alex Morgan\n"
        "Email: alex.morgan.dev@gmail.com | Phone: (555) 019-9281 | San Francisco, CA\n"
        "LinkedIn: https://linkedin.com/in/alexmorgan | GitHub: https://github.com/alexmorgan-dev\n\n"
        "PROFESSIONAL SUMMARY\n"
        "Senior Full Stack Engineer with 6+ years of professional experience building distributed cloud systems,\n"
        "scalable microservices, and responsive web applications.\n\n"
        "TECHNICAL SKILLS\n"
        "Programming Languages: Python, TypeScript, JavaScript, SQL, HTML5, CSS3, Go\n"
        "Frameworks & Tools: React, Next.js, Node.js, Express, FastAPI, Django, Redux, Tailwind CSS\n"
        "Databases & Cloud: PostgreSQL, MongoDB, Redis, Docker, Kubernetes, AWS, CI/CD, Git\n"
        "Core Concepts: System Design, Microservices, REST APIs, GraphQL, TDD, Agile, Scrum\n\n"
        "PROFESSIONAL EXPERIENCE\n"
        "Senior Software Engineer | FinTech Cloud Corp (2021 - Present)\n"
        "- Architected high-concurrency payment processing microservice handling over 2M+ daily active transactions.\n"
        "- Reduced API response latency by 65% through Redis caching and PostgreSQL indexing.\n"
        "- Led cross-functional collaboration of 8 engineers and mentored junior developers in clean architecture.\n\n"
        "Software Engineer | NextGen Apps (2018 - 2021)\n"
        "- Built interactive client dashboards using React, TypeScript, and Tailwind CSS.\n"
        "- Automated end-to-end CI/CD pipelines using GitHub Actions and Docker, reducing deployment time by 40%.\n\n"
        "EDUCATION\n"
        "Bachelor of Science in Computer Science, Stanford University (2018)\n\n"
        "CERTIFICATIONS\n"
        "- AWS Certified Solutions Architect - Associate\n"
    )

    pdf_bytes = generate_sample_pdf(resume_text)
    assert len(pdf_bytes) > 500, "Sample PDF was not generated properly"

    # -------------------------------------------------------------
    # Test 1: Upload and Automatic Extraction
    # -------------------------------------------------------------
    print("\n[Test 1] Uploading Resume PDF & Triggering Automated Extraction...")
    upload_res = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("Alex_Morgan_Resume_2026.pdf", pdf_bytes, "application/pdf")},
        data={"is_primary": "true"},
        headers=headers,
    )
    assert upload_res.status_code == 201, f"Upload failed: {upload_res.text}"
    resume_data = upload_res.json()
    resume_id = resume_data["id"]

    assert resume_data["original_filename"] == "Alex_Morgan_Resume_2026.pdf"
    assert resume_data["upload_status"] == "parsed"
    assert resume_data["is_primary"] is True
    print(f" PASS: Resume uploaded and parsed successfully (ID: {resume_id})")

    # -------------------------------------------------------------
    # Test 2: Verify Extracted Skills & Structured Data
    # -------------------------------------------------------------
    print("\n[Test 2] Verifying AI-Extracted Skills and Entities...")
    skills = resume_data.get("skills", {})
    langs = skills.get("programming_languages", [])
    frameworks = skills.get("frameworks_and_tools", [])
    soft = skills.get("soft_skills", [])

    print(f"  - Extracted Languages ({len(langs)}): {langs}")
    print(f"  - Extracted Frameworks ({len(frameworks)}): {frameworks}")
    print(f"  - Extracted Soft Skills ({len(soft)}): {soft}")
    print(f"  - Parsed Experience: {resume_data['experience_years']} Years")
    print(f"  - ATS Readability Score: {resume_data['ats_score']}/100")
    print(f"  - Detected Target Role: {resume_data['detected_role']}")

    assert "Python" in langs, "Python should be extracted"
    assert "TypeScript" in langs, "TypeScript should be extracted"
    assert "React" in frameworks, "React should be extracted"
    assert "Docker" in frameworks, "Docker should be extracted"
    assert "PostgreSQL" in frameworks, "PostgreSQL should be extracted"
    assert resume_data["experience_years"] >= 5.0, "Experience should be >= 5 years"
    assert resume_data["ats_score"] >= 80.0, "ATS score should be high for this structured resume"
    print(" PASS: All skills and entities parsed with high precision")

    # -------------------------------------------------------------
    # Test 3: Dedicated Text Extraction API (/resumes/{id}/extract-text)
    # -------------------------------------------------------------
    print("\n[Test 3] Testing Text Extraction Endpoint (/resumes/{id}/extract-text)...")
    text_res = client.post(f"/api/v1/resumes/{resume_id}/extract-text", headers=headers)
    assert text_res.status_code == 200, f"Extract text failed: {text_res.text}"
    text_data = text_res.json()
    assert text_data["word_count"] > 50
    assert "Alex Morgan" in text_data["raw_text"]
    print(f" PASS: Extracted text verified ({text_data['word_count']} words, preview: '{text_data['extracted_text_preview'][:60]}...')")

    # -------------------------------------------------------------
    # Test 4: Dedicated Skill Extraction API (/resumes/{id}/extract-skills)
    # -------------------------------------------------------------
    print("\n[Test 4] Testing Skill Extraction Endpoint (/resumes/{id}/extract-skills)...")
    skill_res = client.post(f"/api/v1/resumes/{resume_id}/extract-skills", headers=headers)
    assert skill_res.status_code == 200, f"Extract skills failed: {skill_res.text}"
    skill_data = skill_res.json()
    assert len(skill_data["skills"]["all_skills"]) >= 8
    print(f" PASS: Dedicated skill endpoint returned {len(skill_data['skills']['all_skills'])} distinct skills")

    # -------------------------------------------------------------
    # Test 5: Candidate Profile Sync
    # -------------------------------------------------------------
    print("\n[Test 5] Verifying Candidate Profile Synchronization...")
    profile_res = client.get("/api/v1/users/me", headers=headers)
    assert profile_res.status_code == 200
    user_info = profile_res.json()
    cand_profile = user_info.get("candidate_profile") or {}
    print(f"  - Profile Skills: {cand_profile.get('skills')}")
    print(f"  - Profile Experience: {cand_profile.get('experience_years')} years")
    assert "Python" in (cand_profile.get("skills") or "")
    assert cand_profile.get("experience_years", 0) >= 5
    print(" PASS: Candidate profile synchronized automatically with extracted resume data")

    # -------------------------------------------------------------
    # Test 6: Security & Access Control (RBAC)
    # -------------------------------------------------------------
    print("\n[Test 6] Testing Security: Preventing Cross-Candidate Resume Access...")
    # Register a second candidate
    second_reg = client.post("/api/v1/auth/register", json={
        "full_name": "Bob Candidate",
        "email": "bob.candidate@smarthire.ai",
        "phone_number": "+15550200",
        "password": "CandidatePass123!",
        "confirm_password": "CandidatePass123!",
        "role": "candidate",
    })
    assert second_reg.status_code == 201

    second_login = client.post("/api/v1/auth/login", json={
        "email": "bob.candidate@smarthire.ai",
        "password": "CandidatePass123!",
    })
    second_headers = {"Authorization": f"Bearer {second_login.json()['access_token']}"}

    # Second candidate attempts to access first candidate's resume
    forbidden_get = client.get(f"/api/v1/resumes/{resume_id}", headers=second_headers)
    assert forbidden_get.status_code == 403, f"Expected 403, got {forbidden_get.status_code}"
    print(f" PASS: Cross-candidate view access blocked with 403 ('{forbidden_get.json()['detail']}')")

    forbidden_delete = client.delete(f"/api/v1/resumes/{resume_id}", headers=second_headers)
    assert forbidden_delete.status_code == 403, f"Expected 403, got {forbidden_delete.status_code}"
    print(f" PASS: Cross-candidate delete access blocked with 403 ('{forbidden_delete.json()['detail']}')")

    # -------------------------------------------------------------
    # Test 7: Error Handling (Invalid formats & Unreadable files)
    # -------------------------------------------------------------
    print("\n[Test 7] Testing Input Validation & Error Handling...")
    # 7.1 Unsupported file extension (.exe)
    invalid_file = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("malicious.exe", b"binary content", "application/octet-stream")},
        headers=headers,
    )
    assert invalid_file.status_code == 400
    print(f" PASS: Unsupported format rejected with 400 ('{invalid_file.json()['detail']}')")

    # 7.2 Empty/Scanned unreadable PDF
    empty_pdf_bytes = generate_sample_pdf("")
    unreadable_res = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("scanned_blank.pdf", empty_pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert unreadable_res.status_code == 422
    assert "readable digital text" in unreadable_res.json()["detail"].lower()
    print(f" PASS: Unreadable/scanned PDF rejected with 422 ('{unreadable_res.json()['detail'][:60]}...')")

    # -------------------------------------------------------------
    # Test 8: Resume Update / Replace Flow (/resumes/{id})
    # -------------------------------------------------------------
    print("\n[Test 8] Testing Resume Update / Replacement...")
    updated_text = (
        "Alex Morgan - Updated Profile\n"
        "Email: alex.morgan.dev@gmail.com | Phone: (555) 019-9281\n"
        "EXPERIENCE\n"
        "Staff Software Engineer with 8+ years of experience in Rust, Python, and Kubernetes.\n"
        "SKILLS\n"
        "Rust, Python, Go, Kubernetes, Terraform, GraphQL, AWS\n"
        "EDUCATION\n"
        "Master of Science in Computer Science, Stanford University (2020)\n"
    )
    updated_pdf = generate_sample_pdf(updated_text)

    replace_res = client.put(
        f"/api/v1/resumes/{resume_id}",
        files={"file": ("Alex_Morgan_Senior_Staff_2026.pdf", updated_pdf, "application/pdf")},
        headers=headers,
    )
    assert replace_res.status_code == 200, f"Replace failed: {replace_res.text}"
    updated_data = replace_res.json()
    assert updated_data["id"] == resume_id, "Record ID should remain the same (avoiding duplicates)"
    assert updated_data["original_filename"] == "Alex_Morgan_Senior_Staff_2026.pdf"
    assert "Rust" in updated_data["skills"]["programming_languages"]
    print(f" PASS: Resume replaced successfully. New skill 'Rust' extracted. ID preserved: {resume_id}")

    # -------------------------------------------------------------
    # Test 9: Set Primary Resume
    # -------------------------------------------------------------
    print("\n[Test 9] Testing Set Primary Active Resume...")
    primary_res = client.patch(f"/api/v1/resumes/{resume_id}/set-primary", headers=headers)
    assert primary_res.status_code == 200
    assert primary_res.json()["is_primary"] is True
    print(f" PASS: Set-primary endpoint succeeded")

    # -------------------------------------------------------------
    # Test 10: Download and Delete Resume
    # -------------------------------------------------------------
    print("\n[Test 10] Testing Download and Secure Delete...")
    download_res = client.get(f"/api/v1/resumes/download/{resume_id}", headers=headers)
    assert download_res.status_code == 200
    assert len(download_res.content) > 100
    print(f" PASS: Resume downloaded successfully ({len(download_res.content)} bytes)")

    delete_res = client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert delete_res.status_code == 200
    print(f" PASS: Resume deleted successfully ('{delete_res.json()['message']}')")

    # Verify deletion
    verify_del = client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert verify_del.status_code == 404
    print(" PASS: Deleted resume returns 404 Not Found")

    print("\n" + "=" * 70)
    print("ALL 10/10 RESUME UPLOAD & AI EXTRACTION TESTS PASSED!")
    print("=" * 70)


if __name__ == "__main__":
    run_resume_module_tests()

