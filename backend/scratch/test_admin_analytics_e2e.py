"""End-to-end test suite for the Admin Platform Analytics Dashboard."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.interview import InterviewSession
from app.models.job import JobApplication, JobPosting
from app.models.user import AccountStatus, User, UserRole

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
    try:
        print("=== Admin Platform Analytics Dashboard E2E Tests ===")

        # 1. HTML checks
        r_dash = client.get("/admin-dashboard")
        check("/admin-dashboard links to /admin-analytics", 'href="/admin-analytics"' in r_dash.text)

        r_html = client.get("/admin-analytics")
        check("/admin-analytics returns 200", r_html.status_code == 200)
        html = r_html.text
        for el in [
            "chart-registrations",
            "chart-distribution",
            "chart-jobs",
            "chart-applications",
            "chart-interviews",
            "chart-activity",
            "pa-start-date",
            "pa-end-date",
            "pa-granularity",
            "pa-export-csv",
            "pa-export-pdf",
            "kpi-total-users",
            "kpi-mock-iv",
            "kpi-rec-iv",
        ]:
            check(f"HTML contains #{el}", f'id="{el}"' in html)

        # 2. Auth & RBAC
        admin_h = {"Authorization": f"Bearer {login('admin@smarthire.ai', 'AdminPass123!')}"}
        cand_h = {"Authorization": f"Bearer {login('candidate@smarthire.ai', 'CandidatePass123!')}"}
        rec_h = {"Authorization": f"Bearer {login('recruiter@techcorp.com', 'RecruiterPass123!')}"}

        for role_name, hdr in [("Candidate", cand_h), ("Recruiter", rec_h)]:
            check(f"{role_name} blocked (403) from GET /admin/analytics",
                  client.get("/api/v1/admin/analytics", headers=hdr).status_code == 403)
            check(f"{role_name} blocked (403) from export-csv",
                  client.get("/api/v1/admin/analytics/export-csv", headers=hdr).status_code == 403)
            check(f"{role_name} blocked (403) from export-pdf",
                  client.get("/api/v1/admin/analytics/export-pdf", headers=hdr).status_code == 403)

        # 3. Verify exact DB counts (no dummy statistics)
        db_total_users = db.query(User).count()
        db_cands = db.query(User).filter(User.role == UserRole.CANDIDATE.value).count()
        db_recs = db.query(User).filter(User.role == UserRole.RECRUITER.value).count()
        db_admins = db.query(User).filter(User.role == UserRole.ADMIN.value).count()
        db_active = db.query(User).filter(User.account_status == AccountStatus.ACTIVE.value).count()
        db_jobs = db.query(JobPosting).count()
        db_active_jobs = db.query(JobPosting).filter(JobPosting.is_active.is_(True)).count()
        db_apps = db.query(JobApplication).count()
        db_mock_done = db.query(InterviewSession).filter(InterviewSession.status == "completed").count()
        db_rec_done = db.query(JobApplication).filter(JobApplication.status.in_(["Interview Completed", "Selected"])).count()

        for gran in ("daily", "weekly", "monthly"):
            r = client.get(f"/api/v1/admin/analytics?granularity={gran}", headers=admin_h)
            check(f"GET /admin/analytics?granularity={gran} returns 200", r.status_code == 200)
            data = r.json()
            k = data["kpis"]
            if gran == "daily":
                check("total_users matches DB", k["total_users"] == db_total_users, f"{k['total_users']} != {db_total_users}")
                check("total_candidates matches DB", k["total_candidates"] == db_cands)
                check("total_recruiters matches DB", k["total_recruiters"] == db_recs)
                check("total_admins matches DB", k["total_admins"] == db_admins)
                check("active_users matches DB", k["active_users"] == db_active)
                check("total_job_postings matches DB", k["total_job_postings"] == db_jobs)
                check("active_job_postings matches DB", k["active_job_postings"] == db_active_jobs)
                check("total_applications matches DB", k["total_applications"] == db_apps)
                check("completed mock interviews matches DB", k["total_completed_mock_interviews"] == db_mock_done)
                check("completed recruiter interviews matches DB", k["total_completed_recruiter_interviews"] == db_rec_done)
            t = data["trends"]
            check(f"{gran} labels length matches series", len(t["labels"]) == len(t["user_registrations"]) == len(t["user_activity"]))

        # 4. CSV Export
        r_csv = client.get("/api/v1/admin/analytics/export-csv?granularity=weekly", headers=admin_h)
        check("CSV export returns 200", r_csv.status_code == 200)
        check("CSV content-type is text/csv", "text/csv" in r_csv.headers.get("content-type", ""))
        check("CSV contains SmartHire AI header", "SmartHire AI - Platform Analytics Report" in r_csv.text)

        # 5. PDF Export
        r_pdf = client.get("/api/v1/admin/analytics/export-pdf?granularity=monthly", headers=admin_h)
        check("PDF export returns 200", r_pdf.status_code == 200)
        check("PDF content-type is application/pdf", "application/pdf" in r_pdf.headers.get("content-type", ""))
        check("PDF starts with %PDF-1.4", r_pdf.content.startswith(b"%PDF-1.4"))
        check("PDF is non-empty (>600 bytes)", len(r_pdf.content) > 600, f"len={len(r_pdf.content)}")
    finally:
        db.close()

    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
