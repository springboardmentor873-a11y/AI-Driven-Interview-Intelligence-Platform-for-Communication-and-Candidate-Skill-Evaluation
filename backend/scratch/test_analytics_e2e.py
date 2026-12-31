import os
import sys
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.interview import InterviewSession
from app.web_routes import CANDIDATE_ANALYTICS_SCRIPT


def check_js():
    js = CANDIDATE_ANALYTICS_SCRIPT
    if "<script>" in js:
        js = js.split("<script>", 1)[1]
    if "</script>" in js:
        js = js.rsplit("</script>", 1)[0]
    tmp = BACKEND_DIR / "scratch" / "_check_analytics_js.js"
    tmp.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
        if res.returncode != 0:
            raise AssertionError(f"JS syntax error:\n{res.stderr}")
        print("PASS: CANDIDATE_ANALYTICS_SCRIPT passed node --check")
    finally:
        if tmp.exists():
            tmp.unlink()


def run_e2e():
    check_js()
    init_db()
    created_ids = []
    with TestClient(app) as client:
        # 1. HTML route check
        page = client.get("/analytics")
        assert page.status_code == 200
        for token in (
            "scoreTrendChart", "skillRadarChart", "comparisonBarChart",
            "ratingDistChart", "commAnalysisChart", "confAnalysisChart",
            "skillTrendChart", "fillerBarChart", "filter-start-date",
        ):
            assert token in page.text, f"Missing {token} in /analytics"
        print("PASS: /analytics renders responsive Chart.js dashboard")

        # 2. Unauthenticated rejected
        unauth = client.get("/api/v1/interviews/analytics/candidate")
        assert unauth.status_code == 401
        print("PASS: Unauthenticated /analytics/candidate rejected with HTTP 401")

        # 3. Login candidate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 4. Create & complete 2 real sessions to test trend, filler & skill aggregation
        for role, transcript in [
            (
                "Backend Engineer",
                "Um, in my previous role I built a Python FastAPI API with PostgreSQL. Basically we reduced latency by 30 percent.",
            ),
            (
                "Full Stack Engineer",
                "In my previous project, our FastAPI and React platform faced scaling bottlenecks. I designed Redis caching, optimized PostgreSQL indexes, and automated tests. As a result, p95 latency improved by 60% and throughput tripled.",
            ),
        ]:
            gen = client.post("/api/v1/interviews/generate", headers=headers, json={
                "job_role": role,
                "required_skills": ["Python", "FastAPI", "PostgreSQL"],
                "difficulty": "Medium",
                "interview_type": "mixed",
                "number_of_questions": 1,
                "duration_minutes": 15,
            })
            assert gen.status_code in (200, 201), gen.text
            sid = gen.json()["session_id"]
            created_ids.append(sid)
            q = gen.json()["questions"][0]
            client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=headers, json={
                "question_id": q["id"],
                "question_text": q["question_text"],
                "category": q["category"],
                "transcript": transcript,
                "duration_seconds": 20,
            })
            comp = client.post(f"/api/v1/interviews/sessions/{sid}/complete", headers=headers)
            assert comp.status_code == 200, comp.text

        # 5. Fetch real analytics (all time)
        all_resp = client.get("/api/v1/interviews/analytics/candidate", headers=headers)
        assert all_resp.status_code == 200, all_resp.text
        data = all_resp.json()
        assert data["summary"]["total_completed"] >= 2
        assert len(data["score_trend"]) >= 2
        assert len(data["skill_trend"]) >= 2
        assert data["filler_stats"]["total_filler_words"] >= 2
        assert len(data["sessions"]) >= 2
        assert data["comparison"]["has_previous"] is True
        assert sum(data["rating_distribution"].values()) == data["summary"]["total_completed"]
        assert "speech_clarity" in data["communication_analysis"]
        assert "hesitation_control" in data["confidence_analysis"]
        assert "interview_type" in data["sessions"][0]
        print(
            f"PASS: Real DB analytics verified (completed={data['summary']['total_completed']}, "
            f"avg_score={data['summary']['average_score']}, fillers={data['filler_stats']['total_filler_words']})"
        )

        # 6. Date filter: future date returns empty set cleanly (zero dummy data)
        future = client.get("/api/v1/interviews/analytics/candidate?start_date=2099-01-01", headers=headers)
        assert future.status_code == 200
        assert future.json()["summary"]["total_sessions"] == 0
        assert future.json()["summary"]["average_score"] == 0.0
        print("PASS: Date filtering returns honest empty state (0 dummy data)")

        # 7. Invalid date returns 400
        bad = client.get("/api/v1/interviews/analytics/candidate?start_date=not-a-date", headers=headers)
        assert bad.status_code == 400
        print("PASS: Invalid date returns HTTP 400")

        # 8. Quick range_days=30 works
        r30 = client.get("/api/v1/interviews/analytics/candidate?range_days=30", headers=headers)
        assert r30.status_code == 200 and r30.json()["summary"]["total_completed"] >= 2
        print("PASS: range_days=30 filter verified")

    # Cleanup
    if created_ids:
        with SessionLocal() as db:
            for sid in created_ids:
                s = db.query(InterviewSession).filter(InterviewSession.id == sid).first()
                if s:
                    db.delete(s)
            db.commit()
        print(f"CLEANUP: Removed {len(created_ids)} temp test sessions")

    print("\nALL CANDIDATE ANALYTICS DASHBOARD E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
