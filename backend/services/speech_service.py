import os
import re
import json
import logging
from services.ai_service import get_groq_client, PREFERRED_MODELS

logger = logging.getLogger(__name__)

# Single-word and phrase filler dictionaries for deterministic detection
SINGLE_FILLERS = [
    "um", "umm", "uh", "uhh", "er", "err", "ah", "ahh",
    "basically", "actually", "literally", "honestly", "seriously",
]

CONTEXTUAL_SINGLE_FILLERS = [
    "like", "so", "well", "right",
]

PHRASE_FILLERS = [
    "you know", "i mean", "kind of", "sort of", "or something",
    "you see", "to be honest", "at the end of the day",
]

WHISPER_MODELS = [
    "whisper-large-v3-turbo",
    "whisper-large-v3",
]


def transcribe_audio_with_groq(file_obj, filename="answer.webm"):
    """
    Transcribes recorded candidate audio using Groq Whisper API (verbose_json).
    Returns dict: { text, duration, avg_logprob, no_speech_prob, model_used, segments_count }
    """
    client = get_groq_client()
    if not client:
        return {"text": "", "duration": 0, "error": "Groq API client unavailable"}

    # Ensure stream pointer is at start if file-like
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    raw_bytes = file_obj.read() if hasattr(file_obj, "read") else file_obj

    if not raw_bytes or len(raw_bytes) < 100:
        return {"text": "", "duration": 0, "error": "Audio payload too small"}

    for model_name in WHISPER_MODELS:
        try:
            transcription = client.audio.transcriptions.create(
                file=(filename, raw_bytes),
                model=model_name,
                response_format="verbose_json",
                language="en",
            )
            text = getattr(transcription, "text", "") or ""
            duration = getattr(transcription, "duration", 0) or 0
            segments = getattr(transcription, "segments", []) or []

            avg_logprobs = []
            no_speech_probs = []
            for seg in segments:
                lp = seg.get("avg_logprob") if isinstance(seg, dict) else getattr(seg, "avg_logprob", None)
                nsp = seg.get("no_speech_prob") if isinstance(seg, dict) else getattr(seg, "no_speech_prob", None)
                if lp is not None:
                    avg_logprobs.append(float(lp))
                if nsp is not None:
                    no_speech_probs.append(float(nsp))

            mean_logprob = sum(avg_logprobs) / len(avg_logprobs) if avg_logprobs else -0.35
            mean_no_speech = sum(no_speech_probs) / len(no_speech_probs) if no_speech_probs else 0.05

            return {
                "text": text.strip(),
                "duration": round(float(duration), 2),
                "avg_logprob": round(mean_logprob, 4),
                "no_speech_prob": round(mean_no_speech, 4),
                "model_used": model_name,
                "segments_count": len(segments),
            }
        except Exception as e:
            logger.warning(f"Groq Whisper transcription with {model_name} failed: {e}")

    return {"text": "", "duration": 0, "error": "All Whisper models failed"}


