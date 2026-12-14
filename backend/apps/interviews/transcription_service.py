from pathlib import Path
import tempfile

import httpx
from django.conf import settings

from .models import InterviewTranscript


SUPPORTED_TRANSCRIPTION_PROVIDERS = {"local", "openai"}
_WHISPER_MODEL_CACHE = {}


class TranscriptionDependencyError(RuntimeError):
    pass


def _decode_audio_for_whisper(file_path):
    """Decode audio stream to 16 kHz mono float32 PCM without PyAV metadata_errors."""
    import av
    import numpy as np

    with av.open(file_path) as container:
        if not container.streams.audio:
            raise RuntimeError("The recording does not contain an audio track.")
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        chunks = []
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32)


def _get_local_whisper_model():
    model_name = getattr(settings, "WHISPER_MODEL", "base") or "base"
    device = getattr(settings, "WHISPER_DEVICE", "cpu") or "cpu"
    compute_type = getattr(settings, "WHISPER_COMPUTE_TYPE", "int8") or "int8"
    cache_key = (model_name, device, compute_type)
    if cache_key not in _WHISPER_MODEL_CACHE:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise TranscriptionDependencyError(
                "Local Whisper is not installed. Install faster-whisper "
                "and configure SPEECH_TRANSCRIPTION_PROVIDER=local."
            ) from exc
        _WHISPER_MODEL_CACHE[cache_key] = WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type,
        )
    return _WHISPER_MODEL_CACHE[cache_key]


def _analyze_completed_transcript(
    interview,
    answer,
    transcript,
    *,
    ai_consent=False,
    word_details=None,
    preserve_answer_text=False,
):
    from .assessment_service import analyze_communication, recompute_assessment

    if answer is not None:
        if transcript.text.strip() and (not preserve_answer_text or not (answer.answer_text or "").strip()):
            answer.answer_text = transcript.text.strip()
            answer.save(update_fields=["answer_text"])
        analyze_communication(
            answer,
            duration_seconds=transcript.duration_seconds,
            word_details=word_details,
            text_override=transcript.text.strip() if preserve_answer_text else None,
        )
    recompute_assessment(interview, ai_consent=ai_consent)


def _mark_transcript_unavailable(transcript, *, provider, message):
    transcript.status = InterviewTranscript.Status.UNAVAILABLE
    transcript.error_message = message[:1000]
    transcript.provider = provider
    transcript.save(
        update_fields=["status", "error_message", "provider", "updated_at"]
    )
    return transcript


