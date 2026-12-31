import os
import sys
import uuid
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.user import User
from app.models.interview import InterviewSession
from app.models.notification import Notification
from app.web_routes import CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT

# 1. JS syntax check
js = CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT.split("<script>", 1)[1].rsplit("</script>", 1)[0]
tmp = BACKEND_DIR / "scratch" / "_cd_analytics.js"
tmp.write_text(js, encoding="utf-8")
try:
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
    assert r.returncode == 0, f"JS syntax error: {r.stderr}"
    print("PASS: CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT passed node --check")
finally:
    tmp.unlink(missing_ok=True)

init_db()
uid = uuid.uuid4().hex[:8]
email = f"cd_test_{uid}@example.com"
pw = "TestPass123!"
sids = []
user_id = None

with TestClient(app) as client:
    # 2. Verify /candidate-dashboard HTML markup & zero hardcoded progress numbers
    page = client.get("/candidate-dashboard")
    assert page.status_code == 200
    html = page.text
    assert "chart.umd.min.js" in html
    assert 'href="/analytics"' in html
    assert "No interview data available yet. Complete your first mock interview to view your performance analytics." in html
    for cid in ("cdTrendChart", "cdSkillRadarChart", "cdCompareChart", "cdCommChart", "cdConfChart"):
        assert cid in html, f"Missing {cid}"
    assert "140 WPM" not in html
    print("PASS: /candidate-dashboard renders live analytics section, 5 charts, exact empty state & zero hardcoded stats")

    # 3. Register brand-new candidate (0 interviews -> empty state)
    reg = client.post("/api/v1/auth/register", json={"full_name": "CD Test Candidate", "email": email, "password": pw, "confirm_password": pw, "role": "candidate"})
    assert reg.status_code in (200, 201), reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    user_id = login.json()["user"]["id"]

    empty_a = client.get("/api/v1/interviews/analytics/candidate", headers=headers).json()
    assert empty_a["summary"]["total_completed"] == 0
    print("PASS: Brand-new candidate receives honest 0-interview empty state")

    # 4. Complete Interview #1
    g1 = client.post("/api/v1/interviews/generate", headers=headers, json={
        "job_role": "Software Engineer", "required_skills": ["Python", "FastAPI"],
        "difficulty": "Medium", "interview_type": "mixed", "number_of_questions": 1, "duration_minutes": 15,
    })
    sid1 = g1.json()["session_id"]
    sids.append(sid1)
    q1 = g1.json()["questions"][0]
    client.post(f"/api/v1/interviews/sessions/{sid1}/submit-answer", headers=headers, json={
        "question_id": q1["id"], "question_text": q1["question_text"], "category": q1["category"],
        "transcript": "Um, basically I worked on Python APIs and fixed slow queries.",
        "duration_seconds": 15,
    })
    assert client.post(f"/api/v1/interviews/sessions/{sid1}/complete", headers=headers).status_code == 200

    a1 = client.get("/api/v1/interviews/analytics/candidate", headers=headers).json()
    assert a1["summary"]["total_completed"] == 1
    assert len(a1["score_trend"]) == 1
    wp1 = a1["weighted_pillars"]
    expected1 = round((wp1["communication_score"]*0.30) + (wp1["confidence_score"]*0.25) + (wp1["technical_relevance_score"]*0.30) + (wp1["professionalism_score"]*0.15), 1)
    assert abs(wp1["overall_weighted_score"] - expected1) <= 0.1
    print(f"PASS: After Interview #1 — completed=1, weighted={expected1}, rating={wp1['performance_rating']}")

    # 5. Complete Interview #2 (stronger response) -> trend updates!
    g2 = client.post("/api/v1/interviews/generate", headers=headers, json={
        "job_role": "Backend Engineer", "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "difficulty": "Medium", "interview_type": "technical", "number_of_questions": 1, "duration_minutes": 15,
    })
    sid2 = g2.json()["session_id"]
    sids.append(sid2)
    q2 = g2.json()["questions"][0]
    client.post(f"/api/v1/interviews/sessions/{sid2}/submit-answer", headers=headers, json={
        "question_id": q2["id"], "question_text": q2["question_text"], "category": q2["category"],
        "transcript": "In my previous role, our Python FastAPI and PostgreSQL service had high latency. I implemented connection pooling, Redis caching, and automated tests. As a result, p95 latency dropped by 60% and throughput tripled.",
        "duration_seconds": 20,
    })
    assert client.post(f"/api/v1/interviews/sessions/{sid2}/complete", headers=headers).status_code == 200

    a2 = client.get("/api/v1/interviews/analytics/candidate", headers=headers).json()
    assert a2["summary"]["total_completed"] == 2
    assert len(a2["score_trend"]) == 2
    assert a2["comparison"]["has_previous"] is True
    assert a2["comparison"]["latest"]["overall"] > a2["comparison"]["previous_avg"]["overall"]
    print(f"PASS: After Interview #2 — completed=2, prev={a2['comparison']['previous_avg']['overall']} -> latest={a2['comparison']['latest']['overall']}")

# Cleanup
with SessionLocal() as db:
    for sid in sids:
        s = db.query(InterviewSession).filter(InterviewSession.id == sid).first()
        if s:
            db.delete(s)
    if user_id:
        db.query(Notification).filter(Notification.user_id == user_id).delete(synchronize_session=False)
        db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
    db.commit()
print("CLEANUP: Removed test candidate & sessions")
print("\nALL CANDIDATE DASHBOARD ANALYTICS WORKFLOW TESTS PASSED!")
