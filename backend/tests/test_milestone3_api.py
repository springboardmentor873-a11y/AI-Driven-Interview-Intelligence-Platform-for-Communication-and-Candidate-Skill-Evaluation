"""End-to-end API integration and RBAC tests for Milestone 3 monitoring endpoints."""

from types import SimpleNamespace

import cv2
import numpy as np

from app.ai.gemini import GeminiService
from app.candidate import vision_service
from tests.auth.helpers import bearer, user_with_token


def _make_sample_jpeg() -> bytes:
    rng = np.random.default_rng(11)
    img = rng.integers(85, 175, size=(120, 160, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


async def test_monitoring_consent_revocation_and_written_only_flow(client, session):
    _user, token = await user_with_token(client, session, ("candidate",), "m3_consent@example.com")

    gen = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(token),
        json={"job_role": "Backend Engineer", "category": "Technical", "question_count": 2},
    )
    assert gen.status_code == 201
    iv_id = gen.json()["id"]
    assert gen.json()["monitoring_consent"] is False
    assert gen.json()["monitoring_status"] == "not_started"

    # Unconsented audio and video-frame uploads must be rejected with 403
    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32
    audio_blocked = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(token),
        data={"question_index": "0", "duration_seconds": "15"},
        files={"file": ("ans.wav", wav, "audio/wav")},
    )
    assert audio_blocked.status_code == 403

    frame_blocked = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/video-frames",
        headers=bearer(token),
        files={"file": ("frame.jpg", _make_sample_jpeg(), "image/jpeg")},
    )
    assert frame_blocked.status_code == 403

    # Grant consent
    consent_on = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/consent",
        headers=bearer(token),
        json={"consented": True},
    )
    assert consent_on.status_code == 200
    assert consent_on.json()["monitoring_consent"] is True
    assert consent_on.json()["monitoring_status"] == "active"

    # Revoke consent immediately
    consent_off = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/consent",
        headers=bearer(token),
        json={"consented": False},
    )
    assert consent_off.status_code == 200
    assert consent_off.json()["monitoring_consent"] is False
    assert consent_off.json()["monitoring_status"] == "revoked"
    assert consent_off.json()["consent_revoked_at"] is not None

    # After revocation, audio/video uploads are blocked again with 403
    audio_after_revoke = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(token),
        data={"question_index": "0", "duration_seconds": "15"},
        files={"file": ("ans.wav", wav, "audio/wav")},
    )
    assert audio_after_revoke.status_code == 403

    # Candidate can still complete written-only interview transparently
    save_ans = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/answers",
        headers=bearer(token),
        json={
            "question_index": 0,
            "answer": "Asynchronous queues decouple slow email and PDF generation tasks cleanly.",
            "duration_seconds": 30,
        },
    )
    assert save_ans.status_code == 200

    submit = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/submit",
        headers=bearer(token),
        json={"duration_seconds": 45},
    )
    assert submit.status_code == 200
    body = submit.json()
    assert body["status"] == "completed"
    ev = body["evaluation"]
    assert ev["pillar_scores"]["confidence"] is None
    assert ev["scoring_breakdown"]["is_complete_assessment"] is False
    assert ev["scoring_breakdown"]["available_weight_coverage"] == 0.75
    assert ev["scoring_breakdown"]["assessment_completeness"] == "partial_written_only"


