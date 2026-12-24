"""Audio validation, speech transcription, filler detection, and communication metrics."""

import re
from typing import Any

from app.ai.gemini import GeminiService
from app.core.clock import utcnow

ALLOWED_AUDIO_MIME_TYPES: dict[str, str] = {
    "audio/webm": "audio/webm",
    "video/webm": "audio/webm",
    "audio/ogg": "audio/ogg",
    "audio/wav": "audio/wav",
    "audio/x-wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/mp4": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/aac": "audio/aac",
    "audio/mpeg": "audio/mp3",
    "audio/mp3": "audio/mp3",
    "audio/flac": "audio/flac",
}

MULTI_WORD_FILLERS = (
    "you know",
    "i mean",
    "sort of",
    "kind of",
)

SINGLE_WORD_FILLERS = (
    "um",
    "uh",
    "er",
    "ah",
    "actually",
    "basically",
    "literally",
)

_LIKE_PRECEDING_LEGIT = {
    "would",
    "should",
    "could",
    "might",
    "will",
    "shall",
    "do",
    "don't",
    "dont",
    "did",
    "didn't",
    "didnt",
    "does",
    "doesn't",
    "look",
    "looks",
    "looked",
    "looking",
    "seem",
    "seems",
    "seemed",
    "feel",
    "feels",
    "felt",
    "sound",
    "sounds",
    "sounded",
    "act",
    "acts",
    "behave",
    "behaves",
    "something",
    "anything",
    "nothing",
    "everything",
    "someone",
    "anyone",
    "much",
    "more",
    "most",
    "just",
    "i",
    "we",
    "they",
    "you",
    "to",
}

_LIKE_FOLLOWING_LEGIT = {
    "this",
    "that",
    "these",
    "those",
    "a",
    "an",
    "the",
    "to",
    "how",
    "what",
    "when",
    "where",
    "python",
    "react",
    "sql",
    "redis",
    "docker",
    "java",
    "many",
    "most",
    "other",
    "services",
    "databases",
    "caching",
    "microservices",
}

_LIKE_FILLER_PRECEDING = {
    "was",
    "were",
    "is",
    "are",
    "and",
    "so",
    "or",
    "but",
    "then",
    "it's",
    "that's",
}

_PRONUNCIATION_UNAVAILABLE = {
    "status": "unavailable",
    "accuracy": None,
    "note": (
        "Phoneme-level pronunciation scoring is unavailable with the configured speech service."
    ),
}


def normalize_audio_mime(content_type: str | None) -> str:
    """Strip codec parameters (e.g. 'audio/webm;codecs=opus') and normalize MIME type."""
    base = (content_type or "").split(";", 1)[0].strip().lower()
    return ALLOWED_AUDIO_MIME_TYPES.get(base, "")


def validate_audio_upload(
    audio_bytes: bytes,
    content_type: str | None,
    duration_seconds: int = 0,
    max_size_mb: int = 15,
    max_duration_seconds: int = 300,
) -> str:
    """Validate audio payload is non-empty, bounded, and matches a supported audio container."""
    if not audio_bytes:
        raise ValueError("Audio recording is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(audio_bytes) > max_bytes:
        size_mb = len(audio_bytes) / (1024 * 1024)
        raise ValueError(f"Audio size ({size_mb:.1f} MB) exceeds {max_size_mb} MB limit.")

    if duration_seconds < 0:
        raise ValueError("Recording duration cannot be negative.")
    if duration_seconds > max_duration_seconds:
        raise ValueError(
            f"Recording duration exceeds maximum allowed limit of {max_duration_seconds} seconds."
        )

    normalized_mime = normalize_audio_mime(content_type)
    if not normalized_mime:
        raise ValueError(
            f"Unsupported audio format '{content_type or 'unknown'}'. "
            "Accepted formats: WebM, WAV, MP4/M4A, OGG, MP3, FLAC."
        )

    head = audio_bytes[:32]
    if normalized_mime == "audio/webm" and not head.startswith(b"\x1a\x45\xdf\xa3"):
        raise ValueError("Audio file header does not match a valid WebM container.")
    if normalized_mime == "audio/ogg" and not head.startswith(b"OggS"):
        raise ValueError("Audio file header does not match a valid OGG container.")
    if normalized_mime == "audio/wav" and not (head.startswith(b"RIFF") and b"WAVE" in head[:16]):
        raise ValueError("Audio file header does not match a valid WAV container.")
    if normalized_mime == "audio/mp4" and b"ftyp" not in head[:16]:
        raise ValueError("Audio file header does not match a valid MP4/M4A container.")
    if normalized_mime == "audio/flac" and not head.startswith(b"fLaC"):
        raise ValueError("Audio file header does not match a valid FLAC file.")
    if normalized_mime == "audio/mp3" and not (
        head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    ):
        raise ValueError("Audio file header does not match a valid MP3 stream.")
    if normalized_mime == "audio/aac" and not (
        len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xF0) == 0xF0
    ):
        raise ValueError("Audio file header does not match a valid AAC stream.")

    return normalized_mime


