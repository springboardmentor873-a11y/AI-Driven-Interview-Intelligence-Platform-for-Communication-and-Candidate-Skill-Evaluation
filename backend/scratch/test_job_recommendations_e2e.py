import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.job import JobPosting, SavedJob, JobApplication


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    job_ids = []
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        # Logins
        rec_h = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': 'recruiter@techcorp.com', 'password': 'RecruiterPass123!'}).json()['access_token']}"}
        cand_h = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': 'candidate@smarthire.ai', 'password': 'CandidatePass123!'}).json()['access_token']}"}

        # 1. Verify dashboard HTML has Recommended Jobs section
        pg = c.get("/candidate-dashboard")
        check(
            "/candidate-dashboard serves 200 with Recommended Jobs widget",
            pg.status_code == 200
            and 'id="recommended-jobs-section"' in pg.text
            and 'id="job-filter-location"' in pg.text
            and 'id="job-filter-type"' in pg.text,
        )

        # 2. RBAC: Candidate cannot create job posting
        deny = c.post("/api/v1/jobs", headers=cand_h, json={
            "title": "Unauthorized Job",
            "company": "FakeCo",
            "location": "Remote",
        })
        check("Candidate POST /jobs blocked (403)", deny.status_code == 403, f"got {deny.status_code}")

        # 3. Recruiter creates 2 job postings
        j1 = c.post("/api/v1/jobs", headers=rec_h, json={
            "title": "Python FastAPI Backend Engineer",
            "company": "TechCorp AI",
            "location": "Remote",
            "job_type": "Remote",
            "domain": "Backend Engineer",
            "description": "Build scalable FastAPI & PostgreSQL microservices.",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "education_required": "Bachelor's",
            "experience_min_years": 1,
            "experience_max_years": 6,
            "salary_min": 80000,
            "salary_max": 120000,
        })
        check("Recruiter creates matching job (201)", j1.status_code == 201, j1.text)
        jid1 = j1.json()["id"]
        job_ids.append(jid1)

        j2 = c.post("/api/v1/jobs", headers=rec_h, json={
            "title": "COBOL Mainframe Specialist",
            "company": "LegacyBank",
            "location": "Chennai",
            "job_type": "Full-Time",
            "domain": "Mainframe Systems",
            "required_skills": ["COBOL", "JCL", "DB2", "IMS"],
            "education_required": "Master's",
            "experience_min_years": 8,
            "experience_max_years": 15,
            "salary_min": 50000,
            "salary_max": 70000,
        })
        check("Recruiter creates mismatched job (201)", j2.status_code == 201, j2.text)
        jid2 = j2.json()["id"]
        job_ids.append(jid2)

        # 4. Deterministic AI recommendations
        r1 = c.get("/api/v1/jobs/recommendations", headers=cand_h)
        r2 = c.get("/api/v1/jobs/recommendations", headers=cand_h)
        check("GET /jobs/recommendations succeeds (200)", r1.status_code == 200, r1.text)
        recs1 = {j["id"]: j for j in r1.json()["jobs"]}
        recs2 = {j["id"]: j for j in r2.json()["jobs"]}
        s1 = recs1[jid1]["compatibility_score"]
        s2 = recs1[jid2]["compatibility_score"]
        check("Matching job scores significantly higher than mismatched job", s1 > s2, f"matching={s1} vs mismatched={s2}")
        check("Scores are deterministic (identical across repeated calls)", s1 == recs2[jid1]["compatibility_score"] and s2 == recs2[jid2]["compatibility_score"])
        check("Missing skills reported accurately on mismatched job", "COBOL" in recs1[jid2]["missing_skills"], str(recs1[jid2]["missing_skills"]))

        # 5. Filters (location, salary_min, experience_max, job_type)
        rf = c.get("/api/v1/jobs/recommendations?location=Remote&salary_min=90000&experience_max=3&job_type=Remote", headers=cand_h)
        rf_ids = [j["id"] for j in rf.json()["jobs"]]
        check("Filters return matching job and exclude mismatched job", jid1 in rf_ids and jid2 not in rf_ids, str(rf_ids))

        # 6. Save & Unsave
        sv = c.post(f"/api/v1/jobs/{jid1}/save", headers=cand_h)
        saved_list = c.get("/api/v1/jobs/my/saved", headers=cand_h).json()
        check("Save job persists in /my/saved", sv.status_code == 200 and any(j["id"] == jid1 for j in saved_list))
        c.delete(f"/api/v1/jobs/{jid1}/save", headers=cand_h)
        saved_after = c.get("/api/v1/jobs/my/saved", headers=cand_h).json()
        check("Unsave job removes from /my/saved", all(j["id"] != jid1 for j in saved_after))

        # 7. Apply & duplicate guard
        ap = c.post(f"/api/v1/jobs/{jid1}/apply", headers=cand_h, json={"cover_note": "Excited to contribute!"})
        dup = c.post(f"/api/v1/jobs/{jid1}/apply", headers=cand_h, json={})
        apps = c.get("/api/v1/jobs/my/applications", headers=cand_h).json()
        check("Apply succeeds and persists in /my/applications", ap.status_code == 201 and any(a["job_id"] == jid1 for a in apps))
        check("Duplicate apply blocked (400)", dup.status_code == 400)

        # 8. Recruiter Edit & Delete
        ed = c.put(f"/api/v1/jobs/{jid2}", headers=rec_h, json={"title": "COBOL Specialist (Updated)"})
        check("Recruiter edit job succeeds (200)", ed.status_code == 200 and ed.json()["title"] == "COBOL Specialist (Updated)")
        dl = c.delete(f"/api/v1/jobs/{jid2}", headers=rec_h)
        check("Recruiter delete job succeeds (200)", dl.status_code == 200)
        job_ids.remove(jid2)

        print(f"\nCompatibility Check: Python/FastAPI Job = {s1}% | COBOL Job = {s2}%")

    finally:
        if job_ids:
            db.query(SavedJob).filter(SavedJob.job_id.in_(job_ids)).delete(synchronize_session=False)
            db.query(JobApplication).filter(JobApplication.job_id.in_(job_ids)).delete(synchronize_session=False)
            db.query(JobPosting).filter(JobPosting.id.in_(job_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
