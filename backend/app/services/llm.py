"""Thin OpenAI wrapper. Returns None whenever the LLM isn't available or fails,
so callers can always fall back to the rule-based engine."""
import json
import httpx
from ..config import settings


def llm_enabled() -> bool:
    return bool(settings.OPENAI_API_KEY)


def chat_json(system: str, user: str, timeout: int = 40) -> dict | None:
    if not llm_enabled():
        return None
    try:
        r = httpx.post(
            "https://api.openai.com/v1/chat/completions", timeout=timeout,
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": settings.OPENAI_MODEL, "temperature": 0.4,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": system},
                               {"role": "user", "content": user}]})
        r.raise_for_status()
        data = json.loads(r.json()["choices"][0]["message"]["content"])
        return data if isinstance(data, dict) else None
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return None
