"""Language-model and hosted-Whisper clients behind one interface with automatic fallback.

Chain: hosted (OpenAI, Anthropic or Groq, whichever has a key) > local Ollama > None.
Callers treat None as "use the deterministic rule engine", so a missing key never breaks a flow.
Every call reports which provider and model answered and how long it took, for the audit log.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from ..config import settings

log = logging.getLogger("smarthire.llm")


def _parse_json(text: str) -> Any:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None


_OPENAI_COMPATIBLE = {
    # provider: (key setting, base url setting, model setting)
    "openai": ("openai_api_key", "openai_base_url", "openai_model"),
    "groq": ("groq_api_key", "groq_base_url", "groq_model"),
}


@dataclass
class CallMeta:
    provider: str = "rules"
    model: str = "rule-engine"
    latency_ms: int = 0
    fallback_from: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"provider": self.provider, "model": self.model, "latency_ms": self.latency_ms,
                "fallback_from": self.fallback_from}


class LLMClient:
    # ----- provider selection -------------------------------------------------
    def hosted_provider(self) -> str | None:
        p = (settings.llm_provider or "auto").lower()
        configured = {
            "openai": bool(settings.openai_api_key),
            "anthropic": bool(settings.anthropic_api_key),
            "groq": bool(settings.groq_api_key),
        }
        if p in configured:
            return p if configured[p] else None
        if p in ("offline", "ollama", "rules"):
            return None
        for name in ("openai", "anthropic", "groq"):
            if configured[name]:
                return name
        return None

    def chain(self) -> list[str]:
        if (settings.llm_provider or "").lower() in ("offline", "rules"):
            return []
        out = []
        hosted = self.hosted_provider()
        if hosted:
            out.append(hosted)
        if settings.ollama_url:
            out.append("ollama")
        return out

    def provider(self) -> str:
        """The first provider that will be tried, or 'offline' when only rules are available."""
        c = self.chain()
        return c[0] if c else "offline"

    @property
    def available(self) -> bool:
        return bool(self.chain())

    def model_for(self, prov: str) -> str:
        if prov in _OPENAI_COMPATIBLE:
            return str(getattr(settings, _OPENAI_COMPATIBLE[prov][2]))
        return {"anthropic": settings.anthropic_model, "ollama": settings.ollama_model}.get(prov, "rule-engine")

    def model_name(self) -> str:
        return self.model_for(self.provider())

    # ----- hosted Whisper -----------------------------------------------------
    def _whisper(self) -> tuple[str, str, str, str] | None:
        """(provider, base_url, api_key, model): OpenAI Whisper API, else Groq Whisper."""
        if settings.openai_api_key:
            return "openai", settings.openai_base_url, settings.openai_api_key, settings.whisper_model
        if settings.groq_api_key:
            return "groq", settings.groq_base_url, settings.groq_api_key, settings.groq_whisper_model
        return None

    @property
    def whisper_available(self) -> bool:
        return self._whisper() is not None

    # ----- calls --------------------------------------------------------------
    def _openai_compatible(self, prov: str, system: str, user: str, max_tokens: int, temperature: float) -> str:
        key_attr, url_attr, model_attr = _OPENAI_COMPATIBLE[prov]
        body: dict[str, Any] = {
            "model": getattr(settings, model_attr),
            "messages": [{"role": "system", "content": system + "\nReturn only a JSON object."},
                         {"role": "user", "content": user}],
            "response_format": {"type": "json_object"},
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {getattr(settings, key_attr)}"}
        url = f"{getattr(settings, url_attr)}/chat/completions"
        r = httpx.post(url, headers=headers, json=body, timeout=settings.llm_timeout_sec)
        if r.status_code == 400 and "response_format" in r.text:
            body.pop("response_format")  # some models reject JSON mode; the parser copes
            r = httpx.post(url, headers=headers, json=body, timeout=settings.llm_timeout_sec)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""

    def _anthropic(self, system: str, user: str, max_tokens: int, temperature: float) -> str:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.anthropic_api_key or "", "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.anthropic_model, "max_tokens": max_tokens, "temperature": temperature,
                  "system": system + "\nRespond with one valid JSON object and nothing else.",
                  "messages": [{"role": "user", "content": user}]},
            timeout=settings.llm_timeout_sec,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))

    def _ollama(self, system: str, user: str, temperature: float) -> str:
        r = httpx.post(
            f"{(settings.ollama_url or '').rstrip('/')}/api/chat",
            json={"model": settings.ollama_model, "stream": False, "format": "json",
                  "options": {"temperature": temperature},
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            timeout=max(settings.llm_timeout_sec, 120),
        )
        r.raise_for_status()
        return r.json().get("message", {}).get("content", "")

    def complete_json_meta(self, system: str, user: str, max_tokens: int = 1500,
                           temperature: float = 0.4) -> tuple[dict | None, CallMeta]:
        meta = CallMeta()
        for prov in self.chain():
            start = time.perf_counter()
            try:
                if prov in _OPENAI_COMPATIBLE:
                    text = self._openai_compatible(prov, system, user, max_tokens, temperature)
                elif prov == "anthropic":
                    text = self._anthropic(system, user, max_tokens, temperature)
                else:
                    text = self._ollama(system, user, temperature)
                data = _parse_json(text)
                if not isinstance(data, dict):
                    raise ValueError("model did not return a JSON object")
                meta.provider, meta.model = prov, self.model_for(prov)
                meta.latency_ms = int((time.perf_counter() - start) * 1000)
                return data, meta
            except Exception as exc:  # network, quota, auth, bad output: try the next provider
                log.warning("LLM provider %s failed (%s); falling back", prov, str(exc)[:200])
                meta.fallback_from.append(prov)
        return None, meta

    def complete_json(self, system: str, user: str, max_tokens: int = 1500, temperature: float = 0.4) -> dict | None:
        return self.complete_json_meta(system, user, max_tokens, temperature)[0]

    def transcribe_words(self, audio_path: str) -> tuple[dict | None, CallMeta]:
        """Hosted Whisper with word timestamps (verbose_json). Returns the raw response."""
        meta = CallMeta(provider="none", model="none")
        cfg = self._whisper()
        if not cfg:
            return None, meta
        prov, base, key, model = cfg
        start = time.perf_counter()
        try:
            p = Path(audio_path)
            with p.open("rb") as fh:
                r = httpx.post(
                    f"{base}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {key}"},
                    data={"model": model, "language": "en", "response_format": "verbose_json",
                          "timestamp_granularities[]": "word"},
                    files={"file": (p.name, fh, "audio/wav")},
                    timeout=180,
                )
            r.raise_for_status()
            meta.provider, meta.model = f"{prov}-whisper", model
            meta.latency_ms = int((time.perf_counter() - start) * 1000)
            return r.json(), meta
        except Exception as exc:
            log.warning("Hosted Whisper failed (%s)", str(exc)[:200])
            meta.fallback_from.append(f"{prov}-whisper")
            return None, meta

    def transcribe(self, audio_path: str) -> str | None:
        data, _ = self.transcribe_words(audio_path)
        return (data or {}).get("text", "").strip() or None


llm = LLMClient()
