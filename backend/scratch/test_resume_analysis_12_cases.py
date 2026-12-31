import os
import sys
import json
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.resume import Resume
from app.models.profile import CandidateProfile
from app.models.interview import InterviewSession
from app.services.file_service import FileService
from scratch.test_resume_analysis_e2e import build_resume_pdf


def main():
    init_db()
    client = TestClient(app)
    db = SessionLocal()
    resume_ids = []
    session_ids = []
    results = []

    def record(tc: str, passed: bool, detail: str):
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] {tc}: {detail}")
        results.append((tc, passed, detail))

    try:
        # Login as seeded candidate
        login_res = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login_res.status_code == 200, login_res.text
        token = login_res.json()["access_token"]
        user_id = login_res.json()["user"]["id"]
        headers = {"Authorization": f"Bearer {token}"}

        suffix = uuid.uuid4().hex[:6]
        fn1 = f"Meera_Nair_Resume_{suffix}.pdf"
        fn2 = f"Kabir_Das_Resume_{suffix}.pdf"

        pdf1 = build_resume_pdf([
            "Meera Nair",
            "meera.nair@example.com | +91 9876509876 | github.com/meeranair",
            "Summary",
            "Full Stack & AI Engineer with 3 years of experience building scalable APIs and ML web applications.",
            "Skills",
            "Languages: Python, JavaScript, TypeScript, SQL",
            "Frontend: React, HTML, CSS",
            "Backend: FastAPI, Django, Node.js",
            "Databases: PostgreSQL, MongoDB, Redis",
            "AI and ML: Machine Learning, NLP",
            "Tools: Git, GitHub, Docker, AWS",
            "Work Experience",
            "Software Engineer - BrightStack (Jan 2023 - Present)",
            "- Reduced API response latency by 38% using Redis caching and PostgreSQL indexing.",
            "- Deployed microservices with FastAPI and Docker on AWS.",
            "Internship Experience",
            "ML Intern - VisionCore Labs (May 2022 - Aug 2022)",
            "- Developed NLP classification pipelines in Python improving F1 score by 12%.",
            "__PAGEBREAK__",
            "Projects",
            "SmartRecruit AI",
            "- Engineered an automated resume analysis platform using React, FastAPI, PostgreSQL, and NLP.",
            "Education",
            "B.Tech in Computer Science, VIT Vellore, 2022 | CGPA 8.9",
            "Certifications",
            "AWS Certified Solutions Architect",
        ])

        # ==============================================================
        # TEST CASE 1: PDF Upload & Successful Storage
        # ==============================================================
        up1 = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (fn1, pdf1, "application/pdf")},
            data={"is_primary": "true"},
        )
        r1 = up1.json() if up1.status_code == 201 else {}
        rid1 = r1.get("id")
        if rid1:
            resume_ids.append(rid1)
        db_r1 = db.query(Resume).filter(Resume.id == rid1).first() if rid1 else None
        disk_ok = bool(db_r1 and os.path.exists(db_r1.file_path) and os.path.getsize(db_r1.file_path) > 0)
        record(
            "TC1 PDF Upload & Storage",
            up1.status_code == 201 and disk_ok,
            f"status={up1.status_code}, id={rid1}, stored_on_disk={disk_ok}",
        )

        # ==============================================================
        # TEST CASE 2: Multi-Page Text Extraction
        # ==============================================================
        ext_res = client.post(f"/api/v1/resumes/{rid1}/extract-text", headers=headers)
        ext_data = ext_res.json() if ext_res.status_code == 200 else {}
        raw_text = ext_data.get("raw_text", "")
        has_p1 = "Meera Nair" in raw_text and "BrightStack" in raw_text
        has_p2 = "SmartRecruit AI" in raw_text and "VIT Vellore" in raw_text
        record(
            "TC2 Text Extraction (Every Page)",
            ext_res.status_code == 200 and r1.get("page_count") == 2 and has_p1 and has_p2,
            f"pages={r1.get('page_count')}, words={ext_data.get('word_count')}, page1_ok={has_p1}, page2_ok={has_p2}",
        )

        # ==============================================================
        # TEST CASE 3: Skill Extraction (6 Categories + Soft Skills)
        # ==============================================================
        sk1 = r1.get("skills") or {}
        tc3_ok = (
            "Python" in sk1.get("programming_languages", [])
            and "React" in sk1.get("frontend_technologies", [])
            and "FastAPI" in sk1.get("backend_technologies", [])
            and "PostgreSQL" in sk1.get("databases", [])
            and "Machine Learning" in sk1.get("ai_ml", [])
            and "Docker" in sk1.get("tools_and_platforms", [])
        )
        record(
            "TC3 Skill Extraction",
            tc3_ok,
            f"all_skills_count={len(sk1.get('all_skills', []))}, domain={sk1.get('primary_domain')}",
        )

        # ==============================================================
        # TEST CASE 4: Education Extraction
        # ==============================================================
        edu1 = r1.get("education_items") or []
        tc4_ok = len(edu1) >= 1 and any("B.Tech" in (e.get("degree") or "") for e in edu1)
        record(
            "TC4 Education Extraction",
            tc4_ok,
            f"education_items={edu1}",
        )

        # ==============================================================
        # TEST CASE 5: Experience & Internship Extraction
        # ==============================================================
        work1 = r1.get("work_experience") or []
        int1 = r1.get("internships") or []
        tc5_ok = (
            any("BrightStack" in (w.get("title") or "") for w in work1)
            and any("VisionCore" in (i.get("title") or "") for i in int1)
        )
        record(
            "TC5 Experience Extraction",
            tc5_ok,
            f"work={len(work1)} entries, internships={len(int1)} entries",
        )

        # ==============================================================
        # TEST CASE 6: ATS Scoring (Exact 7-Category 100-Point Engine)
        # ==============================================================
        bd1 = r1.get("ats_breakdown") or {}
        cats1 = bd1.get("categories") or []
        cat_max_sum = sum(c.get("max_score", 0) for c in cats1)
        cat_score_sum = round(sum(c.get("score", 0) for c in cats1), 1)
        tc6_ok = (
            len(cats1) == 7
            and cat_max_sum == 100
            and abs(cat_score_sum - float(r1.get("ats_score", 0))) < 0.2
            and 40 <= float(r1.get("ats_score", 0)) <= 100
        )
        record(
            "TC6 ATS Scoring",
            tc6_ok,
            f"score={r1.get('ats_score')}/100, categories={len(cats1)}, max_sum={cat_max_sum}, deductions={len(bd1.get('deductions', []))}",
        )

        # ==============================================================
        # TEST CASE 7: Database Storage Integrity
        # ==============================================================
        db.expire_all()
        db_r1 = db.query(Resume).filter(Resume.id == rid1).first()
        tc7_ok = bool(
            db_r1
            and db_r1.user_id == user_id
            and db_r1.upload_status == "parsed"
            and db_r1.parsed_text
            and db_r1.extracted_skills
            and db_r1.analysis_json
            and db_r1.ats_score == r1.get("ats_score")
        )
        record(
            "TC7 Database Persistence",
            tc7_ok,
            f"user_match={db_r1.user_id == user_id if db_r1 else False}, status={db_r1.upload_status if db_r1 else None}, has_analysis_json={bool(db_r1 and db_r1.analysis_json)}",
        )

        # ==============================================================
        # TEST CASE 8: Dashboard & Candidate Profile Sync
        # ==============================================================
        prof_res = client.get("/api/v1/users/me/candidate-profile", headers=headers)
        prof_data = prof_res.json() if prof_res.status_code == 200 else {}
        page_res = client.get("/my-resume")
        tc8_ok = (
            prof_res.status_code == 200
            and "Python" in (prof_data.get("skills") or "")
            and "FastAPI" in (prof_data.get("skills") or "")
            and page_res.status_code == 200
            and 'id="resume-analysis-card"' in page_res.text
        )
        record(
            "TC8 Dashboard & Candidate Profile",
            tc8_ok,
            f"profile_status={prof_res.status_code}, synced_skills_has_python={'Python' in (prof_data.get('skills') or '')}, my_resume_html={page_res.status_code}",
        )

        # ==============================================================
        # TEST CASE 9: Interview Integration
        # ==============================================================
        gen_res = client.post("/api/v1/interviews/generate", headers=headers, json={
            "resume_id": rid1,
            "job_role": "Full Stack AI Engineer",
            "required_skills": [],
            "difficulty": "Intermediate",
            "interview_type": "Mixed",
            "number_of_questions": 5,
            "duration_minutes": 30,
        })
        gd = gen_res.json() if gen_res.status_code == 201 else {}
        if gd.get("session_id"):
            session_ids.append(gd["session_id"])
        q_blob = " ".join(q.get("question_text", "") + " " + q.get("related_skill", "") for q in gd.get("questions", [])).lower()
        tc9_ok = (
            gen_res.status_code == 201
            and len(gd.get("questions", [])) == 5
            and any(k in q_blob for k in ("python", "fastapi", "react", "postgresql", "machine learning", "smartrecruit"))
        )
        record(
            "TC9 Interview Integration",
            tc9_ok,
            f"status={gen_res.status_code}, questions={len(gd.get('questions', []))}, references_resume={'smartrecruit' in q_blob or 'fastapi' in q_blob or 'python' in q_blob}",
        )

        # ==============================================================
        # TEST CASE 10: Error Handling (Invalid / Empty / Unsupported)
        # ==============================================================
        empty_pdf = build_resume_pdf([])
        r_empty = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (f"empty_{suffix}.pdf", empty_pdf, "application/pdf")},
            data={"is_primary": "false"},
        )
        r_corrupt = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (f"corrupt_{suffix}.pdf", b"%PDF-1.4 BROKEN_CORRUPT_DATA", "application/pdf")},
            data={"is_primary": "false"},
        )
        r_txt = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (f"notes_{suffix}.txt", b"hello world resume", "text/plain")},
            data={"is_primary": "false"},
        )
        tc10_ok = (
            r_empty.status_code == 422
            and r_corrupt.status_code in (400, 422)
            and r_txt.status_code == 400
        )
        record(
            "TC10 Error Handling",
            tc10_ok,
            f"empty_pdf={r_empty.status_code}, corrupt_pdf={r_corrupt.status_code}, unsupported_txt={r_txt.status_code}",
        )

        # ==============================================================
        # TEST CASE 11: Persistence Across Refresh
        # ==============================================================
        list_res = client.get("/api/v1/resumes/my-resumes", headers=headers)
        items = list_res.json() if list_res.status_code == 200 else []
        found_r1 = [x for x in items if x["id"] == rid1]
        tc11_ok = (
            list_res.status_code == 200
            and len(found_r1) == 1
            and found_r1[0]["ats_score"] == r1["ats_score"]
            and found_r1[0]["candidate_name"] == "Meera Nair"
        )
        record(
            "TC11 Persistence Across Refresh",
            tc11_ok,
            f"found={len(found_r1)}, persisted_ats={found_r1[0]['ats_score'] if found_r1 else None}, candidate={found_r1[0].get('candidate_name') if found_r1 else None}",
        )

        # ==============================================================
        # TEST CASE 12: Multiple Resumes (Switch & Isolation)
        # ==============================================================
        pdf2 = build_resume_pdf([
            "Kabir Das",
            "kabir.das@example.com | +91 9000012345",
            "Summary",
            "Java & Cloud DevOps Engineer with 5 years of experience in Kubernetes and AWS.",
            "Skills",
            "Java, C++, MySQL, Docker, Kubernetes, AWS, Terraform",
            "Projects",
            "CloudMesh Deployer",
            "- Automated zero-downtime Kubernetes deployments with Docker, AWS, and Terraform.",
            "Education",
            "B.E. Information Technology, Pune University, 2020",
        ])
        up2 = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (fn2, pdf2, "application/pdf")},
            data={"is_primary": "false"},
        )
        r2 = up2.json() if up2.status_code == 201 else {}
        rid2 = r2.get("id")
        if rid2:
            resume_ids.append(rid2)

        det1 = client.get(f"/api/v1/resumes/{rid1}", headers=headers).json()
        det2 = client.get(f"/api/v1/resumes/{rid2}", headers=headers).json() if rid2 else {}
        tc12_ok = (
            up2.status_code == 201
            and det1.get("candidate_name") == "Meera Nair"
            and det2.get("candidate_name") == "Kabir Das"
            and det1.get("id") != det2.get("id")
            and "Java" in (det2.get("skills", {}).get("programming_languages") or [])
            and "Java" not in (det1.get("skills", {}).get("programming_languages") or [])
        )
        record(
            "TC12 Multiple Resumes",
            tc12_ok,
            f"r1={det1.get('candidate_name')} (Python/React), r2={det2.get('candidate_name')} (Java/Kubernetes)",
        )

    finally:
        if session_ids:
            db.query(InterviewSession).filter(InterviewSession.id.in_(session_ids)).delete(synchronize_session=False)
        for rid in resume_ids:
            row = db.query(Resume).filter(Resume.id == rid).first()
            if row:
                FileService.delete_file(row.file_path)
                db.delete(row)
        db.commit()
        db.close()

    passed_count = sum(1 for _, ok, _ in results if ok)
    failed_count = len(results) - passed_count
    print(f"\nSUMMARY: {passed_count}/{len(results)} passed, {failed_count} failed")
    if failed_count:
        sys.exit(1)


if __name__ == "__main__":
    main()
