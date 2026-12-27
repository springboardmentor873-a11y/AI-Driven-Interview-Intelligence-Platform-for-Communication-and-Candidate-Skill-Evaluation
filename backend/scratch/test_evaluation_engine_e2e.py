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
from app.models.interview import InterviewSession, InterviewEvaluation
from app.services.evaluation_engine import InterviewEvaluationEngine, DEFAULT_EVALUATION_WEIGHTS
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


def test_deterministic_scoring():
    strong_ans = (
        "In my previous role, our FastAPI service backed by PostgreSQL experienced severe latency spikes during peak traffic. "
        "My responsibility was to diagnose the bottleneck and restore SLA compliance. "
        "I profiled slow queries using EXPLAIN ANALYZE, implemented Redis caching, tuned SQLAlchemy connection pooling, and added covering indexes. "
        "As a result, p95 API latency dropped by 62% and throughput increased 3x while maintaining 99.98% uptime."
    )
    weak_ans = "Um, like, basically I just fixed some stuff, uh, you know, it was kinda slow."

    s1 = InterviewEvaluationEngine.score_single_answer(
        question_text="How did you optimize a slow FastAPI and PostgreSQL service under high traffic?",
        transcript=strong_ans,
        required_skills=["FastAPI", "PostgreSQL", "Redis"],
        duration_seconds=32.0,
    )
    s2 = InterviewEvaluationEngine.score_single_answer(
        question_text="How did you optimize a slow FastAPI and PostgreSQL service under high traffic?",
        transcript=strong_ans,
        required_skills=["FastAPI", "PostgreSQL", "Redis"],
        duration_seconds=32.0,
    )
    w = InterviewEvaluationEngine.score_single_answer(
        question_text="How did you optimize a slow FastAPI and PostgreSQL service under high traffic?",
        transcript=weak_ans,
        required_skills=["FastAPI", "PostgreSQL", "Redis"],
        duration_seconds=12.0,
    )

    assert s1["overall_score"] == s2["overall_score"], "Scoring must be deterministic!"
    assert s1["overall_score"] > w["overall_score"] + 25.0, f"Expected strong >> weak: {s1['overall_score']} vs {w['overall_score']}"
    assert s1["category_scores"]["filler_word_control"] > w["category_scores"]["filler_word_control"]
    assert s1["category_scores"]["keyword_skill_match"] > w["category_scores"]["keyword_skill_match"]
    print(f"PASS: Deterministic scoring verified (strong={s1['overall_score']}, weak={w['overall_score']})")


