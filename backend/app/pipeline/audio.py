"""Audio assembly: chunked WebM/Opus segments from the browser -> one 16 kHz mono PCM signal."""
from __future__ import annotations

import io
import wave

import numpy as np

SR = 16000


def decode_bytes(data: bytes) -> np.ndarray:
    """Decode any container PyAV understands into 16 kHz mono float32 in [-1, 1]."""
    import av

    out: list[np.ndarray] = []
    with av.open(io.BytesIO(data), mode="r") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            return np.zeros(0, dtype=np.float32)
        resampler = av.AudioResampler(format="flt", layout="mono", rate=SR)
        for frame in container.decode(stream):
            for rf in resampler.resample(frame):  # type: ignore[arg-type]
                out.append(rf.to_ndarray().reshape(-1))
        for rf in resampler.resample(None):
            out.append(rf.to_ndarray().reshape(-1))
    if not out:
        return np.zeros(0, dtype=np.float32)
    return np.clip(np.concatenate(out).astype(np.float32), -1.0, 1.0)


def assemble(segments: list[bytes]) -> np.ndarray:
    """Each segment is one MediaRecorder run (chunks concatenated). Segments exist because a reload
    or crash starts a new recorder whose stream cannot be appended to the previous one."""
    parts = []
    for seg in segments:
        if seg:
            try:
                pcm = decode_bytes(seg)
            except Exception:
                pcm = np.zeros(0, dtype=np.float32)
            if pcm.size:
                parts.append(pcm)
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def to_wav_bytes(pcm: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def from_wav_bytes(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data), "rb") as w:
        raw = w.readframes(w.getnframes())
        sr = w.getframerate()
        ch = w.getnchannels()
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        idx = np.linspace(0, len(pcm) - 1, int(len(pcm) * SR / sr))
        pcm = np.interp(idx, np.arange(len(pcm)), pcm).astype(np.float32)
    return pcm


def waveform_peaks(pcm: np.ndarray, points: int = 400) -> list[float]:
    if pcm.size == 0:
        return []
    n = max(1, len(pcm) // points)
    usable = pcm[: n * points] if len(pcm) >= points else np.pad(pcm, (0, points - len(pcm)))
    peaks = np.abs(usable.reshape(points, -1)).max(axis=1)
    top = float(peaks.max()) or 1.0
    return [round(float(p) / top, 3) for p in peaks]
