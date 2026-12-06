from pathlib import Path
import tempfile

import httpx
from django.conf import settings

from .models import InterviewTranscript


def _analyze_completed_transcript(interview, answer, transcript):
    if answer is None:
        return
    answer.answer_text = transcript.text
    answer.save(update_fields=["answer_text"])
    from .assessment_service import analyze_communication, recompute_assessment

    analyze_communication(
        answer,
        duration_seconds=transcript.duration_seconds,
    )
    recompute_assessment(interview, ai_consent=False)


def transcribe_interview_recording(*, interview, answer=None):
    transcript, _ = InterviewTranscript.objects.update_or_create(
        answer=answer,
        interview=interview,
        defaults={
            "status": InterviewTranscript.Status.PENDING,
            "error_message": "",
        },
    )
    if not interview.recording:
        transcript.status = InterviewTranscript.Status.UNAVAILABLE
        transcript.error_message = "No interview recording is available."
        transcript.save(
            update_fields=["status", "error_message", "updated_at"]
        )
        return transcript

    provider = getattr(
        settings,
        "SPEECH_TRANSCRIPTION_PROVIDER",
        "unavailable",
    )
    try:
        if provider == "local":
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError(
                    "Local Whisper is not installed. Install faster-whisper "
                    "and configure SPEECH_TRANSCRIPTION_PROVIDER=local."
                ) from exc
            model = WhisperModel(
                "base",
                device="cpu",
                compute_type="int8",
            )
            with tempfile.NamedTemporaryFile(
                suffix=Path(interview.recording.name).suffix,
                delete=False,
            ) as temporary:
                for chunk in interview.recording.chunks():
                    temporary.write(chunk)
                temporary_path = temporary.name
            try:
                segments, info = model.transcribe(
                    temporary_path,
                    beam_size=5,
                )
                text = " ".join(
                    segment.text.strip()
                    for segment in segments
                    if segment.text.strip()
                )
            finally:
                Path(temporary_path).unlink(missing_ok=True)
            transcript.text = text
            transcript.language = getattr(info, "language", "") or ""
            transcript.provider = "local-whisper"
            transcript.duration_seconds = getattr(info, "duration", None)
            transcript.status = InterviewTranscript.Status.COMPLETED
            transcript.save()
            _analyze_completed_transcript(interview, answer, transcript)
            return transcript

        if provider == "openai":
            api_key = getattr(settings, "OPENAI_API_KEY", "")
            if not api_key:
                raise RuntimeError(
                    "Paid OpenAI transcription is not configured."
                )
            with interview.recording.open("rb") as recording:
                with httpx.Client(timeout=120) as client:
                    response = client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {api_key}"},
                        files={
                            "file": (
                                Path(interview.recording.name).name,
                                recording,
                                "application/octet-stream",
                            )
                        },
                        data={"model": "whisper-1", "response_format": "json"},
                    )
                    response.raise_for_status()
                    data = response.json()
            transcript.text = data.get("text", "")
            transcript.language = data.get("language", "") or ""
            transcript.provider = "openai-whisper"
            transcript.status = InterviewTranscript.Status.COMPLETED
            transcript.save()
            _analyze_completed_transcript(interview, answer, transcript)
            return transcript

        raise RuntimeError(
            "Speech transcription is unavailable. Configure "
            "SPEECH_TRANSCRIPTION_PROVIDER=local or explicit OpenAI consent."
        )
    except Exception as exc:
        transcript.status = InterviewTranscript.Status.FAILED
        transcript.error_message = str(exc)[:1000]
        transcript.provider = provider
        transcript.save(
            update_fields=[
                "status",
                "error_message",
                "provider",
                "updated_at",
            ]
        )
        return transcript
