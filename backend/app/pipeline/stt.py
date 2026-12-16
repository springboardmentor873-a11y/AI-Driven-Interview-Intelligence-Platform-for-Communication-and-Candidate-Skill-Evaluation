"""Speech to text behind one interface: local faster-whisper > hosted Whisper > browser transcript.

Every result carries word-level timing. Only Whisper gives true word timestamps; the browser fallback
interpolates word times inside each recognised phrase and is marked approximate.
"""
from __future__ import annotations

import logging
import os
import re
import tempfile
import threading
import time
from dataclasses import dataclass, field

import numpy as np

from ..config import settings
from ..services.llm import llm
from .audio import SR, to_wav_bytes

log = logging.getLogger("smarthire.stt")


@dataclass
class Transcript:
    words: list[dict]                 # [{w, start, end, p}]
    provider: str
    model: str
    word_level: bool                  # True when timings come from the recogniser, False when interpolated
    latency_ms: int = 0
    fallback_from: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(w["w"] for w in self.words).strip()

    def log_entry(self) -> dict:
        return {"stage": "transcribe", "provider": self.provider, "model": self.model,
                "latency_ms": self.latency_ms, "word_level": self.word_level, "fallback_from": self.fallback_from}


# ----- local faster-whisper ---------------------------------------------------

_local_model = None
_local_lock = threading.Lock()
_local_status: dict = {"state": "not_loaded", "detail": ""}


def local_status() -> dict:
    return dict(_local_status)


def _load_local():
    global _local_model
    with _local_lock:
        if _local_model is not None:
            return _local_model
        if _local_status["state"] == "unavailable":
            return None
        try:
            from faster_whisper import WhisperModel

            _local_model = WhisperModel(
                settings.whisper_local_model, device=settings.whisper_local_device,
                compute_type=settings.whisper_local_compute_type,
                local_files_only=not settings.whisper_download,
            )
            _local_status.update(state="ready", detail=settings.whisper_local_model)
        except Exception as exc:
            msg = str(exc)
            if "snapshot" in msg or "outgoing traffic has been disabled" in msg:
                msg = f"model {settings.whisper_local_model} is not downloaded (set WHISPER_DOWNLOAD=true with network access, or bake it into the image)"
            _local_status.update(state="unavailable", detail=msg[:200])
            log.warning("Local Whisper unavailable: %s", exc)
            return None
        return _local_model


def transcribe_local(pcm: np.ndarray) -> Transcript | None:
    if pcm.size == 0:
        return None
    model = _load_local()
    if model is None:
        return None
    start = time.perf_counter()
    segments, _info = model.transcribe(pcm, language="en", word_timestamps=True, vad_filter=False, beam_size=1)
    words = []
    for seg in segments:
        for w in seg.words or []:
            token = w.word.strip()
            if token:
                words.append({"w": token, "start": round(float(w.start), 2), "end": round(float(w.end), 2),
                              "p": round(float(w.probability), 3)})
    return Transcript(words, "faster-whisper", f"faster-whisper {settings.whisper_local_model}", True,
                      int((time.perf_counter() - start) * 1000))


# ----- hosted Whisper ---------------------------------------------------------

def transcribe_hosted(pcm: np.ndarray) -> Transcript | None:
    if not llm.whisper_available or pcm.size == 0:
        return None
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(to_wav_bytes(pcm))
        path = tmp.name
    try:
        data, meta = llm.transcribe_words(path)
    finally:
        os.unlink(path)
    if not data:
        return None
    words = [{"w": str(w.get("word", "")).strip(), "start": round(float(w.get("start", 0)), 2),
              "end": round(float(w.get("end", 0)), 2), "p": None}
             for w in data.get("words") or [] if str(w.get("word", "")).strip()]
    if not words and data.get("text"):
        return transcript_from_segments([{"text": data["text"], "t0": 0, "t1": len(pcm) / SR}], meta.provider)
    return Transcript(words, meta.provider, meta.model, True, meta.latency_ms)


# ----- browser fallback -------------------------------------------------------

_TOKEN = re.compile(r"\S+")


def transcript_from_segments(segments: list[dict], provider: str = "browser") -> Transcript:
    """Phrases from the Web Speech API arrive with arrival times; spread their words evenly."""
    words = []
    for seg in segments:
        tokens = _TOKEN.findall(seg.get("text") or "")
        if not tokens:
            continue
        t1 = float(seg.get("t1") or 0)
        raw_t0 = seg.get("t0")
        t0 = float(raw_t0) if raw_t0 is not None else max(0.0, t1 - len(tokens) / 2.4)
        if t1 <= t0:
            t1 = t0 + len(tokens) / 2.4
        step = (t1 - t0) / len(tokens)
        conf = seg.get("confidence")
        for i, tok in enumerate(tokens):
            words.append({"w": tok, "start": round(t0 + i * step, 2), "end": round(t0 + (i + 1) * step, 2),
                          "p": round(float(conf), 3) if conf else None})
    return Transcript(words, provider, "web-speech-api" if provider == "browser" else provider, False)


def transcribe(pcm: np.ndarray, browser_segments: list[dict]) -> Transcript:
    if browser_segments and all(sg.get("source") == "typed" for sg in browser_segments):
        typed = transcript_from_segments(browser_segments, "typed")
        typed.model = "typed by candidate"
        return typed
    tried: list[str] = []
    for name in [s.strip() for s in settings.stt_order.split(",") if s.strip()]:
        t: Transcript | None
        try:
            if name == "local":
                t = transcribe_local(pcm)
            elif name == "hosted":
                t = transcribe_hosted(pcm)
            elif name == "browser":
                t = transcript_from_segments(browser_segments)
            else:
                continue
        except Exception as exc:
            log.warning("STT provider %s failed: %s", name, exc)
            t = None
        if t is not None and (t.words or name == "browser"):
            t.fallback_from = tried
            return t
        tried.append(name)
    final = transcript_from_segments(browser_segments)
    final.fallback_from = tried
    return final