async def test_audio_vision_and_separate_answer_preservation_end_to_end(
    client, session, monkeypatch
):
    cand_user, cand_token = await user_with_token(
        client, session, ("candidate",), "m3_full@example.com"
    )
    _rec_user, rec_token = await user_with_token(
        client, session, ("recruiter",), "m3_recruiter@example.com"
    )
    _other_user, other_token = await user_with_token(
        client, session, ("candidate",), "m3_other@example.com"
    )

    async def fake_transcribe(
        self, audio_bytes, mime_type, context_question="", timeout_seconds=None
    ):
        return {
            "transcript": (
                "Um, we use Redis cache-aside with TTL and, like, "
                "distributed locks to prevent cache stampedes."
            ),
            "has_speech": True,
            "status": "completed",
            "ai_provider": "google_gemini",
            "model_used": "gemini-3.5-flash-lite",
            "error_message": None,
        }

    async def fake_comm(
        self,
        text,
        question_text="",
        job_role="Software Engineer",
        has_audio=False,
        timeout_seconds=None,
    ):
        return {
            "clarity_score": 85,
            "grammar_score": 88,
            "completeness_score": 82,
            "professional_tone_score": 90,
            "grammar_observations": ["Clean technical phrasing."],
            "strengths": ["Clear breakdown of caching tradeoffs."],
            "weaknesses": ["Trim introductory filler words."],
            "status": "completed",
            "ai_provider": "google_gemini",
        }

    monkeypatch.setattr(GeminiService, "transcribe_audio", fake_transcribe)
    monkeypatch.setattr(GeminiService, "analyze_communication", fake_comm)

    class FakeLandmarker:
        def detect(self, mp_image):
            cats = [
                SimpleNamespace(category_name="mouthSmileLeft", score=0.35),
                SimpleNamespace(category_name="mouthSmileRight", score=0.36),
            ]
            return SimpleNamespace(
                face_landmarks=[["lm"]],
                face_blendshapes=[cats],
                facial_transformation_matrixes=[np.eye(4)],
            )

    monkeypatch.setattr(vision_service, "_get_face_landmarker", lambda _p=None: FakeLandmarker())

    # Start interview & grant consent
    gen = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(cand_token),
        json={"job_role": "Full Stack Developer", "category": "Technical", "question_count": 2},
    )
    iv_id = gen.json()["id"]

    await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/consent",
        headers=bearer(cand_token),
        json={"consented": True},
    )

    # Type manual answer first
    typed_text = "Manual notes: Redis cache-aside with TTL."
    await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/answers",
        headers=bearer(cand_token),
        json={"question_index": 0, "answer": typed_text, "duration_seconds": 20},
    )

    # Upload spoken audio for same question
    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64
    audio_res = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(cand_token),
        data={"question_index": "0", "duration_seconds": "15"},
        files={"file": ("q0.wav", wav, "audio/wav")},
    )
    assert audio_res.status_code == 200, audio_res.text
    audio_body = audio_res.json()
    assert audio_body["transcription_status"] == "completed"
    assert audio_body["filler_analysis"]["total_fillers"] == 2
    assert audio_body["pronunciation_status"] == "unavailable"

    # Confirm manually typed answer was NOT overwritten
    session_check = await client.get(
        f"/api/v1/candidate/interviews/{iv_id}",
        headers=bearer(cand_token),
    )
    resp0 = session_check.json()["responses"][0]
    assert resp0["answer"] == typed_text
    assert "Redis cache-aside" in resp0["audio_transcript"]

    # Send 3 sampled webcam frames
    jpg = _make_sample_jpeg()
    for _i in range(3):
        vr = await client.post(
            f"/api/v1/candidate/interviews/{iv_id}/video-frames",
            headers=bearer(cand_token),
            files={"file": ("frame.jpg", jpg, "image/jpeg")},
        )
        assert vr.status_code == 200
        assert vr.json()["frame_status"] == "valid"
        assert vr.json()["observable_expression"] == "smiling_engaged"

    # Candidate B cannot upload audio, send frames, or grant consent to Candidate A's session
    for path, kwargs in [
        (f"/api/v1/candidate/interviews/{iv_id}/consent", {"json": {"consented": False}}),
        (
            f"/api/v1/candidate/interviews/{iv_id}/audio",
            {"data": {"question_index": "0"}, "files": {"file": ("a.wav", wav, "audio/wav")}},
        ),
        (
            f"/api/v1/candidate/interviews/{iv_id}/video-frames",
            {"files": {"file": ("f.jpg", jpg, "image/jpeg")}},
        ),
    ]:
        forbidden_other = await client.post(path, headers=bearer(other_token), **kwargs)
        assert forbidden_other.status_code == 404

    # Submit complete interview
    submit_res = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/submit",
        headers=bearer(cand_token),
        json={"duration_seconds": 60},
    )
    assert submit_res.status_code == 200
    completed = submit_res.json()
    ev = completed["evaluation"]
    assert ev["scoring_breakdown"]["is_complete_assessment"] is True
    assert ev["scoring_breakdown"]["available_weight_coverage"] == 1.0
    assert ev["pillar_scores"]["confidence"] is not None
    assert ev["question_evaluations"][0]["submitted_answer"] == typed_text
    assert ev["question_evaluations"][0]["audio_transcript"] is not None

    # Candidate cannot access recruiter endpoints (403)
    rec_denied = await client.get(
        f"/api/v1/recruiter/candidates/{cand_user.id}",
        headers=bearer(cand_token),
    )
    assert rec_denied.status_code == 403

    # Recruiter CAN view candidate monitoring & weighted evaluation under RBAC
    rec_ok = await client.get(
        f"/api/v1/recruiter/candidates/{cand_user.id}",
        headers=bearer(rec_token),
    )
    assert rec_ok.status_code == 200
    rec_iv = rec_ok.json()["interviews"][0]
    assert rec_iv["speech_metrics"]["total_fillers"] == 2
    assert rec_iv["vision_metrics"]["eye_contact_percentage"] == 100.0
    assert rec_iv["evaluation"]["scoring_breakdown"]["is_complete_assessment"] is True

    # Completed session rejects late audio/video uploads and consent re-enable (409)
    late_audio = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(cand_token),
        data={"question_index": "0", "duration_seconds": "10"},
        files={"file": ("late.wav", wav, "audio/wav")},
    )
    assert late_audio.status_code == 409

    late_frame = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/video-frames",
        headers=bearer(cand_token),
        files={"file": ("late.jpg", jpg, "image/jpeg")},
    )
    assert late_frame.status_code == 409

    late_consent = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/consent",
        headers=bearer(cand_token),
        json={"consented": True},
    )
    assert late_consent.status_code == 409

    # Re-running /evaluate preserves separate typed/transcript fields and weighted scores
    re_eval = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/evaluate",
        headers=bearer(cand_token),
    )
    assert re_eval.status_code == 200
    re_ev = re_eval.json()["evaluation"]
    assert re_ev["question_evaluations"][0]["submitted_answer"] == typed_text
    assert "Redis cache-aside" in re_ev["question_evaluations"][0]["audio_transcript"]
    assert re_ev["scoring_breakdown"]["is_complete_assessment"] is True


