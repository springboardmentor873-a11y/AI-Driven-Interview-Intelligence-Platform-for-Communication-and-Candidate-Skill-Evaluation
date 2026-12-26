from collections import Counter
import logging
from pathlib import Path
import re
import tempfile

import httpx
from django.conf import settings

from .models import InterviewTranscript


logger = logging.getLogger(__name__)
SUPPORTED_TRANSCRIPTION_PROVIDERS = {"local", "openai"}
_WHISPER_MODEL_CACHE = {}


class TranscriptionDependencyError(RuntimeError):
    pass


def _detect_transcript_corruption(text):
    """
    Detect common Whisper hallucination patterns: repeated characters,
    repeated word/n-gram loops, isolated punctuation floods, or mixed-script noise.
    Returns (is_corrupted: bool, reason: str).
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return True, "Empty transcript."

    # 1. Excessive consecutive identical characters (e.g. 'ूूूूूूूू')
    if re.search(r"(.)\1{7,}", cleaned):
        return True, "Detected repeated character hallucination loop."

    # 2. Consecutive repeated tokens/words (e.g. 'vizag vizag vizag ...' or '4-4-4-4-...')
    tokens = re.findall(r"[\w']+|[^\w\s]", cleaned.lower(), flags=re.UNICODE)
    if len(tokens) >= 8:
        run_count = 1
        for prev, curr in zip(tokens, tokens[1:]):
            if curr == prev:
                run_count += 1
                if run_count >= 5:
                    return True, f"Detected repeated token loop ('{curr}')."
            else:
                run_count = 1

    # 3. Single token or punctuation dominating the transcript
    word_tokens = re.findall(r"\b\w+\b", cleaned.lower(), flags=re.UNICODE)
    if len(word_tokens) >= 12:
        most_common_word, freq = Counter(word_tokens).most_common(1)[0]
        if freq / len(word_tokens) > 0.35:
            return True, f"Detected excessive repetition of '{most_common_word}'."
        unique_ratio = len(set(word_tokens)) / len(word_tokens)
        if len(word_tokens) >= 25 and unique_ratio < 0.20:
            return True, "Detected abnormally low lexical diversity (hallucination loop)."

    # 4. Excessive isolated punctuation / combining marks
    punct_chars = sum(1 for ch in cleaned if not ch.isalnum() and not ch.isspace())
    if len(cleaned) >= 20 and (punct_chars / len(cleaned)) > 0.45:
        return True, "Detected punctuation/symbol flood in transcript."

    return False, ""


def _decode_audio_for_whisper(file_path):
    """Decode audio stream to 16 kHz mono float32 PCM, validate audibility, and normalize quiet speech."""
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

    pcm = np.concatenate(chunks).astype(np.float32)
    pcm = np.nan_to_num(pcm, nan=0.0, posinf=1.0, neginf=-1.0)
    pcm = np.clip(pcm, -1.0, 1.0)

    if len(pcm) < 4800:  # < 0.3s
        raise RuntimeError("The recording audio is too short to transcribe.")

    peak = float(np.max(np.abs(pcm)))
    rms = float(np.sqrt(np.mean(pcm ** 2)))
    if peak < 1e-4 or rms < 1e-5:
        raise RuntimeError("The recording contains only silence; no speech was detected.")

    # Gentle normalization for quiet microphones without amplifying pure noise floors
    if 0.005 < peak < 0.25:
        gain = min(4.0, 0.7 / peak)
        pcm = np.clip(pcm * gain, -1.0, 1.0)

    return pcm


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
    from .models import Answer
    from .assessment_service import analyze_communication, recompute_assessment

    segments = getattr(transcript, "segments", None) or []
    transcript_text = (transcript.text or "").strip()

    if answer is not None:
        if transcript_text and (not preserve_answer_text or not (answer.answer_text or "").strip()):
            answer.answer_text = transcript_text
            answer.save(update_fields=["answer_text"])
        analyze_communication(
            answer,
            duration_seconds=transcript.duration_seconds,
            word_details=word_details,
            text_override=transcript_text if preserve_answer_text else None,
            segments=segments,
        )
    else:
        answers = list(
            Answer.objects.filter(question__interview=interview)
            .select_related("question")
            .order_by("question__order")
        )
        if len(answers) == 1:
            target = answers[0]
            if transcript_text and (not preserve_answer_text or not (target.answer_text or "").strip()):
                target.answer_text = transcript_text
                target.save(update_fields=["answer_text"])
            analyze_communication(
                target,
                duration_seconds=transcript.duration_seconds,
                word_details=word_details,
                text_override=transcript_text if preserve_answer_text else None,
                segments=segments,
            )
        elif len(answers) > 1:
            total_words = sum(len((a.answer_text or "").split()) for a in answers)
            total_duration = transcript.duration_seconds
            for ans in answers:
                ans_words = len((ans.answer_text or "").split())
                if total_duration and total_duration > 0:
                    if total_words > 0:
                        ans_duration = round(total_duration * (ans_words / total_words), 2)
                    else:
                        ans_duration = round(total_duration / len(answers), 2)
                else:
                    ans_duration = None
                analyze_communication(
                    ans,
                    duration_seconds=ans_duration,
                    word_details=word_details,
                    segments=segments,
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


def _collect_whisper_segments(segments):
    segment_texts = []
    segment_records = []
    word_details = []
    for segment in segments:
        seg_text = (getattr(segment, "text", "") or "").strip()
        if seg_text:
            segment_texts.append(seg_text)
            raw_start = getattr(segment, "start", None)
            raw_end = getattr(segment, "end", None)
            segment_records.append(
                {
                    "start": round(float(raw_start), 2) if isinstance(raw_start, (int, float)) else None,
                    "end": round(float(raw_end), 2) if isinstance(raw_end, (int, float)) else None,
                    "text": seg_text,
                }
            )
        for word_item in getattr(segment, "words", None) or []:
            word_details.append(
                {
                    "word": getattr(word_item, "word", ""),
                    "probability": getattr(word_item, "probability", None),
                }
            )
    return " ".join(segment_texts), segment_records, word_details


def _find_loudest_speech_window(audio_input, window_samples=16000 * 30):
    """Return the highest-RMS 30s window from 16kHz PCM for reliable language detection."""
    import numpy as np

    if not hasattr(audio_input, "__len__") or len(audio_input) <= window_samples:
        return audio_input
    step = 16000 * 5
    best_start = 0
    best_rms = -1.0
    for start in range(0, len(audio_input) - window_samples + 1, step):
        chunk = audio_input[start : start + window_samples]
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        if rms > best_rms:
            best_rms = rms
            best_start = start
    return audio_input[best_start : best_start + window_samples]


def _select_retry_language(model, audio_input, info, interview, current_text):
    """
    When auto-detected language has low confidence or produces corrupted output,
    detect language from the loudest speech window (or fall back to interview language context).
    """
    lang_prob = getattr(info, "language_probability", None)
    is_corrupted, _ = _detect_transcript_corruption(current_text)
    if not is_corrupted and (not isinstance(lang_prob, (int, float)) or lang_prob >= 0.75):
        return None

    detected_lang = getattr(info, "language", "") or ""
    if hasattr(model, "detect_language") and hasattr(audio_input, "__len__") and len(audio_input) >= 16000:
        try:
            window = _find_loudest_speech_window(audio_input)
            win_lang, win_prob, all_probs = model.detect_language(window)
            if win_lang and win_lang != detected_lang and win_prob >= 0.65:
                return win_lang
            if is_corrupted and all_probs:
                top_langs = [lang for lang, _ in sorted(all_probs, key=lambda x: -x[1])[:3]]
                for candidate in top_langs:
                    if candidate != detected_lang:
                        return candidate
        except Exception:
            logger.debug("Multi-window language detection fallback failed", exc_info=True)

    # If the interview target role / questions are ASCII English and auto-detect produced
    # corrupted non-English output, retry with 'en' without hardcoding English globally.
    if is_corrupted and detected_lang and detected_lang != "en":
        role_text = getattr(interview, "target_role", "") or ""
        if role_text.isascii():
            return "en"
    return None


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
    previous_valid_backup = None
    if transcript is None:
        transcript = InterviewTranscript.objects.create(
            interview=interview,
            answer=answer,
            status=InterviewTranscript.Status.PENDING,
            error_message="",
        )
    else:
        was_valid_completed = (
            transcript.status == InterviewTranscript.Status.COMPLETED
            and not _detect_transcript_corruption(transcript.text)[0]
        )
        if was_valid_completed:
            previous_valid_backup = {
                "text": transcript.text,
                "language": transcript.language,
                "provider": transcript.provider,
                "duration_seconds": transcript.duration_seconds,
                "segments": transcript.segments,
            }
        # Clear stale/corrupted fields while PENDING so the UI never displays old garbage
        transcript.status = InterviewTranscript.Status.PENDING
        transcript.error_message = ""
        transcript.text = ""
        transcript.language = ""
        transcript.duration_seconds = None
        transcript.segments = []
        transcript.save(
            update_fields=[
                "status",
                "error_message",
                "text",
                "language",
                "duration_seconds",
                "segments",
                "updated_at",
            ]
        )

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
                configured_language = (
                    getattr(settings, "WHISPER_LANGUAGE", None) or None
                )
                transcribe_kwargs = {
                    "beam_size": 5,
                    "word_timestamps": True,
                    "vad_filter": True,
                    "condition_on_previous_text": False,
                    "repetition_penalty": 1.15,
                    "no_repeat_ngram_size": 3,
                }
                if configured_language:
                    transcribe_kwargs["language"] = configured_language

                segments, info = model.transcribe(audio_input, **transcribe_kwargs)
                text, segment_records, word_details = _collect_whisper_segments(segments)

                if not configured_language:
                    retry_lang = _select_retry_language(
                        model, audio_input, info, interview, text
                    )
                    if retry_lang:
                        logger.info(
                            "Re-running Whisper for interview %s with language=%s (initial=%s, prob=%s)",
                            interview.pk,
                            retry_lang,
                            getattr(info, "language", ""),
                            getattr(info, "language_probability", None),
                        )
                        retry_kwargs = dict(transcribe_kwargs, language=retry_lang)
                        segments_retry, info_retry = model.transcribe(
                            audio_input, **retry_kwargs
                        )
                        text_retry, seg_retry, words_retry = _collect_whisper_segments(
                            segments_retry
                        )
                        retry_corrupted, _ = _detect_transcript_corruption(text_retry)
                        orig_corrupted, _ = _detect_transcript_corruption(text)
                        if text_retry.strip() and (not retry_corrupted or orig_corrupted):
                            text, segment_records, word_details = (
                                text_retry,
                                seg_retry,
                                words_retry,
                            )
                            info = info_retry
            finally:
                Path(temporary_path).unlink(missing_ok=True)

            decoded_duration = (
                round(len(audio_input) / 16000.0, 2)
                if getattr(audio_input, "__len__", None) and len(audio_input) > 0
                else None
            )
            duration_val = getattr(info, "duration", None) or decoded_duration
            is_corrupted, corruption_reason = _detect_transcript_corruption(text)
            if is_corrupted:
                if previous_valid_backup is not None:
                    transcript.text = previous_valid_backup["text"]
                    transcript.language = previous_valid_backup["language"]
                    transcript.provider = previous_valid_backup["provider"]
                    transcript.duration_seconds = previous_valid_backup["duration_seconds"]
                    transcript.segments = previous_valid_backup["segments"]
                    transcript.status = InterviewTranscript.Status.COMPLETED
                    transcript.error_message = (
                        f"Retained previous valid transcript; new attempt rejected ({corruption_reason})."
                    )
                    transcript.save()
                    return transcript
                transcript.text = ""
                transcript.segments = []
                transcript.language = getattr(info, "language", "") or ""
                transcript.provider = "local-whisper"
                transcript.duration_seconds = duration_val
                transcript.status = InterviewTranscript.Status.FAILED
                transcript.error_message = (
                    f"Transcription rejected due to Whisper hallucination/corruption: {corruption_reason}"
                    if text.strip()
                    else "No speech was detected in the recording."
                )
                transcript.save()
                return transcript

            transcript.text = text
            transcript.segments = segment_records
            transcript.language = getattr(info, "language", "") or ""
            transcript.provider = "local-whisper"
            transcript.duration_seconds = duration_val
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


@shared_task(bind=True, max_retries=2, default_retry_delay=10, reject_on_worker_lost=True)
def run_transcription_task(
    self,
    interview_id: int,
    answer_id: int | None = None,
    ai_consent: bool = False,
    preserve_answer_text: bool = False,
):
    from .models import Answer, Interview, TaskStatus

    logger.info("Starting Whisper transcription task %s for interview %s", self.request.id, interview_id)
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
                    if transcript.status in {InterviewTranscript.Status.FAILED, InterviewTranscript.Status.UNAVAILABLE}
                    else TaskStatus.State.COMPLETED
                )
                task_record.error_message = transcript.error_message or ""
                task_record.save(update_fields=["status", "error_message", "updated_at"])
        logger.info(
            "Finished Whisper transcription task %s for interview %s with status %s",
            self.request.id,
            interview_id,
            transcript.status,
        )
        return {"transcript_id": transcript.pk, "status": transcript.status}
    except Exception as exc:
        logger.exception("Whisper transcription task %s failed for interview %s", self.request.id, interview_id)
        will_retry = self.request.retries < self.max_retries
        if task_record:
            task_record.status = (
                TaskStatus.State.PENDING if will_retry else TaskStatus.State.FAILED
            )
            task_record.error_message = str(exc)[:1000]
            task_record.save(update_fields=["status", "error_message", "updated_at"])
        if will_retry:
            raise self.retry(exc=exc)
        raise