def run_e2e():
    check_js("LIVE_INTERVIEW_SCRIPT", LIVE_INTERVIEW_SCRIPT)
    check_js("ASSESSMENT_REPORT_SCRIPT", ASSESSMENT_REPORT_SCRIPT)
    test_deterministic_scoring()
    assert abs(sum(DEFAULT_EVALUATION_WEIGHTS.values()) - 1.0) < 0.001

    init_db()
    session_id = None
    with TestClient(app) as client:
        # 1. Evaluation weights endpoint
        w_resp = client.get("/api/v1/interviews/evaluation/weights")
        assert w_resp.status_code == 200
        assert "eye_contact_percentage" in w_resp.json()["excluded_from_score"]
        assert "vocal_emotion_estimates" in w_resp.json()["excluded_from_score"]
        print("PASS: GET /evaluation/weights exposes transparent criteria & exclusions")

        # 2. Assessment report page includes evaluation UI
        p_resp = client.get("/candidate-assessment-report")
        assert p_resp.status_code == 200
        assert "comprehensive-evaluation-section" in p_resp.text
        print("PASS: /candidate-assessment-report serves comprehensive evaluation UI")

        # 3. Login candidate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 4. Generate 2-question session
        gen = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "React"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 20,
        })
        assert gen.status_code in (200, 201), gen.text
        session_id = gen.json()["session_id"]
        qs = gen.json()["questions"]

        # 5. Submit Q1 & Q2 answers
        client.post(f"/api/v1/interviews/sessions/{session_id}/submit-answer", headers=headers, json={
            "question_id": qs[0]["id"],
            "question_text": qs[0]["question_text"],
            "category": qs[0]["category"],
            "transcript": (
                "In my previous project, our FastAPI backend backed by PostgreSQL faced heavy latency spikes. "
                "I designed a Redis caching layer, optimized database indexes, and refactored async endpoints. "
                "As a result, response times improved by 55% and error rates dropped below 0.1%."
            ),
            "duration_seconds": 25,
        })
        client.post(f"/api/v1/interviews/sessions/{session_id}/submit-answer", headers=headers, json={
            "question_id": qs[1]["id"],
            "question_text": qs[1]["question_text"],
            "category": qs[1]["category"],
            "transcript": (
                "Um, so on the React frontend I basically built reusable hooks, memoized expensive components, "
                "and added Python integration tests in CI. That cut UI re-renders by 40 percent."
            ),
            "duration_seconds": 18,
        })

        # 6. Complete interview -> auto-evaluates & persists InterviewEvaluation
        comp = client.post(f"/api/v1/interviews/sessions/{session_id}/complete", headers=headers)
        assert comp.status_code == 200, comp.text
        base_score = comp.json()["metrics"]["evaluation"]["overall_score"]
        assert base_score > 0
        print(f"PASS: /complete auto-ran evaluation engine (base overall_score={base_score})")

        # 7. Verify eye-contact & vocal emotion data do NOT alter overall_score (0% weight)
        client.post(f"/api/v1/interviews/sessions/{session_id}/eye-contact", headers=headers, json={
            "consent_granted": True,
            "total_tracked_seconds": 60.0,
            "looking_at_camera_seconds": 10.0,
            "looking_away_seconds": 50.0,
            "looking_away_count": 12,
            "longest_away_seconds": 15.0,
        })
        client.post(f"/api/v1/interviews/sessions/{session_id}/vocal-analysis", headers=headers, json={
            "question_index": 0,
            "consent_granted": True,
            "telemetry": {
                "avg_rms": 0.02, "peak_rms": 0.05, "rms_std": 0.01,
                "zcr_mean": 0.05, "zcr_std": 0.01, "silence_ratio": 0.6, "duration_seconds": 20.0,
            },
        })
        reeval = client.post(f"/api/v1/interviews/sessions/{session_id}/evaluate", headers=headers, json={})
        assert reeval.status_code == 200, reeval.text
        assert reeval.json()["overall_score"] == base_score, (
            f"Eye-contact/vocal estimates MUST NOT alter overall_score! {reeval.json()['overall_score']} != {base_score}"
        )
        assert len(reeval.json()["optional_context_notes"]) == 2
        print("PASS: Verified 0% weight ethical guardrail (eye-contact & vocal estimates did not alter score)")

        # 8. Custom weights override test
        custom_eval = client.post(f"/api/v1/interviews/sessions/{session_id}/evaluate", headers=headers, json={
            "custom_weights": {"answer_relevance": 0.4, "keyword_skill_match": 0.3, "eye_contact": 0.99},
        })
        assert custom_eval.status_code == 200
        assert "eye_contact" not in custom_eval.json()["scoring_weights"]
        assert abs(sum(custom_eval.json()["scoring_weights"].values()) - 1.0) < 0.01
        print("PASS: Custom weights normalized & excluded unknown/non-scoring keys")

        # 9. Verify full /report includes ALL Milestone 3 modules
        rep = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert rep.status_code == 200
        m = rep.json()["metrics"]
        for key in ("evaluation", "filler_analysis", "vocal_analysis", "eye_contact_analysis"):
            assert key in m, f"Missing {key} in /report metrics"
        print("PASS: GET /report integrates evaluation, filler_analysis, vocal_analysis, and eye_contact_analysis")

        # 10. Confirm DB row persisted & linked to user_id + session_id
        with SessionLocal() as db:
            ev_row = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session_id).first()
            assert ev_row is not None and ev_row.user_id is not None
        print("PASS: InterviewEvaluation persisted in DB linked to candidate & session")

    if session_id:
        with SessionLocal() as db:
            s = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            if s:
                db.delete(s)
                db.commit()
        print(f"CLEANUP: Removed test session {session_id}")

    print("\nALL COMPREHENSIVE EVALUATION ENGINE E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
