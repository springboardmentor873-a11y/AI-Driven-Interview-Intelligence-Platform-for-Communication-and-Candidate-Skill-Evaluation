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
from app.models.interview import InterviewSession, FillerWordAnalysis
from app.services.filler_word_service import FillerWordDetectionService
from app.web_routes import ASSESSMENT_REPORT_SCRIPT


def check_js_syntax():
    js = ASSESSMENT_REPORT_SCRIPT
    if "<script>" in js:
        js = js.split("<script>", 1)[1]
    if "</script>" in js:
        js = js.rsplit("</script>", 1)[0]
    tmp_js = BACKEND_DIR / "scratch" / "_check_filler_js.js"
    tmp_js.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True)
        if res.returncode != 0:
            raise AssertionError(f"JS syntax error:\n{res.stderr}")
        print("PASS: ASSESSMENT_REPORT_SCRIPT passed node --check")
    finally:
        if tmp_js.exists():
            tmp_js.unlink()


def test_contextual_detection():
    # Contains intentional fillers AND non-filler uses of "like" and "so"
    sample = (
        "Um, so basically I like Python and FastAPI so that we can build APIs. "
        "Uh, it was, like, actually really fast, you know, um, very reliable."
    )
    res = FillerWordDetectionService.analyze_text(sample, duration_seconds=30.0)
    freq = res["filler_frequency"]
    assert freq.get("um") == 2, f"Expected um=2, got {freq}"
    assert freq.get("uh") == 1, f"Expected uh=1, got {freq}"
    assert freq.get("basically") == 1, f"Expected basically=1, got {freq}"
    assert freq.get("actually") == 1, f"Expected actually=1, got {freq}"
    assert freq.get("you know") == 1, f"Expected you know=1, got {freq}"
    assert freq.get("like") == 1, f"Expected contextual like=1 (excluding 'I like Python'), got {freq}"
    assert freq.get("so") == 1, f"Expected contextual so=1 (excluding 'so that'), got {freq}"
    assert res["total_filler_words"] == 8
    assert res["filler_percentage"] > 10.0
    assert res["severity_level"] == "high"
    assert res["fillers_per_minute"] == 16.0
    assert res["most_frequent_fillers"][0]["word"] == "um"
    assert len(res["suggestions"]) >= 3
    print(f"PASS: Context-aware detection verified ({res['total_filler_words']} fillers, {res['filler_percentage']}%, {res['fillers_per_minute']}/min)")


def run_e2e():
    check_js_syntax()
    test_contextual_detection()
    init_db()

    session_id = None
    with TestClient(app) as client:
        # 1. Assessment report HTML serves updated script
        html_resp = client.get("/candidate-assessment-report")
        assert html_resp.status_code == 200
        assert "filler-word-analysis-section" in html_resp.text
        assert "AI Filler Word Detection" in html_resp.text
        print("PASS: /candidate-assessment-report renders filler-word UI script")

        # 2. Standalone analyze-text API
        text_resp = client.post("/api/v1/interviews/filler-analysis/analyze-text", json={
            "transcript": "Um, actually I basically redesigned the caching layer, you know, um, to cut latency.",
            "duration_seconds": 20.0,
        })
        assert text_resp.status_code == 200, text_resp.text
        t_data = text_resp.json()
        assert t_data["total_filler_words"] >= 5
        assert t_data["most_frequent_fillers"][0]["word"] == "um"
        print(f"PASS: POST /filler-analysis/analyze-text verified (total={t_data['total_filler_words']})")

        # 3. Authenticate candidate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        print("PASS: Candidate authenticated")

        # 4. Generate 2-question session
        gen = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Backend Engineer",
            "required_skills": ["Python", "PostgreSQL"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 15,
        })
        assert gen.status_code in (200, 201), gen.text
        session_id = gen.json()["session_id"]
        questions = gen.json()["questions"]

        # 5. Unauthenticated access rejected
        unauth = client.get(f"/api/v1/interviews/sessions/{session_id}/filler-analysis")
        assert unauth.status_code == 401
        print("PASS: Unauthenticated filler-analysis request rejected with HTTP 401")

        # 6. Submit Q1 and Q2 answers with filler words
        a1 = client.post(f"/api/v1/interviews/sessions/{session_id}/submit-answer", headers=headers, json={
            "question_id": questions[0]["id"],
            "question_text": questions[0]["question_text"],
            "category": questions[0]["category"],
            "transcript": "Um, so basically I worked on our PostgreSQL service. Actually we had a slow query, you know, um, and I added indexes so that latency dropped by 45 percent.",
            "duration_seconds": 30,
        })
        assert a1.status_code == 200, a1.text

        a2 = client.post(f"/api/v1/interviews/sessions/{session_id}/submit-answer", headers=headers, json={
            "question_id": questions[1]["id"],
            "question_text": questions[1]["question_text"],
            "category": questions[1]["category"],
            "transcript": "Uh, it was, like, a tough sprint, um, and I collaborated with the team to deliver clean API endpoints with automated tests.",
            "duration_seconds": 30,
        })
        assert a2.status_code == 200, a2.text

        # Verify answer-level rows persisted
        with SessionLocal() as db:
            ans_rows = db.query(FillerWordAnalysis).filter(
                FillerWordAnalysis.session_id == session_id,
                FillerWordAnalysis.analysis_scope == "answer",
            ).all()
            assert len(ans_rows) == 2, f"Expected 2 answer analyses, got {len(ans_rows)}"
        print("PASS: Per-answer FillerWordAnalysis rows persisted in DB (2 rows)")

        # 7. Complete interview & verify session-level analysis persisted + returned in report
        comp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers)
        assert comp.status_code == 200, comp.text
        comp_fw = comp.json()["metrics"]["filler_analysis"]
        assert comp_fw["total_filler_words"] >= 7
        assert comp_fw["most_frequent_fillers"][0]["word"] == "um"
        print(f"PASS: /complete includes filler_analysis (total={comp_fw['total_filler_words']}, pct={comp_fw['filler_percentage']}%)")

        # 8. GET /sessions/{id}/filler-analysis
        get_fw = client.get(f"/api/v1/interviews/sessions/{session_id}/filler-analysis", headers=headers)
        assert get_fw.status_code == 200, get_fw.text
        assert get_fw.json()["analysis_scope"] == "session"
        assert get_fw.json()["id"] is not None
        print(f"PASS: GET /filler-analysis returned stored DB row id={get_fw.json()['id']}")

        # 9. POST /sessions/{id}/filler-analysis (re-analyze / idempotent upsert)
        post_fw = client.post(f"/api/v1/interviews/sessions/{session_id}/filler-analysis", headers=headers)
        assert post_fw.status_code == 200, post_fw.text
        assert post_fw.json()["id"] == get_fw.json()["id"]
        print("PASS: POST /filler-analysis re-analyzed & upserted cleanly")

        # 10. GET /sessions/{id}/report includes filler_analysis
        rep = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert rep.status_code == 200, rep.text
        assert "filler_analysis" in rep.json()["metrics"]
        assert rep.json()["metrics"]["filler_analysis"]["total_filler_words"] == get_fw.json()["total_filler_words"]
        print("PASS: GET /report includes synced filler_analysis metrics")

    # Cleanup
    if session_id:
        with SessionLocal() as db:
            sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            if sess:
                db.delete(sess)
                db.commit()
        print(f"CLEANUP: Removed test session {session_id}")

    print("\nALL FILLER WORD DETECTION E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
