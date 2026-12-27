import io
import math
import wave
import struct
from typing import Dict, Any, List, Optional


VOCAL_DISCLAIMER = (
    "These vocal characteristics and tone indicators are uncertain AI estimates generated "
    "solely for interview coaching and self-reflection. They do not represent factual judgments "
    "about a candidate's actual emotions and must never be used as standalone hiring decisions."
)


def _clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, float(val))), 1)


class VocalEmotionAnalysisService:
    """
    Privacy-conscious acoustic vocal characteristics estimator for SmartHire AI.
    Analyzes PCM WAV files directly or live Web Audio API acoustic telemetry
    captured in the browser (no external cloud biometric upload required).
    """

    @staticmethod
    def extract_wav_telemetry(audio_bytes: bytes) -> Optional[Dict[str, float]]:
        """
        Extracts basic acoustic energy, zero-crossing variation, and silence ratio
        from a 16-bit PCM WAV byte buffer using only the Python standard library.
        """
        if not audio_bytes or len(audio_bytes) < 44:
            return None
        if audio_bytes[:4] != b"RIFF" or audio_bytes[8:12] != b"WAVE":
            return None
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                sampwidth = wf.getsampwidth()
                nchannels = wf.getnchannels()
                rate = wf.getframerate() or 16000
                nframes = wf.getnframes()
                if sampwidth != 2 or nframes == 0:
                    return None

                raw = wf.readframes(min(nframes, rate * 180))  # Cap at 3 min
                total_samples = len(raw) // 2
                if total_samples == 0:
                    return None

                samples = struct.unpack(f"<{total_samples}h", raw[: total_samples * 2])
                if nchannels > 1:
                    samples = samples[::nchannels]

                frame_size = max(160, int(rate * 0.05))  # 50ms windows
                rms_vals: List[float] = []
                zcr_vals: List[float] = []
                silent_frames = 0

                for i in range(0, len(samples) - frame_size + 1, frame_size):
                    window = samples[i : i + frame_size]
                    norm = [s / 32768.0 for s in window]
                    rms = math.sqrt(sum(x * x for x in norm) / frame_size)
                    rms_vals.append(rms)

                    crossings = 0
                    for j in range(1, frame_size):
                        if (norm[j] >= 0 and norm[j - 1] < 0) or (norm[j] < 0 and norm[j - 1] >= 0):
                            crossings += 1
                    zcr_vals.append(crossings / frame_size)

                    if rms < 0.015:
                        silent_frames += 1

                if not rms_vals:
                    return None

                avg_rms = sum(rms_vals) / len(rms_vals)
                peak_rms = max(rms_vals)
                rms_var = sum((r - avg_rms) ** 2 for r in rms_vals) / len(rms_vals)
                rms_std = math.sqrt(rms_var)

                zcr_mean = sum(zcr_vals) / len(zcr_vals)
                zcr_var = sum((z - zcr_mean) ** 2 for z in zcr_vals) / len(zcr_vals)
                zcr_std = math.sqrt(zcr_var)

                silence_ratio = silent_frames / len(rms_vals)
                duration_secs = len(samples) / float(rate)

                return {
                    "avg_rms": round(avg_rms, 5),
                    "peak_rms": round(peak_rms, 5),
                    "rms_std": round(rms_std, 5),
                    "zcr_mean": round(zcr_mean, 5),
                    "zcr_std": round(zcr_std, 5),
                    "silence_ratio": round(silence_ratio, 4),
                    "duration_seconds": round(duration_secs, 2),
                }
        except Exception:
            return None

    @classmethod
    def analyze_from_telemetry(
        cls,
        telemetry: Dict[str, float],
        source: str = "webrtc_telemetry",
    ) -> Dict[str, Any]:
        """
        Converts acoustic telemetry into understandable vocal characteristic estimates
        with explicit uncertainty and constructive coaching feedback.
        """
        avg_rms = max(0.0, float(telemetry.get("avg_rms", 0.0)))
        peak_rms = max(avg_rms, float(telemetry.get("peak_rms", avg_rms)))
        rms_std = max(0.0, float(telemetry.get("rms_std", 0.0)))
        zcr_std = max(0.0, float(telemetry.get("zcr_std", 0.0)))
        silence_ratio = max(0.0, min(1.0, float(telemetry.get("silence_ratio", 0.0))))
        duration_seconds = max(0.0, float(telemetry.get("duration_seconds", 0.0)))

        # Convert RMS to approximate dBFS (clamped between -60 and 0 dB)
        avg_energy_db = round(max(-60.0, min(0.0, 20.0 * math.log10(max(avg_rms, 1e-3)))), 1)

        # 1. Vocal Energy Score (optimal interview RMS roughly 0.06–0.22)
        if avg_rms < 0.01:
            vocal_energy = 15.0
        elif avg_rms < 0.05:
            vocal_energy = 35.0 + ((avg_rms - 0.01) / 0.04) * 30.0
        elif avg_rms <= 0.25:
            vocal_energy = 68.0 + min(26.0, ((avg_rms - 0.05) / 0.20) * 26.0)
        else:
            vocal_energy = 88.0 - min(20.0, (avg_rms - 0.25) * 40.0)
        vocal_energy = _clamp(vocal_energy)

        # 2. Speech Variation Score (combining amplitude dynamics + ZCR intonation spread)
        amp_cv = (rms_std / max(avg_rms, 0.005))
        variation_raw = min(100.0, (amp_cv * 65.0) + (zcr_std * 420.0) + 18.0)
        speech_variation = _clamp(variation_raw)

        # 3. Speaking Consistency Score (active speech balance + controlled dynamics)
        pause_penalty = 0.0
        if silence_ratio > 0.45:
            pause_penalty = (silence_ratio - 0.45) * 85.0
        elif silence_ratio < 0.05 and duration_seconds > 10:
            pause_penalty = 10.0  # Very rushed with almost no natural pauses
        stability_bonus = 22.0 if 0.25 <= amp_cv <= 0.95 else 10.0
        speaking_consistency = _clamp(76.0 - pause_penalty + stability_bonus - (max(0.0, amp_cv - 1.2) * 18.0))

        # 4. Speaking Confidence Indicator (composite proxy estimate, NOT factual emotion)
        speaking_confidence = _clamp(
            (vocal_energy * 0.32)
            + (speaking_consistency * 0.38)
            + (speech_variation * 0.20)
            + (max(0.0, (1.0 - silence_ratio)) * 10.0)
        )

        # 5. Soft Estimated Tone Indicators (normalized distribution summing to 1.0)
        raw_composed = max(0.05, speaking_consistency * 0.7 + (100 - abs(vocal_energy - 72)) * 0.3)
        raw_engaged = max(0.05, speech_variation * 0.65 + vocal_energy * 0.35)
        raw_energetic = max(0.05, vocal_energy * 0.75 + speech_variation * 0.25)
        raw_cautious = max(0.05, (silence_ratio * 100) * 0.6 + max(0.0, 65 - vocal_energy) * 0.6)

        total_raw = raw_composed + raw_engaged + raw_energetic + raw_cautious
        tone_indicators = {
            "composed": round(raw_composed / total_raw, 2),
            "engaged": round(raw_engaged / total_raw, 2),
            "energetic": round(raw_energetic / total_raw, 2),
            "cautious": round(raw_cautious / total_raw, 2),
        }

        uncertainty_level = "high" if duration_seconds < 5.0 else "moderate"

        feedback = cls._build_feedback(
            vocal_energy=vocal_energy,
            speech_variation=speech_variation,
            speaking_consistency=speaking_consistency,
            silence_ratio=silence_ratio,
            duration_seconds=duration_seconds,
        )
        summary = (
            f"Estimated vocal profile from {round(duration_seconds, 1)}s of audio "
            f"(confidence indicator: {speaking_confidence}/100, energy: {vocal_energy}/100, "
            f"variation: {speech_variation}/100, consistency: {speaking_consistency}/100). "
            f"Uncertainty: {uncertainty_level}."
        )

        return {
            "analysis_source": source,
            "speaking_confidence_indicator": speaking_confidence,
            "vocal_energy_score": vocal_energy,
            "speech_variation_score": speech_variation,
            "speaking_consistency_score": speaking_consistency,
            "avg_energy_db": avg_energy_db,
            "silence_ratio": round(silence_ratio, 4),
            "duration_seconds": round(duration_seconds, 2),
            "estimated_tone_indicators": tone_indicators,
            "uncertainty_level": uncertainty_level,
            "disclaimer": VOCAL_DISCLAIMER,
            "feedback": feedback,
            "summary": summary,
        }

    @classmethod
    def aggregate_analyses(cls, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregates multiple answer-level vocal analyses into a session-level estimate."""
        if not items:
            return {
                "analysis_source": "aggregated_session",
                "speaking_confidence_indicator": 0.0,
                "vocal_energy_score": 0.0,
                "speech_variation_score": 0.0,
                "speaking_consistency_score": 0.0,
                "avg_energy_db": -60.0,
                "silence_ratio": 0.0,
                "duration_seconds": 0.0,
                "estimated_tone_indicators": {},
                "uncertainty_level": "high",
                "disclaimer": VOCAL_DISCLAIMER,
                "feedback": ["Enable voice analysis consent and record an answer to receive vocal coaching insights."],
                "summary": "No vocal analysis samples recorded for this session yet.",
            }

        n = len(items)
        avg_conf = round(sum(i["speaking_confidence_indicator"] for i in items) / n, 1)
        avg_energy = round(sum(i["vocal_energy_score"] for i in items) / n, 1)
        avg_var = round(sum(i["speech_variation_score"] for i in items) / n, 1)
        avg_cons = round(sum(i["speaking_consistency_score"] for i in items) / n, 1)
        avg_db = round(sum(i.get("avg_energy_db", -30.0) for i in items) / n, 1)
        avg_silence = round(sum(i.get("silence_ratio", 0.0) for i in items) / n, 4)
        total_dur = round(sum(i.get("duration_seconds", 0.0) for i in items), 2)

        keys = ["composed", "engaged", "energetic", "cautious"]
        tone_avg = {}
        for k in keys:
            vals = [i.get("estimated_tone_indicators", {}).get(k, 0.0) for i in items]
            tone_avg[k] = round(sum(vals) / n, 2)

        uncertainty = "high" if total_dur < 10.0 else "moderate"
        feedback = cls._build_feedback(avg_energy, avg_var, avg_cons, avg_silence, total_dur)
        summary = (
            f"Aggregated vocal estimate across {n} recorded answer{'s' if n != 1 else ''} "
            f"({total_dur}s total): confidence indicator {avg_conf}/100, energy {avg_energy}/100, "
            f"variation {avg_var}/100, consistency {avg_cons}/100."
        )

        return {
            "analysis_source": "aggregated_session",
            "speaking_confidence_indicator": avg_conf,
            "vocal_energy_score": avg_energy,
            "speech_variation_score": avg_var,
            "speaking_consistency_score": avg_cons,
            "avg_energy_db": avg_db,
            "silence_ratio": avg_silence,
            "duration_seconds": total_dur,
            "estimated_tone_indicators": tone_avg,
            "uncertainty_level": uncertainty,
            "disclaimer": VOCAL_DISCLAIMER,
            "feedback": feedback,
            "summary": summary,
        }

    @staticmethod
    def _build_feedback(
        vocal_energy: float,
        speech_variation: float,
        speaking_consistency: float,
        silence_ratio: float,
        duration_seconds: float,
    ) -> List[str]:
        tips: List[str] = []

        if vocal_energy < 50:
            tips.append("Vocal energy sounded quiet—try speaking slightly closer to the microphone and projecting from the diaphragm.")
        elif vocal_energy >= 80:
            tips.append("Strong vocal projection detected—your voice carried clearly through the recording.")
        else:
            tips.append("Balanced vocal volume—maintain this comfortable level across longer technical explanations.")

        if speech_variation < 42:
            tips.append("Delivery sounded relatively flat/monotone; add light emphasis on key metrics and action verbs to keep listeners engaged.")
        elif speech_variation >= 68:
            tips.append("Good dynamic speech variation—your phrasing sounded expressive and engaging.")

        if silence_ratio > 0.45:
            tips.append("Noticeable pause ratio detected—jotting 2–3 STAR bullet points before answering can make transitions smoother.")
        elif speaking_consistency >= 75:
            tips.append("Consistent speaking rhythm throughout the response.")

        if duration_seconds < 5.0:
            tips.append("Very short audio sample—longer responses produce more reliable acoustic estimates.")

        return tips or ["Maintain steady breathing and clear articulation."]