def _count_filler_like(transcript: str) -> int:
    """Count filler occurrences of 'like' while filtering obvious legitimate verb/similes."""
    pattern = re.compile(
        r"(?i)(?:(?P<prev_punct>[,;:\-—]\s*)|(?P<prev_word>\b[\w']+\s+))?"
        r"\blike\b"
        r"(?:\s*(?P<next_punct>[,;:\-—])|(?:\s+(?P<next_word>[\w']+)))?"
    )
    count = 0
    for match in pattern.finditer(transcript):
        prev_punct = match.group("prev_punct")
        next_punct = match.group("next_punct")
        prev_word = (match.group("prev_word") or "").strip().lower()
        next_word = (match.group("next_word") or "").strip().lower()

        if prev_punct or next_punct:
            count += 1
            continue

        if prev_word in _LIKE_PRECEDING_LEGIT or next_word in _LIKE_FOLLOWING_LEGIT:
            continue

        if prev_word in _LIKE_FILLER_PRECEDING:
            count += 1

    return count


def detect_filler_words(transcript: str) -> dict[str, Any]:
    """Detect common hesitation fillers with capitalization, punctuation, and context awareness."""
    clean = (transcript or "").strip()
    words = re.findall(r"\b[\w']+\b", clean)
    spoken_word_count = len(words)

    if spoken_word_count == 0:
        return {
            "spoken_word_count": 0,
            "total_fillers": 0,
            "filler_rate_percent": 0.0,
            "per_filler_counts": {},
            "repeated_fillers": [],
            "feedback": "No spoken words detected to analyze filler usage.",
        }

    counts: dict[str, int] = {}

    for phrase in MULTI_WORD_FILLERS:
        escaped = r"\s+".join(re.escape(part) for part in phrase.split())
        hits = len(re.findall(rf"(?i)(?<!\w){escaped}(?!\w)", clean))
        if hits > 0:
            counts[phrase] = hits

    for word in SINGLE_WORD_FILLERS:
        if word in {"um", "uh", "er", "ah"}:
            pat = rf"(?i)(?<!\w){word[0]}{word[1]}+(?!\w)"
        else:
            pat = rf"(?i)(?<!\w){re.escape(word)}(?!\w)"
        hits = len(re.findall(pat, clean))
        if hits > 0:
            counts[word] = hits

    like_hits = _count_filler_like(clean)
    if like_hits > 0:
        counts["like"] = like_hits

    total_fillers = sum(counts.values())
    filler_rate = round((total_fillers / spoken_word_count) * 100, 2)
    sorted_counts = dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))
    repeated = [k for k, v in sorted_counts.items() if v >= 2]

    if total_fillers == 0:
        feedback = "Clean verbal delivery with no detected hesitation fillers."
    elif filler_rate <= 2.5:
        feedback = (
            f"Low filler usage ({total_fillers} detected, {filler_rate}% of spoken words). "
            "Delivery remains clear and composed."
        )
    elif filler_rate <= 6.0:
        top = ", ".join(f"'{k}' ({v}x)" for k, v in list(sorted_counts.items())[:3])
        feedback = (
            f"Moderate filler frequency ({filler_rate}% across {spoken_word_count} words): "
            f"{top}. Brief silent pauses can replace filler words."
        )
    else:
        top = ", ".join(f"'{k}' ({v}x)" for k, v in list(sorted_counts.items())[:3])
        feedback = (
            f"Frequent hesitation fillers detected ({filler_rate}% of spoken words): {top}. "
            "Practice pausing silently between technical points."
        )

    return {
        "spoken_word_count": spoken_word_count,
        "total_fillers": total_fillers,
        "filler_rate_percent": filler_rate,
        "per_filler_counts": sorted_counts,
        "repeated_fillers": repeated,
        "feedback": feedback,
    }


