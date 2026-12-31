import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.resume import Resume
from app.models.interview import InterviewSession
from app.services.file_service import FileService
from scratch.test_resume_analysis_e2e import build_resume_pdf


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    resume_ids = []
    session_ids = []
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
        login = c.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        check("Candidate login succeeds", login.status_code == 200)
        h = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Resume A: Python / FastAPI / React / PostgreSQL / Machine Learning
        pdf_a = build_resume_pdf([
            "Ananya Rao",
            "ananya@example.com | +91 9876501234",
            "Summary",
            "ML and Full Stack Engineer specializing in Python, FastAPI, React, PostgreSQL, and Machine Learning.",
            "Skills",
            "Python, FastAPI, React, PostgreSQL, Machine Learning",
            "Projects",
            "SmartHealth Predictor",
            "- Built disease risk predictor with Python, FastAPI, React, PostgreSQL, and Machine Learning.",
            "Internship Experience",
            "AI Intern - MedCore Labs (May 2024 - Aug 2024)",
            "- Trained Machine Learning models in Python and deployed APIs with FastAPI.",
            "Education",
            "B.Tech Computer Science, IIIT Bangalore, 2024",
        ])
        ra = c.post(
            "/api/v1/resumes/upload",
            headers=h,
            files={"file": ("Ananya_ML_Resume.pdf", pdf_a, "application/pdf")},
            data={"is_primary": "false"},
        )
        check("Resume A uploaded & parsed", ra.status_code == 201, ra.text)
        rid_a = ra.json()["id"]
        resume_ids.append(rid_a)

        # Resume B: Java / C++ / MySQL / Docker / Kubernetes
        pdf_b = build_resume_pdf([
            "Vikram Patel",
            "vikram@example.com | +91 9123456789",
            "Summary",
            "Systems Backend Engineer experienced in Java, C++, MySQL, Docker, and Kubernetes.",
            "Skills",
            "Java, C++, MySQL, Docker, Kubernetes",
            "Projects",
            "HighFreq Order Engine",
            "- Built low-latency matching engine in C++ and Java with MySQL, Docker, and Kubernetes.",
            "Education",
            "B.Tech Computer Engineering, NIT Surathkal, 2023",
        ])
        rb = c.post(
            "/api/v1/resumes/upload",
            headers=h,
            files={"file": ("Vikram_Systems_Resume.pdf", pdf_b, "application/pdf")},
            data={"is_primary": "false"},
        )
        check("Resume B uploaded & parsed", rb.status_code == 201, rb.text)
        rid_b = rb.json()["id"]
        resume_ids.append(rid_b)

        # 1. Technical Interview (Beginner) for Resume A
        ga = c.post("/api/v1/interviews/generate", headers=h, json={
            "resume_id": rid_a,
            "job_role": "ML Full Stack Engineer",
            "required_skills": [],
            "difficulty": "Beginner",
            "interview_type": "Technical",
            "number_of_questions": 5,
            "duration_minutes": 30,
        })
        check("Technical Beginner generation (Resume A) succeeds", ga.status_code == 201, ga.text)
        da = ga.json()
        session_ids.append(da["session_id"])
        skills_a = {q.get("related_skill", "").lower() for q in da["questions"]}
        check("Resume A Technical difficulty normalized to Beginner", all(q["difficulty"] == "Beginner" for q in da["questions"]), str([q["difficulty"] for q in da["questions"]]))
        check("Resume A Technical questions cover Python/FastAPI/React/PostgreSQL/ML", any(k in " ".join(skills_a) for k in ("python", "fastapi", "react", "postgresql", "machine learning")), str(skills_a))

        # 2. Project-Based Interview (Intermediate) for Resume A
        gp = c.post("/api/v1/interviews/generate", headers=h, json={
            "resume_id": rid_a,
            "job_role": "ML Full Stack Engineer",
            "required_skills": [],
            "difficulty": "Intermediate",
            "interview_type": "Project-Based",
            "number_of_questions": 3,
            "duration_minutes": 20,
        })
        check("Project-Based Intermediate generation succeeds", gp.status_code == 201, gp.text)
        dp = gp.json()
        session_ids.append(dp["session_id"])
        combined_proj_text = " ".join(q["question_text"] for q in dp["questions"]).lower()
        check("Project-Based questions reference actual project 'SmartHealth Predictor'", "smarthealth predictor" in combined_proj_text, combined_proj_text)
        check("Project-Based questions reference actual internship 'MedCore'", "medcore" in combined_proj_text, combined_proj_text)

        # 3. Skill-Based Interview (Advanced) for Resume B -> MUST differ from Resume A
        gb = c.post("/api/v1/interviews/generate", headers=h, json={
            "resume_id": rid_b,
            "job_role": "Systems Engineer",
            "required_skills": [],
            "difficulty": "Advanced",
            "interview_type": "Skill-Based",
            "number_of_questions": 5,
            "duration_minutes": 30,
        })
        check("Skill-Based Advanced generation (Resume B) succeeds", gb.status_code == 201, gb.text)
        db_resp = gb.json()
        session_ids.append(db_resp["session_id"])
        skills_b = {q.get("related_skill", "").lower() for q in db_resp["questions"]}
        check("Resume B Skill-Based difficulty normalized to Advanced", all(q["difficulty"] == "Advanced" for q in db_resp["questions"]), str([q["difficulty"] for q in db_resp["questions"]]))
        check("Resume B questions are personalized to Java/C++/MySQL/Docker/Kubernetes", any(k in " ".join(skills_b) for k in ("java", "c++", "mysql", "docker", "kubernetes")), str(skills_b))
        check("Resume A and Resume B produce different question sets", skills_a != skills_b, f"A={skills_a} B={skills_b}")

        # 4. HR & Behavioral Categories
        ghr = c.post("/api/v1/interviews/generate", headers=h, json={
            "resume_id": rid_a,
            "job_role": "ML Full Stack Engineer",
            "required_skills": [],
            "difficulty": "Intermediate",
            "interview_type": "HR",
            "number_of_questions": 3,
            "duration_minutes": 15,
        })
        session_ids.append(ghr.json()["session_id"])
        check("HR interview returns HR category questions", ghr.status_code == 201 and all(q["category"] == "HR" for q in ghr.json()["questions"]))

        gbeh = c.post("/api/v1/interviews/generate", headers=h, json={
            "resume_id": rid_a,
            "job_role": "ML Full Stack Engineer",
            "required_skills": [],
            "difficulty": "Intermediate",
            "interview_type": "Behavioral",
            "number_of_questions": 3,
            "duration_minutes": 15,
        })
        session_ids.append(gbeh.json()["session_id"])
        check("Behavioral interview returns Behavioral category questions", gbeh.status_code == 201 and all(q["category"] == "Behavioral" for q in gbeh.json()["questions"]))

        print("\nSample Resume A Technical Qs:")
        for i, q in enumerate(da["questions"], 1):
            print(f"  {i}. [{q['related_skill']}] {q['question_text'][:110]}")

        print("\nSample Resume A Project-Based Qs:")
        for i, q in enumerate(dp["questions"], 1):
            print(f"  {i}. [{q['category']}] {q['question_text'][:110]}")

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

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
