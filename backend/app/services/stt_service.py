import io
import os
import re
import uuid
import wave
import math
import struct
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

import httpx

from app.core.config import settings

logger = logging.getLogger("smarthire_ai.stt")


def _detect_local_whisper() -> Optional[str]:
    """Checks if faster-whisper or openai-whisper is installed locally."""
    try:
        import faster_whisper  # noqa: F401
        return "faster_whisper"
    except Exception:
        pass
    try:
        import whisper  # noqa: F401
        return "openai_whisper_local"
    except Exception:
        pass
    return None


class STTError(Exception):
    """Structured error raised during speech-to-text processing."""
    def __init__(self, message: str, status_code: int = 500, code: str = "stt_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class SpeechToTextService:
    """
    Modular Speech-to-Text (STT) Service for SmartHire AI Mock Interviews.

    Provider priority (when STT_PROVIDER='auto'):
      1. OpenAI Whisper API (`whisper-1`) via httpx when OPENAI_API_KEY is configured.
      2. Local Whisper (`faster-whisper` or `openai-whisper`) if installed in the environment.
      3. Browser Web Speech API hybrid fallback: validates uploaded audio metadata and
         persists the live client-captured transcript cleanly when no server-side Whisper
         key/model is configured.
    """

    @staticmethod
    def get_status() -> Dict[str, Any]:
        whisper_api_configured = bool(settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip())
        local_engine = _detect_local_whisper()

        configured_provider = (settings.STT_PROVIDER or "auto").lower().strip()
        if configured_provider == "openai_whisper" and whisper_api_configured:
            active = "openai_whisper"
            msg = f"OpenAI Whisper API ({settings.WHISPER_MODEL}) is active and ready."
        elif configured_provider == "local_whisper" and local_engine:
            active = local_engine
            msg = f"Local Whisper engine ({local_engine}) is active and ready."
        elif whisper_api_configured:
            active = "openai_whisper"
            msg = f"OpenAI Whisper API ({settings.WHISPER_MODEL}) is active and ready."
        elif local_engine:
            active = local_engine
            msg = f"Local Whisper engine ({local_engine}) is active and ready."
        else:
            active = "browser_speech_fallback"
            msg = (
                "Server-side Whisper API key is not configured. Using hybrid browser "
                "SpeechRecognition fallback with backend persistence. Set OPENAI_API_KEY "
                "in backend/.env to enable OpenAI Whisper transcription."
            )

        return {
            "available": True,
            "active_provider": active,
            "whisper_api_configured": whisper_api_configured,
            "local_whisper_installed": local_engine is not None,
            "browser_fallback_supported": True,
            "whisper_model": settings.WHISPER_MODEL,
            "language": settings.WHISPER_LANGUAGE,
            "max_audio_size_mb": settings.MAX_AUDIO_SIZE_MB,
            "supported_extensions": settings.ALLOWED_AUDIO_EXTENSIONS,
            "message": msg,
        }

    @staticmethod
    def normalize_transcript(text: str) -> str:
        """Cleans whitespace and formats transcript into readable sentences."""
        if not text:
            return ""
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return ""
        # Capitalize first character if lowercase alpha
        if cleaned[0].islower():
            cleaned = cleaned[0].upper() + cleaned[1:]
        return cleaned

    @staticmethod
    def count_words(text: str) -> int:
        if not text:
            return 0
        return len(re.findall(r"\b[A-Za-z0-9'-]+\b", text))

    @staticmethod
    def validate_audio_bytes(
        audio_bytes: bytes,
        filename: Optional[str],
        content_type: Optional[str],
    ) -> Tuple[str, str]:
        """
        Validates uploaded audio file size, non-emptiness, and format.
        Returns (normalized_extension, normalized_mime_type).
        """
        if not audio_bytes or len(audio_bytes) == 0:
            raise STTError(
                "Uploaded audio file is empty. Please record your response before transcribing.",
                status_code=400,
                code="empty_audio",
            )

        max_bytes = settings.MAX_AUDIO_SIZE_MB * 1024 * 1024
        if len(audio_bytes) > max_bytes:
            raise STTError(
                f"Audio file exceeds maximum allowed size of {settings.MAX_AUDIO_SIZE_MB} MB.",
                status_code=413,
                code="audio_too_large",
            )

        # Determine extension from filename or MIME type
        ext = Path(filename or "").suffix.lower()
        mime = (content_type or "audio/webm").split(";")[0].strip().lower()

        mime_to_ext = {
            "audio/webm": ".webm",
            "video/webm": ".webm",
            "audio/wav": ".wav",
            "audio/x-wav": ".wav",
            "audio/wave": ".wav",
            "audio/mpeg": ".mp3",
            "audio/mp3": ".mp3",
            "audio/mp4": ".m4a",
            "audio/x-m4a": ".m4a",
            "audio/m4a": ".m4a",
            "audio/ogg": ".ogg",
            "audio/flac": ".flac",
            "audio/x-flac": ".flac",
            "video/mp4": ".mp4",
        }

        if not ext and mime in mime_to_ext:
            ext = mime_to_ext[mime]
        if not ext:
            ext = ".webm"

        allowed_exts = set(settings.ALLOWED_AUDIO_EXTENSIONS)
        if ext not in allowed_exts:
            raise STTError(
                f"Unsupported audio format '{ext}'. Supported formats: {', '.join(sorted(allowed_exts))}.",
                status_code=400,
                code="unsupported_format",
            )

        return ext, mime

    @staticmethod
    def is_wav_silent(audio_bytes: bytes, rms_threshold: float = 120.0) -> Optional[bool]:
        """
        Inspects PCM WAV audio for pure silence/very low volume.
        Returns True if silent, False if speech-level energy present, None if non-WAV / unreadable.
        """
        if len(audio_bytes) < 44 or audio_bytes[:4] != b"RIFF" or audio_bytes[8:12] != b"WAVE":
            return None
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                sampwidth = wf.getsampwidth()
                nframes = wf.getnframes()
                if nframes == 0:
                    return True
                frames = wf.readframes(min(nframes, 16000 * 30))
                if sampwidth == 2:
                    count = len(frames) // 2
                    if count == 0:
                        return True
                    samples = struct.unpack(f"<{count}h", frames[: count * 2])
                    rms = math.sqrt(sum(s * s for s in samples) / count)
                    return rms < rms_threshold
                return None
        except Exception:
            return None

    @staticmethod
    def save_audio_file(audio_bytes: bytes, ext: str, session_id: str) -> str:
        """Persists audio bytes safely under uploads/audio/<session_id>/."""
        safe_session = re.sub(r"[^a-zA-Z0-9_-]", "", session_id)[:36] or "session"
        session_dir = Path(settings.AUDIO_UPLOAD_DIR) / safe_session
        session_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}{ext}"
        target_path = session_dir / stored_name
        with open(target_path, "wb") as f:
            f.write(audio_bytes)
        return f"{safe_session}/{stored_name}"

    @staticmethod
    async def transcribe_with_openai_whisper(
        audio_bytes: bytes,
        filename: str,
        mime_type: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calls OpenAI Whisper API (audio/transcriptions) using httpx."""
        api_key = (settings.OPENAI_API_KEY or "").strip()
        if not api_key:
            raise STTError(
                "OPENAI_API_KEY is not configured.",
                status_code=503,
                code="whisper_not_configured",
            )

        url = "https://api.openai.com/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}

        data: Dict[str, str] = {
            "model": settings.WHISPER_MODEL or "whisper-1",
            "response_format": "verbose_json",
        }
        lang = (language or settings.WHISPER_LANGUAGE or "").strip()
        if lang:
            data["language"] = lang
        if prompt:
            data["prompt"] = prompt[:400]

        files = {
            "file": (filename, audio_bytes, mime_type),
        }

        try:
            async with httpx.AsyncClient(timeout=settings.STT_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, data=data, files=files)
        except httpx.TimeoutException as exc:
            logger.error(f"OpenAI Whisper request timed out: {exc}")
            raise STTError(
                "Speech transcription service timed out. Please try a shorter recording or retry.",
                status_code=504,
                code="whisper_timeout",
            )
        except httpx.RequestError as exc:
            logger.error(f"OpenAI Whisper network error: {exc}")
            raise STTError(
                "Unable to reach speech transcription service. Check your network connection and retry.",
                status_code=502,
                code="whisper_network_error",
            )

        if response.status_code == 401:
            logger.error("OpenAI Whisper rejected API key (401).")
            raise STTError(
                "OpenAI Whisper authentication failed. Please verify OPENAI_API_KEY.",
                status_code=502,
                code="whisper_auth_error",
            )
        if response.status_code == 429:
            logger.warning("OpenAI Whisper rate limit hit (429).")
            raise STTError(
                "Speech transcription service is temporarily rate-limited. Please wait a moment and retry.",
                status_code=429,
                code="whisper_rate_limited",
            )
        if response.status_code >= 400:
            detail = response.text[:300]
            logger.error(f"OpenAI Whisper HTTP {response.status_code}: {detail}")
            raise STTError(
                f"Whisper transcription failed (HTTP {response.status_code}). Please retry.",
                status_code=502,
                code="whisper_api_error",
            )

        payload = response.json()
        raw_text = payload.get("text", "") or ""
        duration = float(payload.get("duration") or 0.0)
        detected_lang = payload.get("language") or lang or "en"

        # Compute rough average confidence from segments if available
        segments = payload.get("segments") or []
        avg_confidence: Optional[float] = None
        if segments:
            logprobs = [s.get("avg_logprob") for s in segments if isinstance(s.get("avg_logprob"), (int, float))]
            if logprobs:
                avg_lp = sum(logprobs) / len(logprobs)
                avg_confidence = round(max(0.0, min(1.0, math.exp(avg_lp))), 3)

        return {
            "text": raw_text,
            "duration_seconds": round(duration, 2),
            "language": detected_lang,
            "confidence_score": avg_confidence,
            "provider": "openai_whisper",
        }

    @staticmethod
    def transcribe_with_local_whisper(
        audio_path: str,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Transcribes using local faster-whisper or openai-whisper if installed."""
        engine_name = _detect_local_whisper()
        lang = (language or settings.WHISPER_LANGUAGE or "en").strip() or None
        model_size = settings.WHISPER_MODEL if settings.WHISPER_MODEL in ("tiny", "base", "small", "medium", "large") else "base"

        if engine_name == "faster_whisper":
            from faster_whisper import WhisperModel
            model = WhisperModel(model_size, device="cpu", compute_type="int8")
            segments, info = model.transcribe(audio_path, language=lang, vad_filter=True)
            text_parts = [seg.text.strip() for seg in segments if seg.text.strip()]
            return {
                "text": " ".join(text_parts),
                "duration_seconds": round(float(getattr(info, "duration", 0.0) or 0.0), 2),
                "language": getattr(info, "language", lang or "en"),
                "confidence_score": round(float(getattr(info, "language_probability", 0.9) or 0.9), 3),
                "provider": "local_whisper",
            }
        elif engine_name == "openai_whisper_local":
            import whisper
            model = whisper.load_model(model_size)
            result = model.transcribe(audio_path, language=lang)
            return {
                "text": result.get("text", ""),
                "duration_seconds": 0.0,
                "language": result.get("language", lang or "en"),
                "confidence_score": None,
                "provider": "local_whisper",
            }
        raise STTError("Local Whisper is not installed.", status_code=503, code="local_whisper_missing")

    @classmethod
    async def transcribe(
        cls,
        audio_bytes: bytes,
        filename: Optional[str],
        content_type: Optional[str],
        session_id: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        client_transcript: Optional[str] = None,
        duration_seconds: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Orchestrates audio validation, persistence, speech recognition, and normalization.
        """
        ext, mime_type = cls.validate_audio_bytes(audio_bytes, filename, content_type)
        stored_rel_path = cls.save_audio_file(audio_bytes, ext, session_id)
        abs_audio_path = str(Path(settings.AUDIO_UPLOAD_DIR) / stored_rel_path)

        # Quick silence check on WAV uploads
        is_silent = cls.is_wav_silent(audio_bytes)
        if is_silent is True and not (client_transcript and client_transcript.strip()):
            return {
                "transcript_text": "",
                "audio_filename": stored_rel_path,
                "audio_mime_type": mime_type,
                "audio_size_bytes": len(audio_bytes),
                "duration_seconds": round(float(duration_seconds or 0.0), 2),
                "language": language or settings.WHISPER_LANGUAGE or "en",
                "stt_provider": "silence_detector",
                "confidence_score": 0.0,
                "word_count": 0,
                "status": "empty",
                "message": "No clear speech was detected in your recording. Please check your microphone, reduce background noise, and try again.",
            }

        configured_provider = (settings.STT_PROVIDER or "auto").lower().strip()
        whisper_api_ready = bool(settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip())
        local_engine = _detect_local_whisper()

        result: Optional[Dict[str, Any]] = None
        fallback_note: Optional[str] = None

        # 1. Try OpenAI Whisper API
        if configured_provider in ("auto", "openai_whisper") and whisper_api_ready:
            try:
                result = await cls.transcribe_with_openai_whisper(
                    audio_bytes=audio_bytes,
                    filename=filename or f"recording{ext}",
                    mime_type=mime_type,
                    language=language,
                    prompt=prompt,
                )
            except STTError as exc:
                if client_transcript and client_transcript.strip():
                    logger.warning(f"Whisper API failed ({exc.code}); falling back to client transcript.")
                    fallback_note = f"Whisper API unavailable ({exc.message}); saved browser speech transcript."
                else:
                    raise

        # 2. Try Local Whisper if installed
        if result is None and configured_provider in ("auto", "local_whisper") and local_engine:
            try:
                result = cls.transcribe_with_local_whisper(abs_audio_path, language=language)
            except Exception as exc:
                logger.warning(f"Local Whisper failed: {exc}")
                if not (client_transcript and client_transcript.strip()):
                    raise STTError(
                        f"Local Whisper transcription failed: {exc}",
                        status_code=500,
                        code="local_whisper_error",
                    )
                fallback_note = "Local Whisper unavailable; saved browser speech transcript."

        # 3. Hybrid browser speech fallback if server-side Whisper is not configured
        if result is None:
            if client_transcript is not None and client_transcript.strip():
                result = {
                    "text": client_transcript,
                    "duration_seconds": round(float(duration_seconds or 0.0), 2),
                    "language": language or settings.WHISPER_LANGUAGE or "en",
                    "confidence_score": None,
                    "provider": "browser_speech_fallback",
                }
                if not fallback_note:
                    fallback_note = "Transcribed via browser Speech Recognition and saved to database. Configure OPENAI_API_KEY for OpenAI Whisper."
            else:
                raise STTError(
                    "No server-side Whisper engine is configured (missing OPENAI_API_KEY) and no browser transcript was provided. "
                    "Set OPENAI_API_KEY in backend/.env or speak with browser microphone recognition enabled.",
                    status_code=503,
                    code="stt_provider_unavailable",
                )

        normalized_text = cls.normalize_transcript(result.get("text", ""))
        word_count = cls.count_words(normalized_text)
        final_duration = round(float(result.get("duration_seconds") or duration_seconds or 0.0), 2)

        if not normalized_text:
            return {
                "transcript_text": "",
                "audio_filename": stored_rel_path,
                "audio_mime_type": mime_type,
                "audio_size_bytes": len(audio_bytes),
                "duration_seconds": final_duration,
                "language": result.get("language") or language or "en",
                "stt_provider": result.get("provider", "openai_whisper"),
                "confidence_score": result.get("confidence_score"),
                "word_count": 0,
                "status": "empty",
                "message": "No recognizable speech was detected. Please speak clearly into your microphone and try again.",
            }

        return {
            "transcript_text": normalized_text,
            "audio_filename": stored_rel_path,
            "audio_mime_type": mime_type,
            "audio_size_bytes": len(audio_bytes),
            "duration_seconds": final_duration,
            "language": result.get("language") or language or "en",
            "stt_provider": result.get("provider", "openai_whisper"),
            "confidence_score": result.get("confidence_score"),
            "word_count": word_count,
            "status": "completed",
            "message": fallback_note or f"Audio transcribed successfully ({word_count} words).",
        }
