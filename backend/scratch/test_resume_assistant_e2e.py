import os
import sys
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.resume import Resume, ResumeImprovement
from app.services.file_service import FileService
from scratch.test_resume_analysis_e2e import build_resume_pdf


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    resume_id = None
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
        # 1. Check /my-resume HTML contains assistant UI
        pg = c.get("/my-resume")
        check(
            "/my-resume serves 200 with Resume Improvement Assistant UI",
            pg.status_code == 200
            and 'id="resume-assistant-card"' in pg.text
            and 'id="btn-generate-improvements"' in pg.text
            and 'id="btn-download-improved-pdf"' in pg.text,
        )

        # 2. Login & upload a real PDF resume with weak bullet phrasing
        login = c.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        h = {"Authorization": f"Bearer {login.json()['access_token']}"}
        suf = uuid.uuid4().hex[:6]
        pdf = build_resume_pdf([
            "Neha Kulkarni",
            "neha.k@example.com | +91 9876543211",
            "Skills",
            "Python, FastAPI, SQL",
            "Experience",
            "Software Developer - ApexSoft (2023 - Present)",
            "- Worked on backend API endpoints in Python and FastAPI.",
            "- Made internal admin tools for reporting.",
            "Projects",
            "TaskTracker Web",
            "- Created a task manager application using Python and SQL.",
            "Education",
            "B.Tech Computer Science, Pune Institute of Technology, 2022",
        ])
        up = c.post(
            "/api/v1/resumes/upload",
            headers=h,
            files={"file": (f"Neha_Resume_{suf}.pdf", pdf, "application/pdf")},
            data={"is_primary": "false"},
        )
        check("Resume uploaded & parsed (201)", up.status_code == 201, up.text)
        resume_id = up.json()["id"]

        db_orig = db.query(Resume).filter(Resume.id == resume_id).first()
        orig_text_snapshot = db_orig.parsed_text
        orig_file_snapshot = db_orig.file_path

        # 3. Generate improvement suggestions for Backend Engineer
        gen = c.post(
            f"/api/v1/resumes/{resume_id}/improvements/generate",
            headers=h,
            json={"target_role": "Backend Engineer"},
        )
        check("POST /improvements/generate succeeds (200)", gen.status_code == 200, gen.text)
        gd = gen.json()
        sugs = gd["suggestions"]
        check("Weak sections identified", len(gd["weak_sections"]) >= 1, str(gd["weak_sections"]))
        check("Missing Backend keywords identified", len(gd["missing_keywords"]) >= 1, str(gd["missing_keywords"]))
        check("Before-and-after suggestions generated (summary, skills, experience, projects)", len(sugs) >= 4, str([s["section"] for s in sugs]))

        # Verify weak starter was rewritten truthfully (no fabricated percentages)
        exp_sugs = [s for s in sugs if s["section"] == "experience"]
        check(
            "Weak bullet rewritten without inventing fake '%' metrics",
            bool(exp_sugs) and "%" not in exp_sugs[0]["after_text"] and exp_sugs[0]["after_text"] != exp_sugs[0]["before_text"],
            str(exp_sugs[0] if exp_sugs else None),
        )

        # 4. Accept, Edit & Accept, Reject suggestions
        sum_sug = next(s for s in sugs if s["section"] == "summary")
        custom_summary = "Backend Engineer skilled in Python, FastAPI, and SQL focused on reliable API delivery."
        r_edit = c.patch(
            f"/api/v1/resumes/{resume_id}/improvements/{sum_sug['id']}",
            headers=h,
            json={"status": "accepted", "edited_text": custom_summary},
        )
        check("Edit & Accept suggestion persisted (200)", r_edit.status_code == 200 and r_edit.json()["accepted_count"] == 1)

        if exp_sugs:
            r_acc = c.patch(
                f"/api/v1/resumes/{resume_id}/improvements/{exp_sugs[0]['id']}",
                headers=h,
                json={"status": "accepted"},
            )
            check("Accept suggestion persisted (200)", r_acc.status_code == 200 and r_acc.json()["accepted_count"] == 2)

        sk_sug = next((s for s in sugs if s["section"] == "skills"), None)
        if sk_sug:
            r_rej = c.patch(
                f"/api/v1/resumes/{resume_id}/improvements/{sk_sug['id']}",
                headers=h,
                json={"status": "rejected"},
            )
            check("Reject suggestion persisted (200)", r_rej.status_code == 200 and r_rej.json()["rejected_count"] == 1)

        # 5. Verify persistence via GET
        get_imp = c.get(f"/api/v1/resumes/{resume_id}/improvements", headers=h)
        check("GET /improvements returns persisted decisions", get_imp.status_code == 200 and get_imp.json()["accepted_count"] >= 1)

        # 6. Download improved PDF resume and verify it contains edited summary
        dl = c.get(f"/api/v1/resumes/{resume_id}/improvements/download-pdf", headers=h)
        check(
            "Download improved PDF returns valid PDF bytes",
            dl.status_code == 200 and dl.headers.get("content-type", "").startswith("application/pdf") and dl.content.startswith(b"%PDF-1.4"),
            f"status={dl.status_code} ct={dl.headers.get('content-type')}",
        )
        check("Improved PDF contains candidate's accepted edited summary", b"reliable API delivery" in dl.content)

        # 7. Verify ORIGINAL resume file and text are 100% preserved untouched
        db.expire_all()
        db_after = db.query(Resume).filter(Resume.id == resume_id).first()
        check(
            "Original resume text & file preserved untouched",
            db_after.parsed_text == orig_text_snapshot and db_after.file_path == orig_file_snapshot and os.path.exists(orig_file_snapshot),
        )

    finally:
        if resume_id:
            db.query(ResumeImprovement).filter(ResumeImprovement.resume_id == resume_id).delete(synchronize_session=False)
            row = db.query(Resume).filter(Resume.id == resume_id).first()
            if row:
                FileService.delete_file(row.file_path)
                db.delete(row)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
