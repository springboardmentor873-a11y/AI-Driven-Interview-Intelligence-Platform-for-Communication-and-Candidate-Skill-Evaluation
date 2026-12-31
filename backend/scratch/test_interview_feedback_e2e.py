"""End-to-end test suite for the Interview Feedback Management System."""
import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal, init_db
from app.models.feedback import InterviewFeedback
from app.models.job import JobApplication, JobPosting
from app.models.user import User, UserRole
from app.core.security import hash_password

init_db()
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
    temp_job_id = None
    temp_app_id = None
    temp_recruiter_id = None
    temp_fb_ids = []

    try:
        print("=== Interview Feedback Management System E2E Tests ===")

        # 1. HTML checks
        r_html = client.get("/recruiter-candidate-management")
        check("HTML returns 200", r_html.status_code == 200)
        html = r_html.text
        for el in [
            'id="interview-feedback-section"',
            'id="fb-candidate-select"',
            'id="fb-score-technical"',
            'id="fb-score-communication"',
            'id="fb-score-problem"',
            'id="fb-score-domain"',
            'id="fb-score-project"',
            'id="fb-observations"',
            'id="fb-strengths"',
            'id="fb-improvements"',
            'id="fb-export-pdf-btn"',
            'id="fb-history-list"',
        ]:
            check(f"HTML contains {el}", el in html)

        # 2. Authenticate recruiter, admin, candidate
        rec_token = login("recruiter@techcorp.com", "RecruiterPass123!")
        admin_token = login("admin@smarthire.ai", "AdminPass123!")
        cand_token = login("candidate@smarthire.ai", "CandidatePass123!")
        rec_h = {"Authorization": f"Bearer {rec_token}"}
        admin_h = {"Authorization": f"Bearer {admin_token}"}
        cand_h = {"Authorization": f"Bearer {cand_token}"}

        # 3. Create an unrelated second recruiter to test strict authorization isolation
        other_email = f"other_rec_{uuid.uuid4().hex[:8]}@example.com"
        other_rec = User(
            id=str(uuid.uuid4()),
            email=other_email,
            full_name="Other Recruiter",
            hashed_password=hash_password("OtherPass123!"),
            role=UserRole.RECRUITER,
            is_active=True,
        )
        db.add(other_rec)
        db.commit()
        temp_recruiter_id = other_rec.id
        other_token = login(other_email, "OtherPass123!")
        other_h = {"Authorization": f"Bearer {other_token}"}

        cand_user = db.query(User).filter(User.email == "candidate@smarthire.ai").first()
        assert cand_user is not None

        # 4. Recruiter creates a job and candidate applies
        r_job = client.post(
            "/api/v1/jobs",
            json={
                "title": f"Feedback Test Engineer {uuid.uuid4().hex[:6]}",
                "company": "TechCorp",
                "location": "Remote",
                "job_type": "Full-Time",
                "description": "Role for testing interview feedback management.",
                "required_skills": ["Python", "FastAPI"],
            },
            headers=rec_h,
        )
        check("Recruiter creates job posting", r_job.status_code == 201, r_job.text)
        temp_job_id = r_job.json()["id"]

        app_row = JobApplication(
            id=str(uuid.uuid4()),
            user_id=cand_user.id,
            job_id=temp_job_id,
            status="Interview Scheduled",
            compatibility_score=80.0,
        )
        db.add(app_row)
        db.commit()
        temp_app_id = app_row.id

        # 5. Candidate blocked from feedback endpoints (403)
        r_c1 = client.get("/api/v1/feedback/candidates", headers=cand_h)
        check("Candidate blocked (403) from GET /feedback/candidates", r_c1.status_code == 403)
        r_c2 = client.get(f"/api/v1/feedback/candidate/{cand_user.id}?job_id={temp_job_id}", headers=cand_h)
        check("Candidate blocked (403) from GET /feedback/candidate/{id}", r_c2.status_code == 403)
        r_c3 = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "technical_knowledge": 8,
                "communication": 8,
                "problem_solving": 8,
                "domain_knowledge": 8,
                "project_understanding": 8,
            },
            headers=cand_h,
        )
        check("Candidate blocked (403) from POST /feedback", r_c3.status_code == 403)

        # 6. Cross-recruiter isolation (403)
        r_o1 = client.get(f"/api/v1/feedback/candidate/{cand_user.id}?job_id={temp_job_id}", headers=other_h)
        check("Unrelated recruiter blocked (403) from viewing feedback", r_o1.status_code == 403, f"got {r_o1.status_code}")
        r_o2 = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "technical_knowledge": 6,
                "communication": 6,
                "problem_solving": 6,
                "domain_knowledge": 6,
                "project_understanding": 6,
            },
            headers=other_h,
        )
        check("Unrelated recruiter blocked (403) from submitting feedback", r_o2.status_code == 403, f"got {r_o2.status_code}")

        # 7. Validation checks: out-of-range scores and invalid recommendation
        r_bad_score = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "technical_knowledge": 11,
                "communication": 8,
                "problem_solving": 8,
                "domain_knowledge": 8,
                "project_understanding": 8,
            },
            headers=rec_h,
        )
        check("Score >10 rejected (422)", r_bad_score.status_code == 422, f"got {r_bad_score.status_code}")

        r_low_score = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "technical_knowledge": 0,
                "communication": 8,
                "problem_solving": 8,
                "domain_knowledge": 8,
                "project_understanding": 8,
            },
            headers=rec_h,
        )
        check("Score <1 rejected (422)", r_low_score.status_code == 422, f"got {r_low_score.status_code}")

        r_bad_rec = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "recommendation": "Maybe Later",
                "technical_knowledge": 7,
                "communication": 7,
                "problem_solving": 7,
                "domain_knowledge": 7,
                "project_understanding": 7,
            },
            headers=rec_h,
        )
        check("Invalid recommendation rejected (422)", r_bad_rec.status_code == 422, f"got {r_bad_rec.status_code}")

        # 8. Authorized recruiter lists candidate in their recruitment process
        r_list = client.get("/api/v1/feedback/candidates", headers=rec_h)
        check("GET /feedback/candidates returns 200", r_list.status_code == 200)
        listed = r_list.json().get("candidates", [])
        check(
            "Candidate+job appears in authorized list",
            any(x["candidate_id"] == cand_user.id and x["job_id"] == temp_job_id for x in listed),
        )

        # 9. Multiple independent interviewers submit feedback
        r_fb1 = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "application_id": temp_app_id,
                "interview_round": "Technical Round 1",
                "recommendation": "Hire",
                "technical_knowledge": 8,
                "communication": 7,
                "problem_solving": 8,
                "domain_knowledge": 6,
                "project_understanding": 9,
                "observations": "Solid FastAPI and REST architecture knowledge.",
                "strengths": ["Clean API design", "Strong project ownership"],
                "improvement_areas": ["Distributed caching"],
            },
            headers=rec_h,
        )
        check("Interviewer 1 submits feedback (201)", r_fb1.status_code == 201, r_fb1.text)
        fb1_id = r_fb1.json()["id"]
        temp_fb_ids.append(fb1_id)
        check("Interviewer 1 overall score = 7.6", r_fb1.json()["overall_score"] == 7.6, f"got {r_fb1.json()['overall_score']}")

        # Admin acts as second independent interviewer
        r_fb2 = client.post(
            "/api/v1/feedback",
            json={
                "candidate_id": cand_user.id,
                "job_id": temp_job_id,
                "application_id": temp_app_id,
                "interview_round": "System Design Round",
                "recommendation": "Strong Hire",
                "technical_knowledge": 10,
                "communication": 9,
                "problem_solving": 8,
                "domain_knowledge": 8,
                "project_understanding": 9,
                "observations": "Excellent trade-off analysis and clear communication.",
                "strengths": ["Strong project ownership", "Clear architecture thinking"],
                "improvement_areas": ["Observability metrics"],
            },
            headers=admin_h,
        )
        check("Interviewer 2 submits independent feedback (201)", r_fb2.status_code == 201, r_fb2.text)
        fb2_id = r_fb2.json()["id"]
        temp_fb_ids.append(fb2_id)
        check("Interviewer 2 overall score = 8.8", r_fb2.json()["overall_score"] == 8.8, f"got {r_fb2.json()['overall_score']}")

        # 10. Consolidated report calculations
        r_rep = client.get(f"/api/v1/feedback/candidate/{cand_user.id}/consolidated?job_id={temp_job_id}", headers=rec_h)
        check("GET consolidated report returns 200", r_rep.status_code == 200, r_rep.text)
        rep = r_rep.json()
        check("total_submissions == 2", rep["total_submissions"] == 2, f"got {rep['total_submissions']}")
        check("unique_interviewers == 2", rep["unique_interviewers"] == 2, f"got {rep['unique_interviewers']}")
        check("consolidated_score == 8.2", rep["consolidated_score"] == 8.2, f"got {rep['consolidated_score']}")
        check("Tech avg == 9.0", rep["category_averages"]["technical_knowledge"]["average"] == 9.0)
        check("Comm avg == 8.0", rep["category_averages"]["communication"]["average"] == 8.0)
        check("Domain avg == 7.0", rep["category_averages"]["domain_knowledge"]["average"] == 7.0)
        check("Strengths deduplicated (3 unique)", len(rep["consolidated_strengths"]) == 3, f"got {rep['consolidated_strengths']}")
        check("Recommendation breakdown accurate", rep["recommendation_breakdown"]["Hire"] == 1 and rep["recommendation_breakdown"]["Strong Hire"] == 1)
        check("previous_feedback has 2 items", len(rep["previous_feedback"]) == 2)

        # 11. Ownership: Recruiter 1 cannot edit/delete Interviewer 2's entry
        r_edit_other = client.put(
            f"/api/v1/feedback/{fb2_id}",
            json={"technical_knowledge": 1},
            headers=rec_h,
        )
        check("Cannot edit another interviewer's feedback (403)", r_edit_other.status_code == 403)
        r_del_other = client.delete(f"/api/v1/feedback/{fb2_id}", headers=rec_h)
        check("Cannot delete another interviewer's feedback (403)", r_del_other.status_code == 403)

        # Recruiter 1 can edit own entry
        r_edit_own = client.put(
            f"/api/v1/feedback/{fb1_id}",
            json={"domain_knowledge": 8},
            headers=rec_h,
        )
        check("Can edit own feedback (200)", r_edit_own.status_code == 200)
        check("Recalculated overall score = 8.0", r_edit_own.json()["overall_score"] == 8.0, f"got {r_edit_own.json()['overall_score']}")

        # 12. Download Consolidated Feedback PDF
        r_pdf = client.get(f"/api/v1/feedback/candidate/{cand_user.id}/export-pdf?job_id={temp_job_id}", headers=rec_h)
        check("Export PDF returns 200", r_pdf.status_code == 200)
        check("Export PDF content-type is application/pdf", "application/pdf" in r_pdf.headers.get("content-type", ""))
        check("Export PDF starts with %PDF-1.4", r_pdf.content.startswith(b"%PDF-1.4"))
        check("Export PDF is non-empty (>800 bytes)", len(r_pdf.content) > 800, f"len={len(r_pdf.content)}")

        # 13. Delete own feedback entry
        r_del = client.delete(f"/api/v1/feedback/{fb1_id}", headers=rec_h)
        check("Delete own feedback succeeds (200)", r_del.status_code == 200)
        temp_fb_ids.remove(fb1_id)

    finally:
        try:
            if temp_fb_ids:
                db.query(InterviewFeedback).filter(InterviewFeedback.id.in_(temp_fb_ids)).delete(synchronize_session=False)
            if temp_app_id:
                db.query(JobApplication).filter(JobApplication.id == temp_app_id).delete(synchronize_session=False)
            if temp_job_id:
                db.query(JobPosting).filter(JobPosting.id == temp_job_id).delete(synchronize_session=False)
            if temp_recruiter_id:
                db.query(User).filter(User.id == temp_recruiter_id).delete(synchronize_session=False)
            db.commit()
        except Exception as e:
            db.rollback()
            print(f"[WARN] Cleanup error: {e}")
        db.close()

    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
