"""Unit tests for Stage 2: audio validation, transcription, filler detection, and pace."""

import pytest

from app.ai.gemini import GeminiService
from app.candidate.speech_service import (
    aggregate_session_speech_metrics,
    calculate_speaking_pace,
    detect_filler_words,
    normalize_audio_mime,
    process_question_audio,
    validate_audio_upload,
)


def test_normalize_audio_mime_strips_codecs():
    assert normalize_audio_mime("audio/webm;codecs=opus") == "audio/webm"
    assert normalize_audio_mime("AUDIO/MP4") == "audio/mp4"
    assert normalize_audio_mime("text/plain") == ""


def test_validate_audio_upload_accepts_valid_headers():
    webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 64
    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32
    mp4 = b"\x00\x00\x00\x20ftypmp42" + b"\x00" * 32

    assert validate_audio_upload(webm, "audio/webm;codecs=opus", 30) == "audio/webm"
    assert validate_audio_upload(wav, "audio/wav", 20) == "audio/wav"
    assert validate_audio_upload(mp4, "audio/mp4", 25) == "audio/mp4"


def test_validate_audio_upload_rejects_empty_oversized_and_spoofed():
    with pytest.raises(ValueError, match="empty"):
        validate_audio_upload(b"", "audio/webm", 10)

    oversized = b"\x1a\x45\xdf\xa3" + b"0" * (2 * 1024 * 1024)
    with pytest.raises(ValueError, match="exceeds"):
        validate_audio_upload(oversized, "audio/webm", 10, max_size_mb=1)

    with pytest.raises(ValueError, match="Unsupported audio format"):
        validate_audio_upload(b"MZexecutable", "application/octet-stream", 10)

    with pytest.raises(ValueError, match="does not match a valid WAV"):
        validate_audio_upload(b"not-a-wav-file-data", "audio/wav", 10)

    with pytest.raises(ValueError, match="duration exceeds"):
        validate_audio_upload(
            b"RIFF\x00\x00\x00\x00WAVE", "audio/wav", 400, max_duration_seconds=300
        )


def test_detect_filler_words_handles_case_punctuation_and_legitimate_like():
    transcript = (
        "Um, I would like to explain our cache design. "
        "It looks like a Redis cluster, and, like, basically we used TTLs. "
        "UM... you know, actually we avoided bottlenecks. I mean, it worked well!"
    )
    res = detect_filler_words(transcript)

    assert res["spoken_word_count"] > 20
    assert res["per_filler_counts"]["um"] == 2
    assert res["per_filler_counts"]["basically"] == 1
    assert res["per_filler_counts"]["you know"] == 1
    assert res["per_filler_counts"]["actually"] == 1
    assert res["per_filler_counts"]["i mean"] == 1
    assert res["per_filler_counts"]["like"] == 1
    assert res["total_fillers"] == 7
    assert "um" in res["repeated_fillers"]
    assert res["filler_rate_percent"] > 0


def test_detect_filler_words_empty_transcript():
    res = detect_filler_words("   ")
    assert res["spoken_word_count"] == 0
    assert res["total_fillers"] == 0
    assert res["filler_rate_percent"] == 0.0


def test_calculate_speaking_pace():
    optimal = calculate_speaking_pace(130, 60)
    assert optimal["wpm"] == 130.0
    assert optimal["status"] == "completed"
    assert "Optimal" in optimal["pace_label"]

    fast = calculate_speaking_pace(100, 30)
    assert fast["wpm"] == 200.0
    assert "Fast" in fast["pace_label"]

    short = calculate_speaking_pace(10, 3)
    assert short["wpm"] is None
    assert short["status"] == "insufficient_duration"

    silent = calculate_speaking_pace(0, 20)
    assert silent["wpm"] is None
    assert silent["status"] == "no_speech"


async def test_process_question_audio_with_mocked_gemini(monkeypatch):
    service = GeminiService()

    async def fake_transcribe(audio_bytes, mime_type, context_question="", timeout_seconds=None):
        return {
            "transcript": (
                "Um, we partitioned the PostgreSQL table by tenant ID "
                "and, like, added composite indexes."
            ),
            "has_speech": True,
            "status": "completed",
            "ai_provider": "google_gemini",
            "model_used": "gemini-3.5-flash-lite",
            "error_message": None,
        }

    async def fake_comm(
        text,
        question_text="",
        job_role="Software Engineer",
        has_audio=False,
        timeout_seconds=None,
    ):
        return {
            "clarity_score": 84,
            "grammar_score": 88,
            "completeness_score": 80,
            "professional_tone_score": 86,
            "grammar_observations": ["Generally well structured."],
            "strengths": ["Clear technical terminology."],
            "weaknesses": ["Reduce opening filler words."],
            "status": "completed",
            "ai_provider": "google_gemini",
        }

    monkeypatch.setattr(service, "transcribe_audio", fake_transcribe)
    monkeypatch.setattr(service, "analyze_communication", fake_comm)

    webm_bytes = b"\x1a\x45\xdf\xa3" + b"\x00" * 100
    result = await process_question_audio(
        gemini=service,
        audio_bytes=webm_bytes,
        content_type="audio/webm;codecs=opus",
        duration_seconds=12,
        question_text="How did you optimize database scaling?",
        job_role="Backend Engineer",
    )

    assert result["transcription_status"] == "completed"
    assert "partitioned the PostgreSQL table" in result["audio_transcript"]
    assert result["filler_analysis"]["total_fillers"] == 2
    assert result["speaking_pace"]["wpm"] is not None
    assert result["communication_analysis"]["clarity_score"] == 84
    assert result["pronunciation"]["status"] == "unavailable"
    assert result["pronunciation"]["accuracy"] is None

    agg = aggregate_session_speech_metrics(None, 0, result)
    assert agg["status"] == "completed"
    assert agg["transcribed_question_count"] == 1
    assert agg["total_fillers"] == 2
    assert agg["pronunciation_status"] == "unavailable"
    assert agg["grammar_observations"] == ["Generally well structured."]
    assert agg["communication_strengths"] == ["Clear technical terminology."]
    assert agg["communication_weaknesses"] == ["Reduce opening filler words."]


async def test_process_question_audio_handles_transcription_failure(monkeypatch):
    service = GeminiService()

    async def fake_fail(audio_bytes, mime_type, context_question="", timeout_seconds=None):
        return {
            "transcript": None,
            "has_speech": False,
            "status": "failed",
            "ai_provider": "google_gemini",
            "model_used": "gemini-3.5-flash-lite",
            "error_message": "Could not transcribe audio recording.",
        }

    monkeypatch.setattr(service, "transcribe_audio", fake_fail)

    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32
    result = await process_question_audio(
        gemini=service,
        audio_bytes=wav,
        content_type="audio/wav",
        duration_seconds=15,
        question_text="Tell me about yourself.",
        job_role="Software Engineer",
    )

    assert result["transcription_status"] == "failed"
    assert result["audio_transcript"] is None
    assert result["filler_analysis"] is None
    assert result["speaking_pace"] is None
    assert result["communication_analysis"] is None
