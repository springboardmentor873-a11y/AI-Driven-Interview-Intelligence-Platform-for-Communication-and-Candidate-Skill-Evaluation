"""Prosody with praat-parselmouth: pitch variation and energy steadiness, relative to the speaker.

Shown as measured information only. It is never part of a score, because absolute pitch and loudness
differ by voice, gender and accent (see README, Fairness).
"""
from __future__ import annotations

import time

import numpy as np

from .audio import SR


def analyse(pcm: np.ndarray) -> dict | None:
    if pcm.size < SR // 2:
        return None
    t0 = time.perf_counter()
    try:
        import parselmouth
    except ImportError:
        return None
    snd = parselmouth.Sound(pcm.astype(np.float64), sampling_frequency=SR)
    pitch = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
    f0 = pitch.selected_array["frequency"]
    voiced = f0[f0 > 0]
    intensity = snd.to_intensity(minimum_pitch=75, time_step=0.01).values.reshape(-1)
    loud = intensity[intensity > 0]
    out: dict = {"provider": "praat-parselmouth", "version": parselmouth.__version__,
                 "voiced_ratio": round(float(len(voiced) / max(1, len(f0))), 3)}
    if voiced.size >= 10:
        semis = 12 * np.log2(voiced / np.median(voiced))
        out["pitch_variation_semitones"] = round(float(np.std(semis)), 2)
        out["pitch_range_semitones"] = round(float(np.percentile(semis, 95) - np.percentile(semis, 5)), 2)
    else:
        out["pitch_variation_semitones"] = None
        out["pitch_range_semitones"] = None
    out["energy_variation_db"] = round(float(np.std(loud)), 2) if loud.size >= 10 else None
    out["latency_ms"] = int((time.perf_counter() - t0) * 1000)
    return out
