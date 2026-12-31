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
from app.models.interview import (
    InterviewSession,
    InterviewAnswer,
    InterviewEvaluation,
    FillerWordAnalysis,
)
from app.models.notification import Notification
import app.web_routes as web_routes


def check_js(name: str, html: str):
    js = html.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    tmp = BACKEND_DIR / "scratch" / f"_int_{name}.js"
    tmp.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
        assert res.returncode == 0, f"JS syntax error in {name}: {res.stderr}"
    finally:
        tmp.unlink(missing_ok=True)


def run_check():
    init_db()
    uid = uuid.uuid4().hex[:8]
    email_a = f"int_a_{uid}@example.com"
    email_b = f"int_b_{uid}@example.com"
    pw = "IntTestPass123!"
    ids_to_clean = {"users": [], "sessions": []}

    with TestClient(app) as client:
        # Setup Candidate A & Candidate B
        for em, nm in ((email_a, "Integration Candidate A"), (email_b, "Integration Candidate B")):
            r = client.post("/api/v1/auth/register", json={"full_name": nm, "email": em, "password": pw, "confirm_password": pw, "role": "candidate"})
            assert r.status_code in (200, 201), r.text
        la = client.post("/api/v1/auth/login", json={"email": email_a, "password": pw}).json()
        lb = client.post("/api/v1/auth/login", json={"email": email_b, "password": pw}).json()
        ha = {"Authorization": f"Bearer {la['access_token']}"}
        hb = {"Authorization": f"Bearer {lb['access_token']}"}
        uid_a, uid_b = la["user"]["id"], lb["user"]["id"]
        ids_to_clean["users"].extend([uid_a, uid_b])

        # 1. Interview Session Module — create & start session for Candidate A
        g = client.post("/api/v1/interviews/generate", headers=ha, json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "React"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 20,
        })
        assert g.status_code in (200, 201), g.text
        sid = g.json()["session_id"]
        qs = g.json()["questions"]
        ids_to_clean["sessions"].append(sid)
        assert client.post(f"/api/v1/interviews/sessions/{sid}/start", headers=ha).status_code == 200
        print(f"[PASS] 1. Interview Session Module — created & started {sid[:8]}")

        # Submit Q1 TWICE (duplicate guard check) + Q2
        q1_payload = {
            "question_id": qs[0]["id"],
            "question_text": qs[0]["question_text"],
            "category": qs[0]["category"],
            "transcript": "In my previous role, our FastAPI and PostgreSQL service had latency spikes. I implemented Redis caching, optimized SQL queries, and automated CI tests. As a result, p95 latency dropped by 58%.",
            "duration_seconds": 22,
        }
        assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ha, json=q1_payload).status_code == 200
        assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ha, json=q1_payload).status_code == 200
        assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ha, json={
            "question_id": qs[1]["id"],
            "question_text": qs[1]["question_text"],
            "category": qs[1]["category"],
            "transcript": "Um, on the React frontend I refactored hooks and memoized heavy lists, cutting unnecessary re-renders by 40 percent.",
            "duration_seconds": 18,
        }).status_code == 200

        # 2. Complete Interview + AI Assessment Module (call complete TWICE to verify idempotency / zero duplicates!)
        c1 = client.post(f"/api/v1/interviews/sessions/{sid}/complete", headers=ha)
        c2 = client.post(f"/api/v1/interviews/sessions/{sid}/complete", headers=ha)
        assert c1.status_code == 200 and c2.status_code == 200
        assert client.post(f"/api/v1/interviews/sessions/{sid}/evaluate", headers=ha, json={}).status_code == 200
        print("[PASS] 2. AI Assessment Module — evaluated idempotently (2x complete + re-evaluate)")

        # 3. Database Integrity & Duplicate Check
        with SessionLocal() as db:
            ans_cnt = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == sid).count()
            ev_cnt = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sid).count()
            fw_sess_cnt = db.query(FillerWordAnalysis).filter(
                FillerWordAnalysis.session_id == sid,
                FillerWordAnalysis.analysis_scope == "session",
            ).count()
            ev_row = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sid).first()
            assert ans_cnt == 2, f"Expected 2 answers (no dupes), got {ans_cnt}"
            assert ev_cnt == 1, f"Expected 1 evaluation (no dupes), got {ev_cnt}"
            assert fw_sess_cnt == 1, f"Expected 1 session filler analysis, got {fw_sess_cnt}"
            assert ev_row.user_id == uid_a, "Incorrect candidate association on InterviewEvaluation!"
        print("[PASS] 3. Database — 2 answers, 1 evaluation, 1 filler row (0 duplicates, correct user_id)")

        # 4. Backend Analytics API & Exact Formula + Candidate Isolation
        a_data = client.get("/api/v1/interviews/analytics/candidate", headers=ha).json()
        b_data = client.get("/api/v1/interviews/analytics/candidate", headers=hb).json()
        assert b_data["summary"]["total_completed"] == 0, "Candidate B MUST NOT see Candidate A's data!"
        assert a_data["summary"]["total_completed"] == 1
        wp = a_data["weighted_pillars"]
        calc_overall = round(
            (wp["communication_score"] * 0.30)
            + (wp["confidence_score"] * 0.25)
            + (wp["technical_relevance_score"] * 0.30)
            + (wp["professionalism_score"] * 0.15),
            1,
        )
        assert abs(wp["overall_weighted_score"] - calc_overall) <= 0.1, f"{wp['overall_weighted_score']} != {calc_overall}"
        assert a_data["sessions"][0]["session_id"] == sid
        print(f"[PASS] 4. Backend Analytics API — formula exact ({calc_overall}, {wp['performance_rating']}), B isolated (0)")

        # 5. Candidate Dashboard & Analytics HTML + Chart Canvases
        cd_html = client.get("/candidate-dashboard").text
        an_html = client.get("/analytics").text
        for cid in ("cdTrendChart", "cdSkillRadarChart", "cdCompareChart", "cdCommChart", "cdConfChart"):
            assert cid in cd_html, f"Missing {cid} in /candidate-dashboard"
        for cid in ("scoreTrendChart", "skillRadarChart", "comparisonBarChart", "ratingDistChart", "commAnalysisChart", "confAnalysisChart"):
            assert cid in an_html, f"Missing {cid} in /analytics"
        assert "download-latest-pdf-btn" in an_html
        assert "analytics-welcome-heading" in an_html
        print("[PASS] 5. Candidate Dashboard & Analytics Pages — all KPI & chart canvases verified")

        # 6. Performance Visualization JS Syntax
        for sname in ("CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT", "CANDIDATE_ANALYTICS_SCRIPT", "ASSESSMENT_REPORT_SCRIPT", "DASHBOARD_SCRIPT"):
            check_js(sname, getattr(web_routes, sname))
        print("[PASS] 6. Performance Visualization JS — all 4 bundles passed node --check")

        # 7. AI Feedback Module
        assert len(a_data["recommendations"]) >= 1
        ev_api = client.get(f"/api/v1/interviews/sessions/{sid}/evaluation", headers=ha).json()
        assert ev_api["ai_feedback"] and len(ev_api["strengths"]) >= 1
        print(f"[PASS] 7. AI Feedback Module — feedback present, {len(a_data['recommendations'])} recommendations synced")

        # 8. PDF Report Generation & Cross-User Security
        assert client.get(f"/api/v1/interviews/sessions/{sid}/report/pdf", headers=hb).status_code == 403
        pdf = client.get(f"/api/v1/interviews/sessions/{sid}/report/pdf", headers=ha)
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-1.4") and b"%%EOF" in pdf.content
        for sec in (b"WEIGHTED PERFORMANCE SUMMARY", b"INTERVIEW QUESTIONS & ANSWERS", b"RECOMMENDED PRACTICE TOPICS"):
            assert sec in pdf.content, f"Missing PDF section {sec}"
        reps = client.get("/api/v1/interviews/reports", headers=ha).json()
        assert len(reps) == 1 and reps[0]["session_id"] == sid
        print(f"[PASS] 8. PDF Report Generation — valid PDF ({len(pdf.content)} bytes), 1 archive entry, B blocked (403)")

    # Cleanup
    with SessionLocal() as db:
        for sid in ids_to_clean["sessions"]:
            s = db.query(InterviewSession).filter(InterviewSession.id == sid).first()
            if s:
                db.delete(s)
        for u_id in ids_to_clean["users"]:
            db.query(Notification).filter(Notification.user_id == u_id).delete(synchronize_session=False)
            db.query(User).filter(User.id == u_id).delete(synchronize_session=False)
        db.commit()
    print("\nALL 8 INTEGRATION CHECKS PASSED (0 ERRORS, 0 DUPLICATES, 0 LEAKS)!")


if __name__ == "__main__":
    run_check()
