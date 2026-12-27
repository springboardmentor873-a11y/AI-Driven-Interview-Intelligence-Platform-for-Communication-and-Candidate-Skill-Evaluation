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
from app.models.interview import InterviewSession, EyeContactAnalysis
from app.services.eye_contact_service import EyeContactTrackingService, EYE_CONTACT_PRIVACY_NOTE
from app.web_routes import LIVE_INTERVIEW_SCRIPT, ASSESSMENT_REPORT_SCRIPT


def check_js(name: str, script_html: str):
    js = script_html
    if "<script>" in js:
        js = js.split("<script>", 1)[1]
    if "</script>" in js:
        js = js.rsplit("</script>", 1)[0]
    tmp = BACKEND_DIR / "scratch" / f"_check_{name}.js"
    tmp.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
        if res.returncode != 0:
            raise AssertionError(f"JS error in {name}:\n{res.stderr}")
        print(f"PASS: {name} passed node --check")
    finally:
        if tmp.exists():
            tmp.unlink()


def run_e2e():
    check_js("LIVE_INTERVIEW_SCRIPT", LIVE_INTERVIEW_SCRIPT)
    check_js("ASSESSMENT_REPORT_SCRIPT", ASSESSMENT_REPORT_SCRIPT)

    # Unit check numerical service
    res = EyeContactTrackingService.evaluate_metrics(
        total_tracked_seconds=60.0,
        looking_at_camera_seconds=42.0,
        looking_away_seconds=15.0,
        face_missing_seconds=3.0,
        looking_away_count=5,
        longest_away_seconds=9.5,
        gaze_direction_counts={"center": 80, "down": 18, "left": 5, "right": 3, "face_not_detected": 4},
    )
    assert res["eye_contact_percentage"] == 73.7, f"Got {res['eye_contact_percentage']}"
    assert res["engagement_level"] == "good"
    assert res["privacy_note"] == EYE_CONTACT_PRIVACY_NOTE
    assert len(res["suggestions"]) >= 2
    print(f"PASS: EyeContactTrackingService verified ({res['eye_contact_percentage']}%, {res['engagement_level']})")

    init_db()
    session_id = None
    with TestClient(app) as client:
        # 1. Pages serve updated UI
        p1 = client.get("/live-mock-interview")
        p2 = client.get("/candidate-assessment-report")
        assert p1.status_code == 200 and "eye-consent-toggle" in p1.text and "loadMediaPipeFaceLandmarker" in p1.text
        assert p2.status_code == 200 and "eye-contact-analysis-section" in p2.text
        print("PASS: Frontend pages include MediaPipe tracker & report visuals")

        # 2. Authenticate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 3. Generate session
        gen = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Frontend Engineer",
            "required_skills": ["React", "TypeScript"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 15,
        })
        assert gen.status_code in (200, 201), gen.text
        session_id = gen.json()["session_id"]

        # 4. Saving metrics WITHOUT consent rejected (403)
        blocked = client.post(
            f"/api/v1/interviews/sessions/{session_id}/eye-contact",
            headers=headers,
            json={
                "consent_granted": False,
                "total_tracked_seconds": 30.0,
                "looking_at_camera_seconds": 24.0,
                "looking_away_seconds": 6.0,
            },
        )
        assert blocked.status_code == 403
        print("PASS: Saving eye-contact metrics without consent blocked (HTTP 403)")

        # 5. Save numerical metrics WITH consent (upsert check)
        save1 = client.post(
            f"/api/v1/interviews/sessions/{session_id}/eye-contact",
            headers=headers,
            json={
                "consent_granted": True,
                "tracker_engine": "mediapipe_face_landmarker",
                "total_tracked_seconds": 40.0,
                "looking_at_camera_seconds": 30.0,
                "looking_away_seconds": 8.0,
                "face_missing_seconds": 2.0,
                "looking_away_count": 3,
                "longest_away_seconds": 4.2,
                "gaze_direction_counts": {"center": 60, "down": 10, "left": 5},
            },
        )
        assert save1.status_code == 200 and save1.json()["eye_contact_percentage"] == 78.9
        row_id = save1.json()["id"]

        # Upsert updated stats
        save2 = client.post(
            f"/api/v1/interviews/sessions/{session_id}/eye-contact",
            headers=headers,
            json={
                "consent_granted": True,
                "tracker_engine": "mediapipe_face_landmarker",
                "total_tracked_seconds": 60.0,
                "looking_at_camera_seconds": 48.0,
                "looking_away_seconds": 10.0,
                "face_missing_seconds": 2.0,
                "looking_away_count": 4,
                "longest_away_seconds": 4.2,
                "gaze_direction_counts": {"center": 95, "down": 12, "left": 6},
            },
        )
        assert save2.status_code == 200 and save2.json()["id"] == row_id
        assert save2.json()["eye_contact_percentage"] == 82.8
        print(f"PASS: Numerical eye-contact metrics persisted & upserted (id={row_id}, pct=82.8%)")

        # 6. GET /eye-contact & /report integration
        get_e = client.get(f"/api/v1/interviews/sessions/{session_id}/eye-contact", headers=headers)
        assert get_e.status_code == 200 and get_e.json()["eye_contact_percentage"] == 82.8
        rep = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert rep.status_code == 200 and "eye_contact_analysis" in rep.json()["metrics"]
        print("PASS: GET /eye-contact and /report include synced numerical metrics")

        # 7. DELETE /eye-contact
        del_e = client.delete(f"/api/v1/interviews/sessions/{session_id}/eye-contact", headers=headers)
        assert del_e.status_code == 200 and del_e.json()["deleted"] is True
        rep_after = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert "eye_contact_analysis" not in rep_after.json()["metrics"]
        print("PASS: DELETE /eye-contact removed records and omitted from /report")

    if session_id:
        with SessionLocal() as db:
            s = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            if s:
                db.delete(s)
                db.commit()
        print(f"CLEANUP: Removed test session {session_id}")

    print("\nALL EYE-CONTACT TRACKING E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
