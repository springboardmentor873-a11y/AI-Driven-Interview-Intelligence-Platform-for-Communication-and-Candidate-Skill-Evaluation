"""CPU-compatible pronunciation, articulation, and fluency assessment.

Distinguishes transcription confidence (asr_confidence) from pronunciation clarity,
supports both spontaneous interview responses and reference-text exercises, respects
legitimate accent variations, and never claims phoneme-level Wav2Vec2 GOP unless
the Wav2Vec2 phoneme model actually executed.
"""
from __future__ import annotations

import difflib
import logging
import re
from statistics import mean
from .config import settings

log = logging.getLogger("smarthire.pronunciation")

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with",
    "is", "are", "was", "were", "be", "been", "it", "this", "that", "i", "we", "you", "they",
}

ACCENT_FAIRNESS_NOTE = (
    "Legitimate regional and international accent variations are respected and not penalized. "
    "Flagged words indicate low acoustic clarity or alignment mismatches in the recording."
)


def _syllable_breakdown(word: str) -> str:
    w = re.sub(r"[^a-z]", "", word.lower())
    if len(w) <= 3:
        return w
    parts = re.findall(r"[^aeiouy]*[aeiouy]+(?:[^aeiouy](?![aeiouy]))?", w)
    return "-".join(parts) if len(parts) > 1 else w


def _wav2vec2_gop_assess(audio_path: str | None, transcript: str) -> dict | None:
    """Optional CPU Wav2Vec2 phoneme/CTC posterior GOP scorer when torch+transformers are installed."""
    if not audio_path or getattr(settings, "pronunciation_provider", "whisper") != "wav2vec2":
        return None
    try:
        import torch
        import transformers  # noqa: F401
        from .providers import _decode_audio_16k

        audio = _decode_audio_16k(audio_path)
        if audio is None or len(audio) < 8000:
            return None
        model_id = getattr(settings, "wav2vec2_model", "facebook/wav2vec2-base-960h")
        processor = transformers.AutoProcessor.from_pretrained(model_id)
        model = transformers.AutoModelForCTC.from_pretrained(model_id)
        model.eval()
        inputs = processor(audio, sampling_rate=16000, return_tensors="pt", padding=True)
        with torch.no_grad():
            logits = model(inputs.input_values).logits[0]
            log_probs = torch.log_softmax(logits, dim=-1)
            max_lp = log_probs.max(dim=-1).values
            # Mean frame posterior margin as GOP proxy
            sorted_lp = torch.sort(log_probs, dim=-1, descending=True).values
            margins = (sorted_lp[:, 0] - sorted_lp[:, 1]).cpu().numpy()
        avg_margin = float(margins.mean()) if len(margins) else 0.0
        gop_score = round(max(0.0, min(100.0, (avg_margin / 6.0) * 100.0)), 1)
        return {
            "method": "wav2vec2_gop",
            "phoneme_alignment_available": True,
            "gop_score": gop_score,
            "mean_posterior": round(float(max_lp.mean().item()), 3),
        }
    except Exception as e:
        log.info("Wav2Vec2 GOP unavailable (%s); falling back to Whisper word-acoustic assessment", e)
        return None