async def test_monitoring_input_validation_errors_via_http(client, session):
    _user, token = await user_with_token(
        client, session, ("candidate",), "m3_validation@example.com"
    )
    gen = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(token),
        json={"job_role": "Data Analyst", "category": "Technical", "question_count": 1},
    )
    iv_id = gen.json()["id"]
    await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/consent",
        headers=bearer(token),
        json={"consented": True},
    )

    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32
    bad_idx = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(token),
        data={"question_index": "5", "duration_seconds": "10"},
        files={"file": ("q5.wav", wav, "audio/wav")},
    )
    assert bad_idx.status_code == 400

    bad_audio = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/audio",
        headers=bearer(token),
        data={"question_index": "0", "duration_seconds": "10"},
        files={"file": ("bad.wav", b"not-wav", "audio/wav")},
    )
    assert bad_audio.status_code == 400

    bad_frame = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/video-frames",
        headers=bearer(token),
        files={"file": ("bad.jpg", b"not-jpeg", "image/jpeg")},
    )
    assert bad_frame.status_code == 400


async def test_submit_is_idempotent_and_ai_failure_does_not_fabricate_scores(
    client, session, monkeypatch
):
    """Duplicate submissions do not re-run AI, and live AI failures leave score as None cleanly."""
    _user, token = await user_with_token(
        client, session, ("candidate",), "m3_submit_safety@example.com"
    )

    gen = await client.post(
        "/api/v1/candidate/interviews/generate",
        headers=bearer(token),
        json={"job_role": "Backend Engineer", "category": "Technical", "question_count": 1},
    )
    iv_id = gen.json()["id"]

    await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/answers",
        headers=bearer(token),
        json={
            "question_index": 0,
            "answer": "Use idempotency keys and database transactions.",
            "duration_seconds": 30,
        },
    )

    # Simulate configured AI provider failing on submit
    async def fail_eval(*args, **kwargs):
        raise RuntimeError("Upstream AI timeout")

    monkeypatch.setattr(GeminiService, "evaluate_interview_answers", fail_eval)

    submit_fail = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/submit",
        headers=bearer(token),
        json={"duration_seconds": 35},
    )
    assert submit_fail.status_code == 200
    failed_body = submit_fail.json()
    assert failed_body["status"] == "completed"
    assert failed_body["evaluation_status"] == "failed"
    assert failed_body["score"] is None
    assert (
        failed_body["responses"][0]["answer"]
        == "Use idempotency keys and database transactions."
    )

    # Retrying /evaluate while AI still fails returns 503 and preserves None score
    retry_still_down = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/evaluate",
        headers=bearer(token),
    )
    assert retry_still_down.status_code == 503

    # Restore healthy evaluation and retry cleanly
    eval_calls = 0

    async def ok_eval(*args, **kwargs):
        nonlocal eval_calls
        eval_calls += 1
        return {
            "overall_score": 82,
            "technical_proficiency": 84,
            "communication_and_clarity": 80,
            "problem_solving": 80,
            "relevance_and_depth": 82,
            "summary": "Clear explanation of idempotent transactions.",
            "key_strengths": ["Concrete idempotency pattern."],
            "key_gaps": ["Mention retry backoff."],
            "recommended_topics": ["Distributed Transactions"],
            "next_steps": ["Practice failure recovery scenarios."],
            "question_evaluations": [
                {
                    "question_order": 1,
                    "question": failed_body["questions"][0]["question_text"],
                    "status": "answered",
                    "score": 8,
                    "what_went_well": "Good coverage.",
                    "areas_for_improvement": "Add TTL details.",
                    "suggestions": "Discuss storage cleanup.",
                    "sample_strong_answer": "Store idempotency key with TTL...",
                }
            ],
            "ai_provider": "google_gemini",
            "status": "verified_live_ai",
        }

    monkeypatch.setattr(GeminiService, "evaluate_interview_answers", ok_eval)

    retry_ok = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/evaluate",
        headers=bearer(token),
    )
    assert retry_ok.status_code == 200
    assert retry_ok.json()["evaluation_status"] == "completed"
    assert retry_ok.json()["score"] is not None
    assert eval_calls == 1

    # Duplicate submit returns persisted completed session without invoking AI again
    dup_submit = await client.post(
        f"/api/v1/candidate/interviews/{iv_id}/submit",
        headers=bearer(token),
        json={"duration_seconds": 99},
    )
    assert dup_submit.status_code == 200
    assert dup_submit.json()["score"] == retry_ok.json()["score"]
    assert eval_calls == 1