def transcribe_interview_recording(
    *,
    interview,
    answer=None,
    ai_consent=False,
    preserve_answer_text=False,
):
    transcript = InterviewTranscript.objects.filter(
        interview=interview,
        answer=answer,
    ).first()
    if transcript is None:
        transcript = InterviewTranscript.objects.create(
            interview=interview,
            answer=answer,
            status=InterviewTranscript.Status.PENDING,
            error_message="",
        )
    else:
        transcript.status = InterviewTranscript.Status.PENDING
        transcript.error_message = ""
        transcript.save(update_fields=["status", "error_message", "updated_at"])

    if not interview.recording:
        return _mark_transcript_unavailable(
            transcript,
            provider="",
            message="No interview recording is available.",
        )

    if not interview.recording.storage.exists(interview.recording.name):
        return _mark_transcript_unavailable(
            transcript,
            provider="",
            message="The interview recording file could not be found in storage.",
        )

    provider = (
        getattr(settings, "SPEECH_TRANSCRIPTION_PROVIDER", "unavailable")
        or "unavailable"
    ).strip().lower()

    if provider == "unavailable":
        return _mark_transcript_unavailable(
            transcript,
            provider="unavailable",
            message=(
                "Speech transcription is disabled (SPEECH_TRANSCRIPTION_PROVIDER=unavailable). "
                "Set SPEECH_TRANSCRIPTION_PROVIDER=local for offline transcription."
            ),
        )

    if provider not in SUPPORTED_TRANSCRIPTION_PROVIDERS:
        return _mark_transcript_unavailable(
            transcript,
            provider=provider[:40],
            message=(
                f"Unsupported speech transcription provider '{provider}'. "
                "Supported providers are 'local' and 'openai'."
            ),
        )

    if provider == "openai" and not ai_consent:
        return _mark_transcript_unavailable(
            transcript,
            provider="openai",
            message=(
                "External OpenAI transcription requires explicit user consent "
                "(ai_consent=true). No audio was sent."
            ),
        )

    try:
        if provider == "local":
            model = _get_local_whisper_model()
            with tempfile.NamedTemporaryFile(
                suffix=Path(interview.recording.name).suffix,
                delete=False,
            ) as temporary:
                with interview.recording.open("rb") as recording_file:
                    for chunk in recording_file.chunks():
                        temporary.write(chunk)
                temporary_path = temporary.name
            try:
                audio_input = _decode_audio_for_whisper(temporary_path)
                segments, info = model.transcribe(
                    audio_input,
                    beam_size=5,
                    word_timestamps=True,
                )
                segment_texts = []
                word_details = []
                for segment in segments:
                    if segment.text.strip():
                        segment_texts.append(segment.text.strip())
                    for word_item in getattr(segment, "words", None) or []:
                        word_details.append(
                            {
                                "word": getattr(word_item, "word", ""),
                                "probability": getattr(word_item, "probability", None),
                            }
                        )
                text = " ".join(segment_texts)
            finally:
                Path(temporary_path).unlink(missing_ok=True)
            transcript.text = text
            transcript.language = getattr(info, "language", "") or ""
            transcript.provider = "local-whisper"
            decoded_duration = (
                round(len(audio_input) / 16000.0, 2)
                if getattr(audio_input, "__len__", None) and len(audio_input) > 0
                else None
            )
            transcript.duration_seconds = getattr(info, "duration", None) or decoded_duration
            if not text.strip():
                transcript.status = InterviewTranscript.Status.FAILED
                transcript.error_message = "No speech was detected in the recording."
                transcript.save()
                return transcript
            transcript.status = InterviewTranscript.Status.COMPLETED
            transcript.save()
            _analyze_completed_transcript(
                interview,
                answer,
                transcript,
                ai_consent=ai_consent,
                word_details=word_details,
                preserve_answer_text=preserve_answer_text,
            )
            return transcript

        api_key = getattr(settings, "OPENAI_API_KEY", "")
        if not api_key:
            return _mark_transcript_unavailable(
                transcript,
                provider="openai",
                message="OpenAI transcription is not configured. Set OPENAI_API_KEY in backend/.env.",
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
        transcript.text = (data.get("text", "") or "").strip()
        transcript.language = data.get("language", "") or ""
        transcript.provider = "openai-whisper"
        if not transcript.text:
            transcript.status = InterviewTranscript.Status.FAILED
            transcript.error_message = "No speech was detected in the recording."
            transcript.save()
            return transcript
        transcript.status = InterviewTranscript.Status.COMPLETED
        transcript.save()
        _analyze_completed_transcript(
            interview,
            answer,
            transcript,
            ai_consent=ai_consent,
            preserve_answer_text=preserve_answer_text,
        )
        return transcript
    except TranscriptionDependencyError as exc:
        return _mark_transcript_unavailable(
            transcript,
            provider=provider,
            message=str(exc),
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


from celery import shared_task
from django.db import transaction


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def run_transcription_task(
    self,
    interview_id: int,
    answer_id: int | None = None,
    ai_consent: bool = False,
    preserve_answer_text: bool = False,
):
    from .models import Answer, Interview, TaskStatus

    task_record = TaskStatus.objects.filter(task_id=self.request.id).first()
    if task_record:
        task_record.status = TaskStatus.State.PROCESSING
        task_record.save(update_fields=["status", "updated_at"])

    try:
        interview = Interview.objects.get(pk=interview_id)
        answer = (
            Answer.objects.filter(pk=answer_id, question__interview=interview).first()
            if answer_id is not None
            else None
        )
        transcript = transcribe_interview_recording(
            interview=interview,
            answer=answer,
            ai_consent=ai_consent,
            preserve_answer_text=preserve_answer_text,
        )
        with transaction.atomic():
            if task_record:
                task_record.status = (
                    TaskStatus.State.FAILED
                    if transcript.status == InterviewTranscript.Status.FAILED
                    else TaskStatus.State.COMPLETED
                )
                task_record.error_message = transcript.error_message or ""
                task_record.save(update_fields=["status", "error_message", "updated_at"])
        return {"transcript_id": transcript.pk, "status": transcript.status}
    except Exception as exc:
        if task_record:
            task_record.status = TaskStatus.State.FAILED
            task_record.error_message = str(exc)
            task_record.save(update_fields=["status", "error_message", "updated_at"])
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        raise
