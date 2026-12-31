import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.job import JobPosting, JobApplication, ApplicationStatusHistory


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    job_id = None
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
        rec_h = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': 'recruiter@techcorp.com', 'password': 'RecruiterPass123!'}).json()['access_token']}"}
        cand_h = {"Authorization": f"Bearer {c.post('/api/v1/auth/login', json={'email': 'candidate@smarthire.ai', 'password': 'CandidatePass123!'}).json()['access_token']}"}

        # 1. Verify /recruiter-dashboard serves Kanban HTML
        pg = c.get("/recruiter-dashboard")
        check(
            "/recruiter-dashboard serves 200 with Kanban board & history modal",
            pg.status_code == 200 and 'id="rp-kanban-board"' in pg.text and 'id="rp-history-modal"' in pg.text,
        )

        # 2. Candidate blocked from pipeline API
        check("Candidate GET /jobs/pipeline blocked (403)", c.get("/api/v1/jobs/pipeline", headers=cand_h).status_code == 403)

        # 3. Create job & candidate applies
        j = c.post("/api/v1/jobs", headers=rec_h, json={
            "title": "Pipeline Test Engineer",
            "company": "HireFlow Inc",
            "location": "Remote",
            "job_type": "Full-Time",
            "domain": "Backend Engineer",
            "required_skills": ["Python", "FastAPI"],
        })
        check("Recruiter creates job posting (201)", j.status_code == 201, j.text)
        job_id = j.json()["id"]

        ap = c.post(f"/api/v1/jobs/{job_id}/apply", headers=cand_h, json={"cover_note": "Testing pipeline"})
        check("Candidate applies (initial stage = Applied)", ap.status_code == 201 and ap.json()["status"] == "Applied", ap.text)
        app_id = ap.json()["id"]

        # 4. Pipeline returns all 8 stages with exact count
        pl = c.get(f"/api/v1/jobs/pipeline?job_id={job_id}", headers=rec_h)
        pd = pl.json()
        stage_names = [s["stage"] for s in pd["stages"]]
        expected_stages = [
            "Applied", "Resume Screening", "Shortlisted", "Assessment Pending",
            "Interview Scheduled", "Interview Completed", "Selected", "Rejected",
        ]
        check("All 8 exact stages returned", stage_names == expected_stages, str(stage_names))
        check("Applied stage shows count=1", pd["stages"][0]["count"] == 1)

        # 5. Invalid workflow jump (Applied -> Selected) blocked
        bad = c.patch(f"/api/v1/jobs/pipeline/{app_id}/stage", headers=rec_h, json={"new_stage": "Selected"})
        check("Invalid skip (Applied -> Selected) blocked (400)", bad.status_code == 400, f"got {bad.status_code}")

        # 6. Walk valid workflow through to Selected
        valid_path = [
            "Resume Screening",
            "Shortlisted",
            "Assessment Pending",
            "Interview Scheduled",
            "Interview Completed",
            "Selected",
        ]
        for st in valid_path:
            mv = c.patch(f"/api/v1/jobs/pipeline/{app_id}/stage", headers=rec_h, json={"new_stage": st, "note": f"Advanced to {st}"})
            check(f"Valid move -> {st}", mv.status_code == 200 and mv.json()["current_stage"] == st, mv.text)

        # 7. Terminal stage guard (Selected -> Rejected) blocked
        term = c.patch(f"/api/v1/jobs/pipeline/{app_id}/stage", headers=rec_h, json={"new_stage": "Rejected"})
        check("Terminal stage guard (Selected -> Rejected) blocked (400)", term.status_code == 400)

        # 8. Internal note saved & full history recorded with recruiter name + timestamps
        nt = c.post(f"/api/v1/jobs/pipeline/{app_id}/notes", headers=rec_h, json={"note": "Strong system design communication."})
        check("Internal note saved (200)", nt.status_code == 200 and "Strong system design" in nt.json()["internal_notes"])

        hist = c.get(f"/api/v1/jobs/pipeline/{app_id}/history", headers=rec_h).json()
        # 1 initial apply + 6 moves + 1 note = 8 history entries
        check("Complete status history preserved (8 entries)", len(hist["history"]) == 8, f"got {len(hist['history'])}")
        check("History records responsible recruiter & timestamp", all(h["changed_at"] for h in hist["history"]) and any(h["recruiter_id"] for h in hist["history"]))

        # 9. Search & stage filter
        sf = c.get("/api/v1/jobs/pipeline?search=Pipeline+Test&stage=Selected", headers=rec_h).json()
        selected_col = next(s for s in sf["stages"] if s["stage"] == "Selected")
        check("Search + stage filter returns moved candidate in Selected", selected_col["count"] == 1)

    finally:
        if job_id:
            app_ids = [a.id for a in db.query(JobApplication).filter(JobApplication.job_id == job_id).all()]
            if app_ids:
                db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id.in_(app_ids)).delete(synchronize_session=False)
                db.query(JobApplication).filter(JobApplication.id.in_(app_ids)).delete(synchronize_session=False)
            db.query(JobPosting).filter(JobPosting.id == job_id).delete(synchronize_session=False)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
