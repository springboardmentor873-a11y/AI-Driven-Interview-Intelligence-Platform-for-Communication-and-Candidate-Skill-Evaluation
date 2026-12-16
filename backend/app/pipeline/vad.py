"""Voice activity detection: Silero VAD (ONNX, bundled with the silero-vad package) > energy threshold."""
from __future__ import annotations

import importlib.util
import logging
import os
import threading
import time

import numpy as np

from .audio import SR

log = logging.getLogger("smarthire.vad")
CHUNK = 512
CONTEXT = 64
_session = None
_lock = threading.Lock()
_status = {"state": "not_loaded", "detail": ""}


def status() -> dict:
    return dict(_status)


def _model_path() -> str | None:
    spec = importlib.util.find_spec("silero_vad")
    if not spec or not spec.origin:
        return None
    path = os.path.join(os.path.dirname(spec.origin), "data", "silero_vad.onnx")
    return path if os.path.exists(path) else None


def _load():
    global _session
    with _lock:
        if _session is not None or _status["state"] == "unavailable":
            return _session
        try:
            import onnxruntime

            path = _model_path()
            if not path:
                raise FileNotFoundError("silero_vad.onnx not found; pip install silero-vad --no-deps")
            opts = onnxruntime.SessionOptions()
            opts.inter_op_num_threads = 1
            opts.intra_op_num_threads = 1
            _session = onnxruntime.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])
            _status.update(state="ready", detail="silero-vad onnx")
        except Exception as exc:
            _status.update(state="unavailable", detail=str(exc)[:200])
            log.warning("Silero VAD unavailable, using energy VAD: %s", exc)
        return _session


def speech_probabilities(pcm: np.ndarray) -> np.ndarray | None:
    sess = _load()
    if sess is None:
        return None
    state = np.zeros((2, 1, 128), dtype=np.float32)
    context = np.zeros((1, CONTEXT), dtype=np.float32)
    sr = np.array(SR, dtype=np.int64)
    probs = []
    for i in range(0, len(pcm) - CHUNK + 1, CHUNK):
        x = np.concatenate([context, pcm[i : i + CHUNK].reshape(1, -1)], axis=1).astype(np.float32)
        out, state = sess.run(None, {"input": x, "state": state, "sr": sr})
        context = x[:, -CONTEXT:]
        probs.append(float(out.reshape(-1)[0]))
    return np.array(probs, dtype=np.float32)


def energy_probabilities(pcm: np.ndarray) -> np.ndarray:
    n = len(pcm) // CHUNK
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    frames = pcm[: n * CHUNK].reshape(n, CHUNK)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    noise = np.percentile(db, 10)
    return ((db > max(noise + 12, -50)).astype(np.float32))


def detect(pcm: np.ndarray, threshold: float = 0.5, min_speech: float = 0.15, min_gap: float = 0.25) -> dict:
    """Returns speech segments [(start, end)] in seconds, the provider used and its latency."""
    t0 = time.perf_counter()
    probs = speech_probabilities(pcm) if pcm.size else None
    provider = "silero-vad"
    if probs is None:
        probs = energy_probabilities(pcm)
        provider = "energy-vad"
    hop = CHUNK / SR
    segs: list[list[float]] = []
    cur: list[float] | None = None
    for i, p in enumerate(probs):
        t = i * hop
        if p >= threshold:
            if cur is None:
                cur = [t, t + hop]
            else:
                cur[1] = t + hop
        elif cur is not None:
            segs.append(cur)
            cur = None
    if cur is not None:
        segs.append(cur)
    merged: list[list[float]] = []
    for s in segs:
        if merged and s[0] - merged[-1][1] < min_gap:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    merged = [s for s in merged if s[1] - s[0] >= min_speech]
    return {"segments": [(round(a, 2), round(b, 2)) for a, b in merged], "provider": provider,
            "latency_ms": int((time.perf_counter() - t0) * 1000), "duration": round(len(pcm) / SR, 2)}
