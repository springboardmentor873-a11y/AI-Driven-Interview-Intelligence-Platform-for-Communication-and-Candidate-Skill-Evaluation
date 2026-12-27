import os
import sys
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.interview import InterviewSession
from app.models.notification import Notification
from app.web_routes import DASHBOARD_SCRIPT, ASSESSMENT_REPORT_SCRIPT


def check_js(name: str, html: str):
    js = html
    if "<script>" in js:
        js = js.split("<script>", 1)[1]
    if "</script>" in js:
        js = js.rsplit("</script>", 1)[0]
    tmp = BACKEND_DIR / "scratch" / f"_check_{name}.js"
    tmp.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
        if res.returncode != 0:
            raise AssertionError(f"JS syntax error in {name}:\n{res.stderr}")
        print(f"PASS: {name} passed node --check")
    finally:
        if tmp.exists():
            tmp.unlink()


def run_e2e():
    check_js("DASHBOARD_SCRIPT", DASHBOARD_SCRIPT)
    check_js("ASSESSMENT_REPORT_SCRIPT", ASSESSMENT_REPORT_SCRIPT)
    init_db()

    session_id = None
    with TestClient(app) as client:
        # 1. Login candidate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        user_id = login.json()["user"]["id"]

        # 2. Unauthenticated rejected
        assert client.get("/api/v1/notifications").status_code == 401
        assert client.get("/api/v1/interviews/reports").status_code == 401
        print("PASS: Unauthenticated notifications & reports rejected (HTTP 401)")

        # 3. Generate & complete interview -> triggers interview_completed + assessment_available notifications
        gen = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Data Engineer",
            "required_skills": ["Python", "PostgreSQL", "SQL"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 1,
            "duration_minutes": 15,
        })
        assert gen.status_code in (200, 201), gen.text
        session_id = gen.json()["session_id"]
        q = gen.json()["questions"][0]

        client.post(f"/api/v1/interviews/sessions/{session_id}/submit-answer", headers=headers, json={
            "question_id": q["id"],
            "question_text": q["question_text"],
            "category": q["category"],
            "transcript": "In my previous role, I optimized PostgreSQL ETL pipelines using Python and SQL partitioning, reducing runtime by 50 percent.",
            "duration_seconds": 18,
        })

        # Add consented eye-contact metrics so PDF report includes optional section too
        client.post(f"/api/v1/interviews/sessions/{session_id}/eye-contact", headers=headers, json={
            "consent_granted": True,
            "total_tracked_seconds": 30.0,
            "looking_at_camera_seconds": 24.0,
            "looking_away_seconds": 6.0,
            "looking_away_count": 2,
        })

        comp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers)
        assert comp.status_code == 200, comp.text
        print("PASS: Interview completed & notifications triggered")

        # 4. Re-evaluate -> triggers new_feedback notification
        ev = client.post(f"/api/v1/interviews/sessions/{session_id}/evaluate", headers=headers, json={})
        assert ev.status_code == 200
        print("PASS: Re-evaluation triggered new_feedback notification")

        # 5. Previous reports archive lists this session with pdf_url
        reports = client.get("/api/v1/interviews/reports", headers=headers)
        assert reports.status_code == 200
        found = [r for r in reports.json() if r["session_id"] == session_id]
        assert len(found) == 1 and found[0]["pdf_url"].endswith("/report/pdf")
        print(f"PASS: GET /api/v1/interviews/reports returned {len(reports.json())} completed report(s)")

        # 6. Download real PDF report
        pdf_resp = client.get(f"/api/v1/interviews/sessions/{session_id}/report/pdf", headers=headers)
        assert pdf_resp.status_code == 200, pdf_resp.text
        assert pdf_resp.headers["content-type"].startswith("application/pdf")
        assert pdf_resp.content.startswith(b"%PDF-1.4")
        assert b"%%EOF" in pdf_resp.content
        assert b"SmartHire AI" in pdf_resp.content
        assert b"Data Engineer" in pdf_resp.content
        assert b"EYE-CONTACT ANALYSIS" in pdf_resp.content
        print(f"PASS: Real PDF report generated & streamed ({len(pdf_resp.content)} bytes)")

        # 7. Notifications list contains completion, assessment_available, and new_feedback
        n_resp = client.get("/api/v1/notifications", headers=headers)
        assert n_resp.status_code == 200
        n_data = n_resp.json()
        types_for_session = {i["notification_type"] for i in n_data["items"] if i["session_id"] == session_id}
        assert "interview_completed" in types_for_session
        assert "assessment_available" in types_for_session
        assert "new_feedback" in types_for_session
        assert n_data["unread_count"] >= 3
        print(f"PASS: Notifications stored in DB & listed (types={sorted(types_for_session)}, unread={n_data['unread_count']})")

        # 8. Mark single notification read
        first_id = [i["id"] for i in n_data["items"] if i["session_id"] == session_id][0]
        mr = client.patch(f"/api/v1/notifications/{first_id}/read", headers=headers)
        assert mr.status_code == 200 and mr.json()["updated"] is True
        print("PASS: PATCH /notifications/{id}/read verified")

        # 9. Mark all read
        mar = client.post("/api/v1/notifications/mark-all-read", headers=headers)
        assert mar.status_code == 200 and mar.json()["unread_count"] == 0
        print("PASS: POST /notifications/mark-all-read verified")

        # 10. Reminder sync check (schedule test session within 24h)
        with SessionLocal() as db:
            rem_sess = InterviewSession(
                user_id=user_id,
                role_title="Cloud Architect",
                difficulty="Hard",
                status="scheduled",
                scheduled_at=datetime.now(timezone.utc) + timedelta(hours=3),
            )
            db.add(rem_sess)
            db.commit()
            db.refresh(rem_sess)
            rem_sid = rem_sess.id

        sync = client.post("/api/v1/notifications/reminders/sync", headers=headers)
        assert sync.status_code == 200 and sync.json()["created_reminders"] >= 1
        # Second sync must not duplicate
        sync2 = client.post("/api/v1/notifications/reminders/sync", headers=headers)
        assert sync2.status_code == 200 and sync2.json()["created_reminders"] == 0
        print("PASS: Upcoming interview reminder sync verified (idempotent)")

        # Cleanup reminder session & notifications
        with SessionLocal() as db:
            db.query(Notification).filter(Notification.session_id.in_([session_id, rem_sid])).delete(synchronize_session=False)
            for sid in (session_id, rem_sid):
                s = db.query(InterviewSession).filter(InterviewSession.id == sid).first()
                if s:
                    db.delete(s)
            db.commit()
        print("CLEANUP: Removed test sessions and notifications")

    print("\nALL REPORTS & NOTIFICATIONS E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