def detect_filler_words(transcript_text):
    """
    Detects filler words and verbal disfluencies deterministically.
    Returns counts map, total fillers, repeated-word hesitations, and filler rate (%).
    """
    if not transcript_text or not transcript_text.strip():
        return {
            "filler_words": {},
            "filler_count": 0,
            "hesitation_repeats": 0,
            "filler_rate_pct": 0.0,
            "word_count": 0,
        }

    text_lower = transcript_text.lower()
    words = re.findall(r"\b[a-z']+\b", text_lower)
    word_count = len(words)
    counts = {}

    # 1. Multi-word phrase fillers
    for phrase in PHRASE_FILLERS:
        matches = re.findall(rf"\b{re.escape(phrase)}\b", text_lower)
        if matches:
            counts[phrase] = len(matches)

    # 2. Unambiguous verbal fillers
    for term in SINGLE_FILLERS:
        matches = re.findall(rf"\b{re.escape(term)}\b", text_lower)
        if matches:
            counts[term] = len(matches)

    # 3. Contextual fillers (count when used repetitively / hesitantly, or sentence-initial "So," / "Well," / ", like,")
    for term in CONTEXTUAL_SINGLE_FILLERS:
        # Count comma-bounded or sentence-leading or repeated uses
        comma_pattern = rf"(?:^|[,.!?]\s+){re.escape(term)}(?:,|\s+{re.escape(term)}\b|\b)"
        # Simpler balanced heuristic: count total occurrences of "like" preceded by comma or followed by "um/uh" or >1 use
        total_occ = len(re.findall(rf"\b{re.escape(term)}\b", text_lower))
        if term == "like":
            filler_like = len(re.findall(r"(?:,\s*like\b|\blike\s*,|\blike\s+(?:a|the|um|uh)\b)", text_lower))
            if filler_like > 0:
                counts["like"] = filler_like
            elif total_occ >= 3:
                counts["like"] = total_occ - 1
        elif term in ("so", "well", "right"):
            filler_ctx = len(re.findall(rf"(?:^|[.!?]\s+|,\s*){re.escape(term)}(?:,|\s+(?:um|uh|i)\b)", text_lower))
            if filler_ctx > 0:
                counts[term] = filler_ctx

    # 4. Hesitation word repetitions e.g. "I I", "the the"
    hesitation_repeats = len(re.findall(r"\b([a-z]+)\s+\1\b", text_lower))

    total_fillers = sum(counts.values()) + hesitation_repeats
    filler_rate_pct = round((total_fillers / max(word_count, 1)) * 100.0, 2)

    return {
        "filler_words": counts,
        "filler_count": total_fillers,
        "hesitation_repeats": hesitation_repeats,
        "filler_rate_pct": filler_rate_pct,
        "word_count": word_count,
    }


def _classify_pace(wpm):
    if wpm <= 0:
        return "No Speech", 40.0
    if 115 <= wpm <= 160:
        return "Optimal", 95.0
    if 95 <= wpm < 115:
        return "Slightly Slow", 82.0
    if 160 < wpm <= 185:
        return "Slightly Fast", 80.0
    if wpm < 95:
        return "Too Slow", max(45.0, 75.0 - (95 - wpm) * 0.6)
    return "Too Fast", max(45.0, 75.0 - (wpm - 185) * 0.5)


def analyze_speech_communication(transcript_text, duration_seconds=0, whisper_metadata=None, question_text=""):
    """
    Performs full communication analysis on a spoken/written candidate answer:
    - WPM & speech pace analysis
    - Filler-word detection & hesitation frequency
    - Grammar checking & corrections (Groq LLM + fallback)
    - Pronunciation & speech clarity evaluation (Whisper acoustic logprob + LLM lexical fluency)
    - Response completeness & communication quality score (0-100)
    """
    text = (transcript_text or "").strip()
    filler_stats = detect_filler_words(text)
    word_count = filler_stats["word_count"]

    if word_count == 0:
        return {
            "word_count": 0,
            "duration_seconds": duration_seconds,
            "wpm": 0,
            "pace_label": "No Speech Detected",
            "pace_score": 0.0,
            "filler_words": {},
            "filler_count": 0,
            "hesitation_repeats": 0,
            "filler_rate_pct": 0.0,
            "filler_score": 0.0,
            "grammar_score": 0.0,
            "grammar_issues": ["No spoken or written response provided."],
            "pronunciation_score": 0.0,
            "speech_clarity_score": 0.0,
            "response_completeness_score": 0.0,
            "communication_score": 0.0,
            "communication_summary": "No answer recorded for speech evaluation.",
        }

    # Estimate duration if audio duration wasn't captured (e.g., text-only fallback)
    effective_duration = float(duration_seconds or 0)
    if effective_duration <= 0:
        # Assume natural reading/speaking duration ~130 WPM
        effective_duration = max(10.0, (word_count / 130.0) * 60.0)

    wpm = round((word_count / max(effective_duration, 1.0)) * 60.0, 1)
    # Clamp unrealistic single-word quick clicks
    if word_count < 6 and effective_duration < 5:
        wpm = min(wpm, 140.0)

    pace_label, pace_score = _classify_pace(wpm)

    # Filler score: 0 fillers -> 100, <=2% -> 90, higher filler rate penalizes
    filler_rate = filler_stats["filler_rate_pct"]
    filler_score = round(max(30.0, min(100.0, 100.0 - filler_rate * 4.5)), 1)

    # Whisper acoustic confidence proxy for pronunciation clarity
    whisper_pronunciation_base = 84.0
    if whisper_metadata and "avg_logprob" in whisper_metadata:
        lp = whisper_metadata["avg_logprob"]  # typically -0.1 (very clear) to -1.0 (unclear)
        nsp = whisper_metadata.get("no_speech_prob", 0.05)
        whisper_pronunciation_base = max(45.0, min(98.0, 100.0 + (lp * 32.0) - (nsp * 25.0)))

    # AI Grammar, Clarity, Pronunciation & Completeness assessment via Groq
    ai_eval = _evaluate_linguistics_with_groq(text, question_text, wpm, filler_stats)

    grammar_score = float(ai_eval.get("grammar_score", 80.0))
    pronunciation_score = round(
        (whisper_pronunciation_base * 0.5 + float(ai_eval.get("articulation_score", 82.0)) * 0.5)
        if whisper_metadata and "avg_logprob" in whisper_metadata
        else float(ai_eval.get("articulation_score", 80.0)),
        1,
    )
    clarity_score = round(
        0.4 * pace_score + 0.3 * filler_score + 0.3 * pronunciation_score,
        1,
    )
    completeness_score = float(ai_eval.get("completeness_score", min(95.0, 40.0 + word_count * 0.8)))

    communication_score = round(
        0.25 * clarity_score
        + 0.25 * grammar_score
        + 0.15 * filler_score
        + 0.15 * pace_score
        + 0.20 * completeness_score,
        1,
    )

    return {
        "word_count": word_count,
        "duration_seconds": round(effective_duration, 1),
        "wpm": wpm,
        "pace_label": pace_label,
        "pace_score": round(pace_score, 1),
        "filler_words": filler_stats["filler_words"],
        "filler_count": filler_stats["filler_count"],
        "hesitation_repeats": filler_stats["hesitation_repeats"],
        "filler_rate_pct": filler_rate,
        "filler_score": filler_score,
        "grammar_score": round(grammar_score, 1),
        "grammar_issues": ai_eval.get("grammar_issues", []),
        "pronunciation_score": pronunciation_score,
        "speech_clarity_score": clarity_score,
        "response_completeness_score": round(completeness_score, 1),
        "communication_score": communication_score,
        "communication_summary": ai_eval.get("communication_summary", ""),
    }


