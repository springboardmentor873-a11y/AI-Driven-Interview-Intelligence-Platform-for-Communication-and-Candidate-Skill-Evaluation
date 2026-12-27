import io
import os
import sys
import wave
import math
import struct
import shutil
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.interview import InterviewSession, InterviewAnswer, InterviewTranscription
from app.web_routes import LIVE_INTERVIEW_SCRIPT


def make_wav_bytes(freq: float = 440.0, duration: float = 1.0, amplitude: int = 8000, rate: int = 16000) -> bytes:
    """Generates a valid PCM WAV audio clip in memory."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        nframes = int(rate * duration)
        frames = bytearray()
        for i in range(nframes):
            val = int(amplitude * math.sin(2.0 * math.pi * freq * i / rate))
            frames.extend(struct.pack("<h", max(-32768, min(32767, val))))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def check_frontend_js_syntax():
    js = LIVE_INTERVIEW_SCRIPT
    if "<script>" in js:
        js = js.split("<script>", 1)[1]
    if "</script>" in js:
        js = js.rsplit("</script>", 1)[0]
    tmp_js = BACKEND_DIR / "scratch" / "_check_stt_js.js"
    tmp_js.write_text(js, encoding="utf-8")
    try:
        res = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True)
        if res.returncode != 0:
            raise AssertionError(f"JS syntax error:\n{res.stderr}")
        print("PASS: Frontend LIVE_INTERVIEW_SCRIPT passed node --check")
    finally:
        if tmp_js.exists():
            tmp_js.unlink()


def run_e2e_tests():
    check_frontend_js_syntax()
    init_db()

    created_session_id = None
    with TestClient(app) as client:
        # 1. Page renders cleanly
        page_resp = client.get("/live-mock-interview")
        assert page_resp.status_code == 200, f"Expected 200, got {page_resp.status_code}"
        assert "uploadAudioForTranscription" in page_resp.text
        assert "stt-inline-toolbar" in page_resp.text
        print("PASS: /live-mock-interview serves updated STT UI and JS")

        # 2. STT Status endpoint
        stt_status = client.get("/api/v1/interviews/stt/status")
        assert stt_status.status_code == 200, stt_status.text
        status_json = stt_status.json()
        assert status_json["available"] is True
        assert status_json["browser_fallback_supported"] is True
        print(f"PASS: /stt/status -> active_provider={status_json['active_provider']}")

        # 3. Login as seeded candidate
        login_resp = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        assert login_resp.status_code == 200, login_resp.text
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("PASS: Candidate authenticated")

        # 4. Generate a 2-question interview session
        gen_resp = client.post("/api/v1/interviews/generate", headers=headers, json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 2,
            "duration_minutes": 20,
        })
        assert gen_resp.status_code in (200, 201), gen_resp.text
        gen_data = gen_resp.json()
        created_session_id = gen_data["session_id"]
        questions = gen_data["questions"]
        assert len(questions) == 2
        print(f"PASS: Created interview session {created_session_id} with {len(questions)} questions")

        # 5. Unauthenticated upload rejected (401)
        tone_wav = make_wav_bytes(amplitude=9000, duration=1.0)
        unauth_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            files={"audio_file": ("q1.wav", tone_wav, "audio/wav")},
            data={"question_text": questions[0]["question_text"], "question_index": "0"},
        )
        assert unauth_resp.status_code == 401, f"Expected 401, got {unauth_resp.status_code}"
        print("PASS: Unauthenticated transcribe rejected with HTTP 401")

        # 6. Empty audio upload rejected (400)
        empty_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("empty.wav", b"", "audio/wav")},
            data={"question_text": questions[0]["question_text"], "question_index": "0"},
        )
        assert empty_resp.status_code == 400, f"Expected 400, got {empty_resp.status_code}: {empty_resp.text}"
        print("PASS: Empty audio rejected with HTTP 400")

        # 7. Unsupported file format rejected (400)
        bad_fmt = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("notes.txt", b"hello world", "text/plain")},
            data={"question_text": questions[0]["question_text"], "question_index": "0"},
        )
        assert bad_fmt.status_code == 400, f"Expected 400, got {bad_fmt.status_code}: {bad_fmt.text}"
        print("PASS: Unsupported format rejected with HTTP 400")

        # 8. Silent WAV handled gracefully as status='empty'
        silent_wav = make_wav_bytes(amplitude=0, duration=0.8)
        silent_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("silent.wav", silent_wav, "audio/wav")},
            data={
                "question_id": questions[0]["id"],
                "question_text": questions[0]["question_text"],
                "question_index": "0",
                "duration_seconds": "0.8",
            },
        )
        assert silent_resp.status_code == 200, silent_resp.text
        silent_data = silent_resp.json()
        assert silent_data["status"] == "empty"
        assert silent_data["word_count"] == 0
        print("PASS: Silent WAV detected cleanly with status='empty'")

        # 9. Valid audio transcription for Q1
        tx1_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("q1.wav", tone_wav, "audio/wav")},
            data={
                "question_id": questions[0]["id"],
                "question_text": questions[0]["question_text"],
                "question_index": "0",
                "duration_seconds": "18.5",
                "client_transcript": "in my previous role I designed a FastAPI service backed by PostgreSQL with connection pooling and reduced latency by 40 percent.",
            },
        )
        assert tx1_resp.status_code == 200, tx1_resp.text
        tx1 = tx1_resp.json()
        assert tx1["status"] == "completed"
        assert tx1["transcript_text"].startswith("In my previous role")
        assert tx1["word_count"] > 10
        assert tx1["session_id"] == created_session_id
        assert tx1["question_key"] == questions[0]["id"]
        assert tx1["question_index"] == 0
        print(f"PASS: Q1 transcribed & persisted (id={tx1['id']}, words={tx1['word_count']}, provider={tx1['stt_provider']})")

        # 10. Submit Q1 answer linked to transcription_id
        ans1_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/submit-answer",
            headers=headers,
            json={
                "question_id": questions[0]["id"],
                "question_text": questions[0]["question_text"],
                "category": questions[0]["category"],
                "transcript": tx1["transcript_text"],
                "duration_seconds": 19,
                "transcription_id": tx1["id"],
            },
        )
        assert ans1_resp.status_code == 200, ans1_resp.text
        ans1 = ans1_resp.json()
        assert ans1["transcription_id"] == tx1["id"]
        print(f"PASS: Q1 answer linked to transcription_id={ans1['transcription_id']} (score={ans1['score']})")

        # 11. Valid audio transcription for Q2 (multiple answers in one session)
        tx2_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("q2.wav", tone_wav, "audio/wav")},
            data={
                "question_id": questions[1]["id"],
                "question_text": questions[1]["question_text"],
                "question_index": "1",
                "duration_seconds": "14.2",
                "client_transcript": "to scale our backend we introduced Redis caching, indexed hot PostgreSQL columns, and monitored throughput metrics with dashboards.",
            },
        )
        assert tx2_resp.status_code == 200, tx2_resp.text
        tx2 = tx2_resp.json()
        assert tx2["question_index"] == 1
        assert tx2["question_key"] == questions[1]["id"]
        print(f"PASS: Q2 transcribed & persisted independently (id={tx2['id']}, words={tx2['word_count']})")

        # 12. List transcriptions for session
        list_resp = client.get(
            f"/api/v1/interviews/sessions/{created_session_id}/transcriptions",
            headers=headers,
        )
        assert list_resp.status_code == 200, list_resp.text
        tx_list = list_resp.json()
        assert len(tx_list) == 3  # silent attempt + Q1 + Q2
        q2_filtered = client.get(
            f"/api/v1/interviews/sessions/{created_session_id}/transcriptions?question_index=1",
            headers=headers,
        ).json()
        assert len(q2_filtered) == 1 and q2_filtered[0]["id"] == tx2["id"]
        print(f"PASS: List/filter transcriptions returned {len(tx_list)} total, 1 for Q2")

        # 13. Get single transcription
        get_one = client.get(f"/api/v1/interviews/transcriptions/{tx1['id']}", headers=headers)
        assert get_one.status_code == 200 and get_one.json()["id"] == tx1["id"]
        print("PASS: GET /transcriptions/{id} verified")

        # 14. Submit Q2 and complete session
        ans2_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/submit-answer",
            headers=headers,
            json={
                "question_id": questions[1]["id"],
                "question_text": questions[1]["question_text"],
                "category": questions[1]["category"],
                "transcript": tx2["transcript_text"],
                "duration_seconds": 15,
                "transcription_id": tx2["id"],
            },
        )
        assert ans2_resp.status_code == 200, ans2_resp.text

        comp_resp = client.post(f"/api/v1/interviews/sessions/{created_session_id}/complete", headers=headers)
        assert comp_resp.status_code == 200, comp_resp.text
        assert comp_resp.json()["status"] == "completed"
        print(f"PASS: Session completed (overall_score={comp_resp.json()['overall_score']})")

        # 15. Transcribing on completed session is blocked (400)
        blocked_resp = client.post(
            f"/api/v1/interviews/sessions/{created_session_id}/transcribe",
            headers=headers,
            files={"audio_file": ("late.wav", tone_wav, "audio/wav")},
            data={"question_text": "Late question", "question_index": "0"},
        )
        assert blocked_resp.status_code == 400
        print("PASS: Transcription on completed session blocked with HTTP 400")

        # 16. Delete single transcription
        del_resp = client.delete(f"/api/v1/interviews/transcriptions/{silent_data['id']}", headers=headers)
        assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True
        print("PASS: DELETE /transcriptions/{id} verified")

    # Clean up test DB records and uploaded audio dir
    if created_session_id:
        with SessionLocal() as db:
            sess = db.query(InterviewSession).filter(InterviewSession.id == created_session_id).first()
            if sess:
                db.delete(sess)
                db.commit()
        audio_dir = BACKEND_DIR / "uploads" / "audio" / created_session_id
        if audio_dir.exists():
            shutil.rmtree(audio_dir, ignore_errors=True)
        print(f"CLEANUP: Removed test session {created_session_id} and temp audio files")

    print("\nALL STT E2E TESTS PASSED!")


if __name__ == "__main__":
    run_e2e_tests()
