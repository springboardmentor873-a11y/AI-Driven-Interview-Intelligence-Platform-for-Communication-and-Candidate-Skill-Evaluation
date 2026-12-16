"""Which implementation of each external dependency is live. Drives the demo-mode banner and admin page."""
from __future__ import annotations

import threading

from .config import settings
from .pipeline import stt, vad
from .services.llm import llm


def warm_up() -> None:
    """Load the local Whisper and VAD models in the background so the first answer is not slow."""
    def run() -> None:
        vad._load()
        if "local" in settings.stt_order:
            stt._load_local()

    threading.Thread(target=run, name="model-warmup", daemon=True).start()


def status() -> dict:
    chain = llm.chain()
    local = stt.local_status()
    stt_chain = [s.strip() for s in settings.stt_order.split(",") if s.strip()]
    if "local" in stt_chain and local["state"] == "ready":
        stt_active = f"faster-whisper {settings.whisper_local_model} (local)"
    elif "hosted" in stt_chain and llm.whisper_available:
        stt_active = "hosted Whisper API"
    elif "local" in stt_chain and local["state"] == "not_loaded":
        stt_active = "local Whisper (loading)"
    else:
        stt_active = "browser speech recognition"
    vad_state = vad.status()
    mocked = []
    if not chain:
        mocked.append("Scoring and feedback use the built-in rule engine because no language model is configured "
                      "(set GROQ_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY or OLLAMA_URL).")
    if stt_active == "browser speech recognition":
        mocked.append("Transcripts come from the browser's speech recognition and word timings are estimated, because "
                      "no local Whisper model is available and no hosted Whisper key is set.")
    if vad_state["state"] == "unavailable":
        mocked.append("Pauses are detected with a simple loudness threshold because Silero VAD is not installed.")
    if not settings.smtp_host:
        mocked.append("Emails are written to the server log instead of being sent (SMTP is not configured).")
    return {
        "demo_mode": bool(mocked),
        "mocked": mocked,
        "llm": {"chain": chain + ["rules"], "active": chain[0] if chain else "rules",
                "model": llm.model_for(chain[0]) if chain else "rule-engine"},
        "stt": {"order": stt_chain, "active": stt_active, "local": local, "hosted": llm.whisper_available},
        "vad": {"active": "silero-vad" if vad_state["state"] == "ready" else ("energy threshold" if vad_state["state"] == "unavailable" else "silero-vad (loading)"),
                **vad_state},
        "prosody": {"active": "praat-parselmouth"},
        "vision": {"active": "MediaPipe Face Landmarker in the browser",
                   "deepface": "enabled" if settings.feature_deepface else "off"},
        "email": "smtp" if settings.smtp_host else "log",
    }