def calculate_speaking_pace(spoken_word_count: int, duration_seconds: int) -> dict[str, Any]:
    """Compute words per minute from actual spoken words and recorded audio duration."""
    if spoken_word_count <= 0:
        return {
            "wpm": None,
            "pace_label": "unavailable",
            "status": "no_speech",
            "feedback": "No spoken words recorded to estimate speaking pace.",
        }

    if duration_seconds < 5:
        return {
            "wpm": None,
            "pace_label": "unavailable",
            "status": "insufficient_duration",
            "feedback": "Recording was under 5 seconds; pace requires a longer spoken sample.",
        }

    wpm = round((spoken_word_count / duration_seconds) * 60, 1)
    if wpm < 100:
        label = "Slow / Deliberate"
        feedback = (
            f"Speaking pace is {wpm} WPM (deliberate). "
            "Increasing flow slightly can convey higher fluency."
        )
    elif wpm <= 160:
        label = "Optimal Conversational Pace"
        feedback = f"Speaking pace is {wpm} WPM, within the optimal 100–160 WPM clarity range."
    elif wpm <= 185:
        label = "Moderately Fast"
        feedback = (
            f"Speaking pace is {wpm} WPM (slightly brisk). "
            "Adding short pauses after key points improves comprehension."
        )
    else:
        label = "Very Fast / Rushed"
        feedback = (
            f"Speaking pace is {wpm} WPM (fast). "
            "Slowing down helps interviewers follow technical details."
        )

    return {
        "wpm": wpm,
        "pace_label": label,
        "status": "completed",
        "feedback": feedback,
    }


async def process_question_audio(
    *,
    gemini: GeminiService,
    audio_bytes: bytes,
    content_type: str | None,
    duration_seconds: int,
    question_text: str,
    job_role: str,
    max_size_mb: int = 15,
    max_duration_seconds: int = 300,
) -> dict[str, Any]:
    """Validate audio, transcribe speech, detect fillers, compute pace, and analyze tone."""
    normalized_mime = validate_audio_upload(
        audio_bytes=audio_bytes,
        content_type=content_type,
        duration_seconds=duration_seconds,
        max_size_mb=max_size_mb,
        max_duration_seconds=max_duration_seconds,
    )

    transcription = await gemini.transcribe_audio(
        audio_bytes=audio_bytes,
        mime_type=normalized_mime,
        context_question=question_text,
    )

    t_status = transcription["status"]
    transcript_text = transcription.get("transcript") or ""

    if t_status != "completed" or not transcript_text:
        return {
            "transcription_status": t_status,
            "audio_transcript": transcript_text if transcript_text else None,
            "audio_duration_seconds": duration_seconds,
            "ai_provider": transcription.get("ai_provider"),
            "model_used": transcription.get("model_used"),
            "error_message": transcription.get("error_message"),
            "filler_analysis": None,
            "speaking_pace": None,
            "communication_analysis": None,
            "pronunciation": dict(_PRONUNCIATION_UNAVAILABLE),
            "recorded_at": utcnow().isoformat(),
        }

    filler_analysis = detect_filler_words(transcript_text)
    speaking_pace = calculate_speaking_pace(filler_analysis["spoken_word_count"], duration_seconds)
    comm_analysis = await gemini.analyze_communication(
        text=transcript_text,
        question_text=question_text,
        job_role=job_role,
        has_audio=True,
    )

    return {
        "transcription_status": "completed",
        "audio_transcript": transcript_text,
        "audio_duration_seconds": duration_seconds,
        "ai_provider": transcription.get("ai_provider"),
        "model_used": transcription.get("model_used"),
        "error_message": None,
        "filler_analysis": filler_analysis,
        "speaking_pace": speaking_pace,
        "communication_analysis": comm_analysis,
        "pronunciation": dict(_PRONUNCIATION_UNAVAILABLE),
        "recorded_at": utcnow().isoformat(),
    }


