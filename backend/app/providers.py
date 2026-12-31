"""Modular AI providers. Every provider reports availability so callers degrade gracefully."""
import json, re, logging
import httpx
from .config import settings

log = logging.getLogger("smarthire.providers")


class LLM:
    name = "none"
    def available(self) -> bool: return False
    def generate(self, prompt: str, system: str = "", json_mode: bool = False, num_predict: int = 450) -> str | None: return None


class OllamaLLM(LLM):
    name = "ollama"

    def available(self) -> bool:
        try:
            r = httpx.get(f"{settings.ollama_url}/api/tags", timeout=3)
            if r.status_code != 200:
                return False
            models = [m.get("name", "") for m in r.json().get("models", [])]
            target = settings.ollama_model.split(":")[0]
            return any(m == settings.ollama_model or m.startswith(f"{target}:") or m == target for m in models)
        except Exception:
            return False

    def generate(self, prompt: str, system: str = "", json_mode: bool = False, num_predict: int = 450) -> str | None:
        payload = {
            "model": settings.ollama_model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {"temperature": 0.25 if json_mode else 0.4, "num_predict": num_predict},
        }
        if json_mode:
            payload["format"] = "json"
        for attempt in range(2):
            try:
                r = httpx.post(
                    f"{settings.ollama_url}/api/generate",
                    timeout=settings.llm_timeout_seconds,
                    json=payload,
                )
                r.raise_for_status()
                return r.json().get("response")
            except httpx.ConnectError as e:
                log.warning("LLM connect error (attempt %d): %s", attempt + 1, e)
            except httpx.TimeoutException as e:
                log.warning("LLM timed out: %s", e)
                return None
            except Exception as e:
                log.warning("LLM call failed: %s", e)
                return None
        return None


class OpenAICompatLLM(LLM):
    name = "openai_compat"

    def available(self) -> bool:
        return bool(settings.openai_compat_base_url and settings.openai_compat_api_key)

    def generate(self, prompt: str, system: str = "", json_mode: bool = False, num_predict: int = 450) -> str | None:
        if not self.available():
            return None
        base = settings.openai_compat_base_url.rstrip("/")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload: dict = {
            "model": settings.openai_compat_model,
            "messages": messages,
            "temperature": 0.25 if json_mode else 0.4,
            "max_tokens": num_predict,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = httpx.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_compat_api_key}"},
                json=payload,
                timeout=settings.llm_timeout_seconds,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            log.warning("OpenAI-compat LLM call failed: %s", e)
            return None


def get_llm() -> LLM:
    if settings.llm_provider == "ollama":
        return OllamaLLM()
    if settings.llm_provider == "openai_compat":
        return OpenAICompatLLM()
    return LLM()


def extract_json(text: str | None):
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", text.strip(), flags=re.I)
    m = re.search(r"(\{.*\}|\[.*\])", cleaned, re.S)
    try:
        return json.loads(m.group(1)) if m else None
    except json.JSONDecodeError:
        return None


_whisper = None
def stt_available() -> bool:
    if settings.stt_provider != "faster-whisper":
        return False
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def _decode_audio_16k(path: str):
    """Decode any audio file/chunk to 16kHz mono float32 PCM via ffmpeg (avoids PyAV 19 metadata_errors bug)."""
    import subprocess
    import numpy as np

    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-threads", "0", "-i", path, "-f", "s16le", "-ac", "1", "-acodec", "pcm_s16le", "-ar", "16000", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return None
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe_file(path: str) -> dict | None:
    """CPU-optimized transcription of an audio file/chunk via Faster-Whisper (int8)."""
    global _whisper
    if not stt_available():
        return None
    import math
    from faster_whisper import WhisperModel

    audio_input = _decode_audio_16k(path)
    if audio_input is None:
        audio_input = path
    elif len(audio_input) == 0:
        return {"text": "", "duration": 0.0, "speech_duration": 0.0, "pause_count": 0, "asr_confidence": None, "language": None}

    acoustic = {}
    if not isinstance(audio_input, str):
        import numpy as np
        rms = float(np.sqrt(np.mean(np.square(audio_input))))
        rms_db = round(20.0 * math.log10(max(rms, 1e-6)), 1)
        clip_ratio = round(float(np.mean(np.abs(audio_input) >= 0.98)), 4)
        acoustic = {"rms_db": rms_db, "clipping_ratio": clip_ratio}

    _whisper = _whisper or WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
    segs, info = _whisper.transcribe(audio_input, vad_filter=True, beam_size=1, word_timestamps=True)
    segs = list(segs)
    text = " ".join(s.text.strip() for s in segs if s.text.strip())
    conf = None
    pauses = 0
    speech_dur = 0.0
    timeline: list[dict] = []
    word_probs: list[float] = []
    word_details: list[dict] = []
    if segs:
        conf = max(0.0, min(1.0, sum(math.exp(s.avg_logprob) for s in segs) / len(segs)))
        for idx, s in enumerate(segs):
            dur = max(0.0, s.end - s.start)
            speech_dur += dur
            gap = round(max(0.0, s.start - segs[idx - 1].end), 2) if idx > 0 else 0.0
            if gap >= 0.8:
                pauses += 1
            timeline.append({
                "start": round(float(s.start), 2),
                "end": round(float(s.end), 2),
                "pause_before_s": gap,
                "text": s.text.strip(),
            })
            for w in getattr(s, "words", None) or []:
                if getattr(w, "probability", None) is not None:
                    wp = float(w.probability)
                    word_probs.append(wp)
                    if len(word_details) < 120:
                        word_details.append({
                            "word": getattr(w, "word", ""),
                            "start": round(float(getattr(w, "start", 0.0) or 0.0), 2),
                            "end": round(float(getattr(w, "end", 0.0) or 0.0), 2),
                            "probability": round(wp, 3),
                        })

    total_dur = float(info.duration or 0.0)
    if acoustic and total_dur > 0:
        acoustic["speech_ratio"] = round(min(1.0, speech_dur / total_dur), 3)
    word_count = len(text.split()) if text else 0
    articulation_wpm = round(word_count / (speech_dur / 60.0), 1) if speech_dur >= 2.0 and word_count else None
    return {
        "text": text,
        "duration": round(total_dur, 2),
        "speech_duration": round(speech_dur, 2),
        "pause_count": pauses,
        "asr_confidence": round(conf, 3) if conf is not None else None,
        "articulation_wpm": articulation_wpm,
        "word_prob_mean": round(sum(word_probs) / len(word_probs), 3) if word_probs else None,
        "word_details": word_details,
        "acoustic": acoustic,
        "segments": timeline[:50],
        "language": info.language,
    }


def grammar_issues(text: str) -> int | None:
    """Optional LanguageTool check; returns None when unavailable (never faked)."""
    try:
        import language_tool_python
        tool = language_tool_python.LanguageTool("en-US")
        return len(tool.check(text))
    except Exception:
        return None