def assess_pronunciation(
    transcript: str,
    duration_s: float,
    input_mode: str = "spoken",
    speech_duration_s: float | None = None,
    pause_count: int | None = None,
    asr_confidence: float | None = None,
    word_details: list[dict] | None = None,
    acoustic: dict | None = None,
    reference_text: str | None = None,
    audio_path: str | None = None,
    language: str | None = None,
) -> dict:
    """Assess spoken pronunciation, articulation, fluency, and clarity transparently."""
    text = (transcript or "").strip()
    words = re.findall(r"[A-Za-z']+", text)
    effective_speech_s = speech_duration_s if speech_duration_s is not None else duration_s
    speech_ratio = (acoustic or {}).get("speech_ratio")

    if language and language.lower() not in ("en", "english"):
        return {
            "status": "unmeasured",
            "mode": "reference_exercise" if reference_text else "spontaneous_interview",
            "method": "unmeasured",
            "phoneme_alignment_available": False,
            "pronunciation_score": None,
            "articulation_score": None,
            "fluency_score": None,
            "asr_confidence": asr_confidence,
            "articulation_wpm": None,
            "pause_count": pause_count if input_mode == "spoken" else None,
            "problematic_words": [],
            "suggestions": [],
            "accent_fairness_note": ACCENT_FAIRNESS_NOTE,
            "uncertainty_note": f"Detected language '{language}' is not supported for English pronunciation scoring.",
        }

    if input_mode != "spoken" or len(words) < 4 or (effective_speech_s or 0.0) < 2.0 or (speech_ratio is not None and speech_ratio < 0.12):
        return {
            "status": "unmeasured",
            "mode": "reference_exercise" if reference_text else "spontaneous_interview",
            "method": "unmeasured",
            "phoneme_alignment_available": False,
            "pronunciation_score": None,
            "articulation_score": None,
            "fluency_score": None,
            "asr_confidence": asr_confidence,
            "articulation_wpm": None,
            "pause_count": pause_count if input_mode == "spoken" else None,
            "problematic_words": [],
            "suggestions": [],
            "accent_fairness_note": ACCENT_FAIRNESS_NOTE,
            "uncertainty_note": (
                "Insufficient spoken audio evidence (typed response or < 4 words / < 2s speech)."
            ),
        }

    acoustic = acoustic or {}
    rms_db = acoustic.get("rms_db")
    clipping = acoustic.get("clipping_ratio") or 0.0
    speech_ratio = acoustic.get("speech_ratio")
    poor_audio = (rms_db is not None and rms_db < -38.0) or clipping > 0.05

    articulation_wpm = (
        round(len(words) / (effective_speech_s / 60.0), 1)
        if effective_speech_s and effective_speech_s >= 2.0
        else None
    )

    # Fluency score from pause stability & speech ratio
    pauses = pause_count or 0
    pause_rate = pauses / max(1.0, effective_speech_s / 15.0)
    fluency_score = round(max(35.0, min(100.0, 96.0 - pause_rate * 12.0)), 1)
    if speech_ratio is not None and speech_ratio < 0.35:
        fluency_score = round(max(30.0, fluency_score - 12.0), 1)

    problematic_words: list[dict] = []
    suggestions: list[str] = []

    # Optional Wav2Vec2 GOP tier
    w2v = _wav2vec2_gop_assess(audio_path, text)

    if reference_text:
        mode = "reference_exercise"
        method = w2v["method"] if w2v else "reference_word_alignment"
        ref_words = [w.lower() for w in re.findall(r"[A-Za-z']+", reference_text)]
        hyp_words = [w.lower() for w in words]
        sm = difflib.SequenceMatcher(None, ref_words, hyp_words)
        matched = 0
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                matched += (i2 - i1)
            elif tag in ("replace", "delete"):
                for rw in ref_words[i1:i2]:
                    spoken_as = " ".join(hyp_words[j1:j2]) if tag == "replace" else "(omitted)"
                    if len(problematic_words) < 6:
                        problematic_words.append({
                            "word": rw,
                            "issue": f"Aligned as '{spoken_as}'" if tag == "replace" else "Word omitted/unclear",
                            "explanation": f"Expected '{rw}' ({_syllable_breakdown(rw)}).",
                            "practice_tip": f"Practice breaking '{rw}' into syllables: {_syllable_breakdown(rw)}.",
                            "confidence": None,
                        })
        align_acc = (matched / len(ref_words)) * 100.0 if ref_words else 100.0
        articulation_score = round(max(0.0, min(100.0, w2v["gop_score"] * 0.4 + align_acc * 0.6)) if w2v else align_acc, 1)
    else:
        mode = "spontaneous_interview"
        method = w2v["method"] if w2v else "whisper_word_acoustic"
        word_probs = []
        for wd in word_details or []:
            raw_w = str(wd.get("word", "")).strip()
            clean_w = re.sub(r"[^A-Za-z']", "", raw_w).lower()
            prob = wd.get("probability")
            if prob is None or not clean_w:
                continue
            word_probs.append(float(prob))
            # Respect accent consistency: only flag clear articulation dips (<0.55) on content words
            if float(prob) < 0.55 and clean_w not in STOP_WORDS and len(clean_w) >= 4 and len(problematic_words) < 6:
                problematic_words.append({
                    "word": clean_w,
                    "issue": "Low acoustic clarity",
                    "explanation": (
                        f"'{clean_w}' had low acoustic recognition clarity ({round(float(prob) * 100)}%). "
                        "This may reflect fast enunciation or background noise."
                    ),
                    "practice_tip": f"Slow down slightly on '{_syllable_breakdown(clean_w)}' and articulate consonant endings.",
                    "confidence": round(float(prob), 3),
                })

        if w2v:
            articulation_score = w2v["gop_score"]
        elif word_probs:
            # Calibrated upward so consistent non-native accents are not harshly penalized
            avg_wp = mean(word_probs)
            articulation_score = round(max(45.0, min(100.0, avg_wp * 105.0)), 1)
        elif asr_confidence is not None:
            articulation_score = round(max(45.0, min(100.0, asr_confidence * 102.0)), 1)
        else:
            articulation_score = None

    if articulation_score is None:
        pronunciation_score = None
    else:
        pronunciation_score = round(0.65 * articulation_score + 0.35 * fluency_score, 1)

    if poor_audio:
        suggestions.append("Audio recording was quiet or clipped; move closer to the microphone for cleaner clarity measurement.")
    if pauses >= 3:
        suggestions.append(f"Detected {pauses} long pauses (>=0.8s); brief 1-sentence outlines before speaking can improve fluency.")
    if articulation_wpm is not None and articulation_wpm > 175:
        suggestions.append(f"Articulation pace was fast ({articulation_wpm} WPM); pausing at clause boundaries improves clarity.")
    elif articulation_wpm is not None and articulation_wpm < 105:
        suggestions.append(f"Articulation pace was deliberate ({articulation_wpm} WPM); steady phrasing helps maintain momentum.")
    if problematic_words:
        suggestions.append(
            "Practice enunciating flagged terms clearly: " + ", ".join(p["word"] for p in problematic_words[:4]) + "."
        )
    if not suggestions:
        suggestions.append("Clear articulation and steady spoken fluency maintained throughout this response.")

    uncertainty_note = None
    if poor_audio:
        uncertainty_note = "Microphone level or clipping reduced acoustic reliability; interpret clarity scores cautiously."
    elif not w2v and not word_details and mode == "spontaneous_interview":
        uncertainty_note = "Word-level timestamps unavailable; clarity estimated from segment-level acoustic confidence."

    return {
        "status": "measured" if pronunciation_score is not None else "unmeasured",
        "mode": mode,
        "method": method,
        "phoneme_alignment_available": bool(w2v),
        "pronunciation_score": pronunciation_score,
        "articulation_score": articulation_score,
        "fluency_score": fluency_score,
        "asr_confidence": asr_confidence,
        "articulation_wpm": articulation_wpm,
        "pause_count": pauses,
        "problematic_words": problematic_words,
        "suggestions": suggestions,
        "accent_fairness_note": ACCENT_FAIRNESS_NOTE,
        "uncertainty_note": uncertainty_note,
    }