def aggregate_session_speech_metrics(
    existing_speech_metrics: dict[str, Any] | None,
    question_index: int,
    question_result: dict[str, Any],
) -> dict[str, Any]:
    """Merge per-question speech analysis into session-wide speech_metrics cleanly."""
    base = dict(existing_speech_metrics or {})
    per_question = dict(base.get("per_question") or {})
    per_question[str(question_index)] = question_result

    completed_items = [
        item for item in per_question.values() if item.get("transcription_status") == "completed"
    ]

    total_words = sum(
        (item.get("filler_analysis") or {}).get("spoken_word_count", 0) for item in completed_items
    )
    total_fillers = sum(
        (item.get("filler_analysis") or {}).get("total_fillers", 0) for item in completed_items
    )
    total_audio_seconds = sum(item.get("audio_duration_seconds", 0) for item in completed_items)

    merged_filler_counts: dict[str, int] = {}
    for item in completed_items:
        counts_map = (item.get("filler_analysis") or {}).get("per_filler_counts") or {}
        for word, cnt in counts_map.items():
            merged_filler_counts[word] = merged_filler_counts.get(word, 0) + cnt
    merged_filler_counts = dict(
        sorted(merged_filler_counts.items(), key=lambda kv: kv[1], reverse=True)
    )

    wpm_values = [
        (item.get("speaking_pace") or {}).get("wpm")
        for item in completed_items
        if (item.get("speaking_pace") or {}).get("wpm") is not None
    ]
    avg_wpm = round(sum(wpm_values) / len(wpm_values), 1) if wpm_values else None

    filler_rate = round((total_fillers / total_words) * 100, 2) if total_words > 0 else 0.0

    def _avg_comm(field: str) -> int | None:
        vals = [
            (item.get("communication_analysis") or {}).get(field)
            for item in completed_items
            if (item.get("communication_analysis") or {}).get(field) is not None
        ]
        return round(sum(vals) / len(vals)) if vals else None

    overall_status = (
        "completed"
        if completed_items
        else (question_result.get("transcription_status") or "unavailable")
    )

    def _collect_unique_notes(field: str, limit: int = 5) -> list[str]:
        seen: set[str] = set()
        notes: list[str] = []
        for item in completed_items:
            raw_list = (item.get("communication_analysis") or {}).get(field) or []
            for entry in raw_list:
                cleaned = str(entry).strip()
                if cleaned and cleaned not in seen:
                    seen.add(cleaned)
                    notes.append(cleaned)
                    if len(notes) >= limit:
                        return notes
        return notes

    return {
        "status": overall_status,
        "transcribed_question_count": len(completed_items),
        "total_spoken_words": total_words,
        "total_audio_duration_seconds": total_audio_seconds,
        "total_fillers": total_fillers,
        "filler_rate_percent": filler_rate,
        "per_filler_counts": merged_filler_counts,
        "average_wpm": avg_wpm,
        "average_clarity_score": _avg_comm("clarity_score"),
        "average_grammar_score": _avg_comm("grammar_score"),
        "average_completeness_score": _avg_comm("completeness_score"),
        "average_professional_tone_score": _avg_comm("professional_tone_score"),
        "grammar_observations": _collect_unique_notes("grammar_observations"),
        "communication_strengths": _collect_unique_notes("strengths"),
        "communication_weaknesses": _collect_unique_notes("weaknesses"),
        "pronunciation_status": "unavailable",
        "per_question": per_question,
        "updated_at": utcnow().isoformat(),
    }
