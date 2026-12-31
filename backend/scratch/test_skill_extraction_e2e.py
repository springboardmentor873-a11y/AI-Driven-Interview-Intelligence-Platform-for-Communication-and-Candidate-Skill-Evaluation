import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal
from app.models.resume import Resume
from app.models.profile import CandidateProfile
from app.services.file_service import FileService
from scratch.test_resume_analysis_e2e import build_resume_pdf


def main():
    c = TestClient(app)
    login = c.post("/api/v1/auth/login", json={
        "email": "candidate@smarthire.ai",
        "password": "CandidatePass123!",
    })
    assert login.status_code == 200, login.text
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}

    pdf = build_resume_pdf([
        "Rohan Mehta",
        "rohan@example.com | +91 9988776655",
        "Summary",
        "Full Stack and AI Engineer with 3 years of experience building intelligent web apps.",
        "Skills",
        "Languages: Python, Java, C++, JavaScript",
        "Frontend: React, HTML, CSS",
        "Backend: FastAPI, Django, Node.js, Flask",
        "Databases: PostgreSQL, MySQL, MongoDB, SQLite",
        "AI and ML: Machine Learning, Deep Learning, NLP, Computer Vision, PyTorch",
        "Tools: Git, GitHub, Docker, AWS",
        "Experience",
        "Software Engineer - NovaAI (2023 - Present)",
        "- Built NLP pipelines using Python and FastAPI, reducing latency by 30%.",
        "Projects",
        "SmartDoc Analyzer",
        "- Built document parser with React, FastAPI, PostgreSQL, and NLP.",
        "Education",
        "B.Tech CSE, IIIT Hyderabad, 2022",
    ])

    r = c.post(
        "/api/v1/resumes/upload",
        headers=h,
        files={"file": ("Rohan_Skill_Test.pdf", pdf, "application/pdf")},
        data={"is_primary": "false"},
    )
    assert r.status_code == 201, r.text
    d = r.json()
    rid = d["id"]
    sk = d["skills"]

    try:
        assert "Python" in sk["programming_languages"] and "Java" in sk["programming_languages"], sk["programming_languages"]
        assert "React" in sk["frontend_technologies"] and "HTML" in sk["frontend_technologies"] and "CSS" in sk["frontend_technologies"], sk["frontend_technologies"]
        assert "FastAPI" in sk["backend_technologies"] and "Django" in sk["backend_technologies"] and "Node.js" in sk["backend_technologies"], sk["backend_technologies"]
        assert "PostgreSQL" in sk["databases"] and "MySQL" in sk["databases"] and "MongoDB" in sk["databases"] and "SQLite" in sk["databases"], sk["databases"]
        assert "Machine Learning" in sk["ai_ml"] and "NLP" in sk["ai_ml"] and "Computer Vision" in sk["ai_ml"], sk["ai_ml"]
        assert "Git" in sk["tools_and_platforms"] and "GitHub" in sk["tools_and_platforms"] and "Docker" in sk["tools_and_platforms"] and "AWS" in sk["tools_and_platforms"], sk["tools_and_platforms"]
        assert sk["primary_domain"], sk
        assert sk["experience_level"], sk
        assert len(sk["strongest_skills"]) > 0, sk
        assert "FastAPI" in sk["project_skills"] and "React" in sk["project_skills"], sk["project_skills"]

        # Test candidate skill review & correction API (remove Java, add Go)
        u = c.patch(
            f"/api/v1/resumes/{rid}/skills",
            headers=h,
            json={
                "programming_languages": ["Python", "Go"],
                "frontend_technologies": sk["frontend_technologies"],
                "backend_technologies": sk["backend_technologies"],
                "databases": sk["databases"],
                "ai_ml": sk["ai_ml"],
                "tools_and_platforms": sk["tools_and_platforms"],
                "soft_skills": sk["soft_skills"],
            },
        )
        assert u.status_code == 200, u.text
        usk = u.json()["skills"]
        assert "Go" in usk["programming_languages"] and "Java" not in usk["programming_languages"], usk["programming_languages"]

        # Confirm synced to CandidateProfile for AI Interview Generation
        db = SessionLocal()
        try:
            prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == d["user_id"]).first()
            assert prof and "Go" in (prof.skills or ""), f"profile skills={prof.skills if prof else None}"
        finally:
            db.close()

        print(f"PASS -> domain={sk['primary_domain']} | level={sk['experience_level']} | strongest={sk['strongest_skills'][:5]} | project_skills={sk['project_skills'][:5]}")
    finally:
        db = SessionLocal()
        row = db.query(Resume).filter(Resume.id == rid).first()
        if row:
            FileService.delete_file(row.file_path)
            db.delete(row)
            db.commit()
        db.close()


if __name__ == "__main__":
    main()