def _evaluate_linguistics_with_groq(transcript_text, question_text, wpm, filler_stats):
    client = get_groq_client()
    if client:
        prompt = (
            "Analyze the following candidate interview transcript for verbal communication quality.\n"
            "Return strict JSON with these exact keys:\n"
            "- grammar_score (number 0-100 evaluating grammatical correctness and sentence structure)\n"
            "- grammar_issues (array of up to 3 concise grammar/phrasing issues observed, or empty array if none)\n"
            "- articulation_score (number 0-100 evaluating lexical clarity, vocabulary precision, and fluency)\n"
            "- completeness_score (number 0-100 evaluating how well-formed and complete the response is)\n"
            "- communication_summary (1-2 sentence assessment of speaking style, clarity, and polish)"
        )
        user_msg = (
            f"Question: {question_text or 'Interview Question'}\n"
            f"WPM: {wpm}, Filler count: {filler_stats['filler_count']}\n"
            f"Candidate Transcript:\n{transcript_text[:3000]}"
        )
        for model_name in PREFERRED_MODELS:
            try:
                resp = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": user_msg},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                )
                return json.loads(resp.choices[0].message.content)
            except Exception as e:
                logger.warning(f"Groq speech linguistics check with {model_name} failed: {e}")

    # Deterministic fallback
    wc = filler_stats["word_count"]
    sentences = [s.strip() for s in re.split(r"[.!?]+", transcript_text) if s.strip()]
    avg_len = wc / max(len(sentences), 1)
    grammar_fallback = 85.0 if 6 <= avg_len <= 28 else 74.0
    completeness_fallback = min(92.0, max(45.0, 42.0 + wc * 0.7))
    return {
        "grammar_score": grammar_fallback,
        "grammar_issues": [] if grammar_fallback >= 80 else ["Consider structuring thoughts into clearer, concise sentences."],
        "articulation_score": max(55.0, 88.0 - filler_stats["filler_rate_pct"] * 2.5),
        "completeness_score": round(completeness_fallback, 1),
        "communication_summary": (
            f"Delivered {wc} words at {wpm} WPM with {filler_stats['filler_count']} filler word(s)."
        ),
    }
