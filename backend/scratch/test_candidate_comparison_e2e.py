"""End-to-end test suite for the Recruiter Candidate Comparison Tool."""
import sys
import os
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.user import User, UserRole
from app.models.job import JobPosting, JobApplication, ApplicationStatusHistory
from app.core.security import hash_password

client = TestClient(app)

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = ""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} — {detail}")


def login(email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    return r.json()["access_token"]


def main():
    db = SessionLocal()
    temp_user_ids = []
    temp_job_id = None
    temp_app_ids = []

    try:
        print("=== Candidate Comparison Tool E2E Tests ===")

        # 1. HTML Page check
        r_html = client.get("/recruiter-candidate-management")
        check("HTML page returns 200", r_html.status_code == 200, f"got {r_html.status_code}")
        html = r_html.text
        check("HTML contains #candidate-comparison-section", 'id="candidate-comparison-section"' in html)
        check("HTML contains #cmp-job-select", 'id="cmp-job-select"' in html)
        check("HTML contains #cmpBarChart", 'id="cmpBarChart"' in html)
        check("HTML contains #cmp-export-pdf-btn", 'id="cmp-export-pdf-btn"' in html)
        check("HTML loads Chart.js", "chart.js" in html.lower())

        # 2. Auth tokens
        rec_token = login("recruiter@techcorp.com", "RecruiterPass123!")
        cand_token = login("candidate@smarthire.ai", "CandidatePass123!")
        rec_headers = {"Authorization": f"Bearer {rec_token}"}
        cand_headers = {"Authorization": f"Bearer {cand_token}"}

        # 3. Create a temporary job posting
        job_payload = {
            "title": f"E2E Comparison Engineer {uuid.uuid4().hex[:6]}",
            "company": "TechCorp Test",
            "location": "Remote",
            "job_type": "Full-time",
            "experience_level": "Mid",
            "salary_min": 80000,
            "salary_max": 120000,
            "description": "Test role for candidate comparison E2E verification.",
            "required_skills": ["Python", "FastAPI", "React", "PostgreSQL"],
            "education_requirement": "Bachelor's in Computer Science",
            "min_experience_years": 2,
        }
        r_job = client.post("/api/v1/jobs", json=job_payload, headers=rec_headers)
        check("Recruiter creates job posting", r_job.status_code in (200, 201), f"{r_job.status_code}: {r_job.text}")
        if r_job.status_code not in (200, 201):
            return
        temp_job_id = r_job.json()["id"]

        # 4. RBAC: Candidate blocked from all 3 comparison endpoints
        r_forb1 = client.get(f"/api/v1/jobs/{temp_job_id}/applicants", headers=cand_headers)
        check("Candidate blocked (403) from GET /applicants", r_forb1.status_code == 403, f"got {r_forb1.status_code}")

        r_forb2 = client.post(
            f"/api/v1/jobs/{temp_job_id}/compare",
            json={"candidate_ids": ["dummy-id"]},
            headers=cand_headers,
        )
        check("Candidate blocked (403) from POST /compare", r_forb2.status_code == 403, f"got {r_forb2.status_code}")

        r_forb3 = client.post(
            f"/api/v1/jobs/{temp_job_id}/compare/export-pdf",
            json={"candidate_ids": ["dummy-id"]},
            headers=cand_headers,
        )
        check("Candidate blocked (403) from POST /compare/export-pdf", r_forb3.status_code == 403, f"got {r_forb3.status_code}")

        # 5. Create temporary candidate with NO resume and NO interviews (tests "Not available")
        temp_email = f"cmp_tmp_{uuid.uuid4().hex[:8]}@example.com"
        temp_user = User(
            id=str(uuid.uuid4()),
            email=temp_email,
            full_name="Temp No-Resume Candidate",
            hashed_password=hash_password("TempPass123!"),
            role=UserRole.CANDIDATE,
            is_active=True,
        )
        db.add(temp_user)
        db.commit()
        db.refresh(temp_user)
        temp_user_ids.append(temp_user.id)

        cand_user = db.query(User).filter(User.email == "candidate@smarthire.ai").first()
        assert cand_user is not None

        # Apply both candidates to the job
        app1 = JobApplication(
            id=str(uuid.uuid4()),
            job_id=temp_job_id,
            user_id=cand_user.id,
            status="Applied",
            compatibility_score=72.0,
        )
        app2 = JobApplication(
            id=str(uuid.uuid4()),
            job_id=temp_job_id,
            user_id=temp_user.id,
            status="Applied",
            compatibility_score=10.0,
        )
        db.add_all([app1, app2])
        db.commit()
        temp_app_ids.extend([app1.id, app2.id])

        # 6. GET /applicants
        r_apps = client.get(f"/api/v1/jobs/{temp_job_id}/applicants", headers=rec_headers)
        check("GET /applicants returns 200", r_apps.status_code == 200, f"{r_apps.status_code}: {r_apps.text}")
        apps_data = r_apps.json().get("applicants", [])
        check("GET /applicants returns 2 applicants", len(apps_data) == 2, f"got {len(apps_data)}")

        # 7. Validation: reject 5 candidates
        r_five = client.post(
            f"/api/v1/jobs/{temp_job_id}/compare",
            json={"candidate_ids": ["a", "b", "c", "d", "e"]},
            headers=rec_headers,
        )
        check("Rejects >4 candidates (400/422)", r_five.status_code in (400, 422), f"got {r_five.status_code}")

        # 8. POST /compare with 2 real applicants
        r_cmp = client.post(
            f"/api/v1/jobs/{temp_job_id}/compare",
            json={"candidate_ids": [cand_user.id, temp_user.id]},
            headers=rec_headers,
        )
        check("POST /compare returns 200", r_cmp.status_code == 200, f"{r_cmp.status_code}: {r_cmp.text}")
        cmp_data = r_cmp.json()
        cands = cmp_data.get("candidates", [])
        check("Comparison returns 2 candidates", len(cands) == 2, f"got {len(cands)}")

        # Check required fields & "Not available" labeling
        no_resume_entry = next((c for c in cands if c.get("candidate_id") == temp_user.id), None)
        check("Temp candidate entry present", no_resume_entry is not None)
        if no_resume_entry:
            coding_val = str(no_resume_entry.get("coding_assessment_status", "")).lower()
            check("Coding assessment clearly marked unavailable", "not available" in coding_val, f"got: {no_resume_entry.get('coding_assessment_status')}")
            check("Coding assessment listed in unavailable_fields", "Coding Assessment" in (no_resume_entry.get("unavailable_fields") or []))
            check("No-resume candidate has missing_skills listed", isinstance(no_resume_entry.get("missing_skills"), list))

        check("Summary text generated", bool(cmp_data.get("summary") or cmp_data.get("comparison_summary")))
        check("Disclaimer included", bool(cmp_data.get("disclaimer")))

        # 9. Shortlist applicant via pipeline stage endpoint
        r_short = client.patch(
            f"/api/v1/jobs/pipeline/{app1.id}/stage",
            json={"new_stage": "Shortlisted", "note": "Shortlisted from E2E comparison"},
            headers=rec_headers,
        )
        check("Shortlist transition succeeds (200)", r_short.status_code == 200, f"{r_short.status_code}: {r_short.text}")
        if r_short.status_code == 200:
            check("Stage updated to Shortlisted", r_short.json().get("current_stage") == "Shortlisted")

        # 10. Export PDF
        r_pdf = client.post(
            f"/api/v1/jobs/{temp_job_id}/compare/export-pdf",
            json={"candidate_ids": [cand_user.id, temp_user.id]},
            headers=rec_headers,
        )
        check("Export PDF returns 200", r_pdf.status_code == 200, f"{r_pdf.status_code}: {r_pdf.text[:200]}")
        check("Export PDF content-type is application/pdf", "application/pdf" in r_pdf.headers.get("content-type", ""))
        check("Export PDF starts with %PDF-1.4", r_pdf.content.startswith(b"%PDF-1.4"), f"starts with: {r_pdf.content[:16]}")
        check("Export PDF is non-empty (>500 bytes)", len(r_pdf.content) > 500, f"len={len(r_pdf.content)}")

    finally:
        # Clean up temporary rows
        try:
            if temp_app_ids:
                db.query(ApplicationStatusHistory).filter(
                    ApplicationStatusHistory.application_id.in_(temp_app_ids)
                ).delete(synchronize_session=False)
                db.query(JobApplication).filter(
                    JobApplication.id.in_(temp_app_ids)
                ).delete(synchronize_session=False)
            if temp_job_id:
                db.query(JobPosting).filter(JobPosting.id == temp_job_id).delete(synchronize_session=False)
            if temp_user_ids:
                db.query(User).filter(User.id.in_(temp_user_ids)).delete(synchronize_session=False)
            db.commit()
        except Exception as cleanup_err:
            db.rollback()
            print(f"[WARN] Cleanup error: {cleanup_err}")
        db.close()

    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
