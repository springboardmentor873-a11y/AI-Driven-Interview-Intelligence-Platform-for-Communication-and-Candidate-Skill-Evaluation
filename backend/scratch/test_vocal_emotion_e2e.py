import io
import os
import sys
import wave
import math
import struct
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.interview import InterviewSession, VocalEmotionAnalysis
from app.services.vocal_emotion_service import VocalEmotionAnalysisService, VOCAL_DISCLAIMER
from app.web_routes import LIVE_INTERVIEW_SCRIPT, ASSESSMENT_REPORT_SCRIPT


def make_varied_wav(duration: float = 2.0, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        nframes = int(rate * duration)
        frames = bytearray()
        for i in range(nframes):
            t = i / rate
            # Modulated amplitude + pitch to simulate expressive speech
            amp = 7000 + 3500 * math.sin(2.0 * math.pi * 1.8 * t)
            freq = 220 + 80 * math.sin(2.0 * math.pi * 2.5 * t)
            val = int(amp * math.sin(2.0 * math.pi * freq * t))
            frames.extend(struct.pack("<h", max(-32768, min(32767, val))))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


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

    # Test WAV acoustic DSP extraction
    wav_bytes = make_varied_wav(duration=2.0)
    tel = VocalEmotionAnalysisService.extract_wav_telemetry(wav_bytes)
    assert tel is not None and tel["duration_seconds"] > 1.5
    est = VocalEmotionAnalysisService.analyze_from_telemetry(tel, source="wav_acoustic")
    assert 0 <= est["speaking_confidence_indicator"] <= 100
    assert 0 <= est["vocal_energy_score"] <= 100
    assert 0 <= est["speech_variation_score"] <= 100
    assert 0 <= est["speaking_consistency_score"] <= 100
    assert est["disclaimer"] == VOCAL_DISCLAIMER
    assert abs(sum(est["estimated_tone_indicators"].values()) - 1.0) < 0.05
    print(f"PASS: WAV acoustic DSP verified (confidence_ind={est['speaking_confidence_indicator']}, energy={est['vocal_energy_score']})")

    init_db()
    session_id = None
    with TestClient(app) as client:
        # 1. Pages serve updated UI
        p1 = client.get("/live-mock-interview")
        p2 = client.get("/candidate-assessment-report")
        assert p1.status_code == 200 and "vocal-consent-toggle" in p1.text
        assert p2.status_code == 200 and "vocal-emotion-analysis-section" in p2.text
        print("PASS: Frontend pages include consent toggle & report visuals")

        # 2. Authenticate candidate
        login = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 3. Generate session
        gen = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Product Engineer",
            "required_skills": ["React", "FastAPI"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 15,
        })
        assert gen.status_code in (200, 201), gen.text
        session_id = gen.json()["session_id"]

        # 4. Submitting telemetry WITHOUT consent is blocked (403)
        blocked = client.post(
            f"/api/v1/interviews/sessions/{session_id}/vocal-analysis",
            headers=headers,
            json={
                "question_index": 0,
                "consent_granted": False,
                "telemetry": tel,
            },
        )
        assert blocked.status_code == 403, f"Expected 403, got {blocked.status_code}"
        print("PASS: Vocal analysis strictly blocked without explicit consent (HTTP 403)")

        # 5. Grant explicit consent
        consent_on = client.post(
            f"/api/v1/interviews/sessions/{session_id}/vocal-analysis/consent",
            headers=headers,
            json={"consent_granted": True},
        )
        assert consent_on.status_code == 200 and consent_on.json()["consent_granted"] is True
        print("PASS: Candidate opt-in consent recorded")

        # 6. Submit Q1 & Q2 acoustic telemetry
        v1 = client.post(
            f"/api/v1/interviews/sessions/{session_id}/vocal-analysis",
            headers=headers,
            json={"question_index": 0, "consent_granted": True, "telemetry": tel},
        )
        assert v1.status_code == 200 and v1.json()["consent_granted"] is True
        v2 = client.post(
            f"/api/v1/interviews/sessions/{session_id}/vocal-analysis",
            headers=headers,
            json={
                "question_index": 1,
                "consent_granted": True,
                "telemetry": {
                    "avg_rms": 0.14,
                    "peak_rms": 0.28,
                    "rms_std": 0.05,
                    "zcr_mean": 0.08,
                    "zcr_std": 0.03,
                    "silence_ratio": 0.18,
                    "duration_seconds": 25.0,
                },
            },
        )
        assert v2.status_code == 200
        assert v2.json()["duration_seconds"] > 25.0
        print(f"PASS: Multi-answer vocal estimates aggregated (dur={v2.json()['duration_seconds']}s, conf_ind={v2.json()['speaking_confidence_indicator']})")

        # 7. GET /vocal-analysis & /report integration
        get_v = client.get(f"/api/v1/interviews/sessions/{session_id}/vocal-analysis", headers=headers)
        assert get_v.status_code == 200 and get_v.json()["disclaimer"] == VOCAL_DISCLAIMER
        rep = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert rep.status_code == 200 and "vocal_analysis" in rep.json()["metrics"]
        print("PASS: GET /vocal-analysis and /report include synced estimate + disclaimer")

        # 8. Revoke consent deletes all vocal records immediately
        consent_off = client.post(
            f"/api/v1/interviews/sessions/{session_id}/vocal-analysis/consent",
            headers=headers,
            json={"consent_granted": False},
        )
        assert consent_off.status_code == 200 and consent_off.json()["consent_granted"] is False
        with SessionLocal() as db:
            remaining = db.query(VocalEmotionAnalysis).filter(
                VocalEmotionAnalysis.session_id == session_id
            ).count()
            assert remaining == 0, f"Expected 0 rows after revoke, found {remaining}"
        print("PASS: Revoking consent purged all vocal analysis records from DB")

        # 9. Verify report omits vocal_analysis after revocation
        rep_after = client.get(f"/api/v1/interviews/sessions/{session_id}/report", headers=headers)
        assert "vocal_analysis" not in rep_after.json()["metrics"]
        print("PASS: Assessment report cleanly omits vocal_analysis after consent revocation")

        # 10. DELETE endpoint check
        del_resp = client.delete(f"/api/v1/interviews/sessions/{session_id}/vocal-analysis", headers=headers)
        assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True
        print("PASS: DELETE /vocal-analysis verified")

    if session_id:
        with SessionLocal() as db:
            s = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            if s:
                db.delete(s)
                db.commit()
        print(f"CLEANUP: Removed test session {session_id}")

    print("\nALL VOCAL EMOTION ANALYSIS E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e()
