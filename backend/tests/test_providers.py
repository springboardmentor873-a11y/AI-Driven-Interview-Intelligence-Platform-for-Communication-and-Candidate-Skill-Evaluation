"""Provider interfaces and fallbacks (ledger P1-P5, K4, K5, I3)."""
import json
import sys
import types
from types import SimpleNamespace

import httpx
import numpy as np

from app.config import settings
from app.pipeline import audio, prosody, stt, vad
from app.pipeline.evidence import TextIndex
from app.services.llm import llm


class Resp:
    def __init__(self, status, payload):
        self.status_code, self._p, self.text = status, payload, json.dumps(payload)

    def json(self):
        return self._p

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=None, response=None)


def _keys(monkeypatch, **vals):
    for k in ("openai_api_key", "anthropic_api_key", "groq_api_key", "ollama_url"):
        monkeypatch.setattr(settings, k, vals.get(k))
    monkeypatch.setattr(settings, "llm_provider", vals.get("llm_provider", "auto"))


# ----- LLM chain: hosted > Ollama > rules ---------------------------------------------------

def test_chain_order(monkeypatch):
    _keys(monkeypatch, groq_api_key="gsk", ollama_url="http://ollama:11434")
    assert llm.chain() == ["groq", "ollama"]
    _keys(monkeypatch, ollama_url="http://ollama:11434")
    assert llm.chain() == ["ollama"]
    _keys(monkeypatch)
    assert llm.chain() == [] and llm.provider() == "offline"


def test_hosted_failure_falls_back_to_ollama_and_logs_meta(monkeypatch):
    _keys(monkeypatch, groq_api_key="gsk", ollama_url="http://ollama:11434")

    def fake_post(url, **kw):
        if "groq" in url:
            raise httpx.ConnectTimeout("down")
        assert url.endswith("/api/chat") and kw["json"]["format"] == "json"
        return Resp(200, {"message": {"content": "{\"ok\": true}"}})

    monkeypatch.setattr(httpx, "post", fake_post)
    data, meta = llm.complete_json_meta("s", "u")
    assert data == {"ok": True} and meta.provider == "ollama" and meta.fallback_from == ["groq"]
    assert meta.model == settings.ollama_model and meta.latency_ms >= 0


def test_all_providers_failing_returns_none(monkeypatch):
    _keys(monkeypatch, groq_api_key="gsk")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectTimeout("x")))
    data, meta = llm.complete_json_meta("s", "u")
    assert data is None and meta.provider == "rules"


def test_json_mode_rejection_is_retried_without_it(monkeypatch):
    _keys(monkeypatch, groq_api_key="gsk")
    calls = []

    def fake_post(url, **kw):
        calls.append(kw["json"])
        if len(calls) == 1:
            return Resp(400, {"error": {"message": "response_format is not supported"}})
        return Resp(200, {"choices": [{"message": {"content": "```json\n{\"ok\": 1}\n```"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    assert llm.complete_json("s", "u") == {"ok": 1} and "response_format" not in calls[1]


# ----- Speech to text: local faster-whisper > hosted > browser ----------------------------------

def test_stt_falls_back_to_browser_without_models(monkeypatch):
    _keys(monkeypatch)
    monkeypatch.setattr(stt, "transcribe_local", lambda pcm: None)
    t = stt.transcribe(np.zeros(16000, dtype=np.float32), [{"text": "hello world", "t0": 0, "t1": 1}])
    assert t.provider == "browser" and t.fallback_from == ["local", "hosted"] and not t.word_level


def test_local_faster_whisper_gives_word_timestamps(monkeypatch):
    W = SimpleNamespace
    seg = W(words=[W(word=" Hello", start=0.1, end=0.4, probability=0.95), W(word=" there", start=0.45, end=0.8, probability=0.9)])

    class FakeModel:
        def transcribe(self, pcm, **kw):
            assert kw["word_timestamps"] is True
            return iter([seg]), None

    monkeypatch.setattr(stt, "_load_local", lambda: FakeModel())
    t = stt.transcribe(np.ones(16000, dtype=np.float32) * 0.01, [])
    assert t.provider == "faster-whisper" and t.word_level
    assert t.words == [{"w": "Hello", "start": 0.1, "end": 0.4, "p": 0.95}, {"w": "there", "start": 0.45, "end": 0.8, "p": 0.9}]


def test_hosted_whisper_verbose_json(monkeypatch):
    _keys(monkeypatch, groq_api_key="gsk")
    monkeypatch.setattr(stt, "transcribe_local", lambda pcm: None)

    def fake_post(url, **kw):
        assert url.endswith("/audio/transcriptions") and kw["data"]["response_format"] == "verbose_json"
        assert kw["data"]["timestamp_granularities[]"] == "word"
        return Resp(200, {"text": "hi there", "words": [{"word": "hi", "start": 0.0, "end": 0.3}, {"word": "there", "start": 0.3, "end": 0.7}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    t = stt.transcribe(np.ones(16000, dtype=np.float32) * 0.01, [])
    assert t.provider == "groq-whisper" and t.word_level and [w["w"] for w in t.words] == ["hi", "there"]


def test_typed_answers_are_labelled():
    t = stt.transcribe(np.zeros(0, dtype=np.float32), [{"text": "typed reply", "t0": 0, "t1": 2, "source": "typed"}])
    assert t.provider == "typed"


# ----- VAD and prosody --------------------------------------------------------------------

def _tone(seconds=3.0, on=(0.5, 1.5), freq=180.0):
    sr = audio.SR
    t = np.arange(int(sr * seconds)) / sr
    x = np.zeros_like(t, dtype=np.float32)
    a, b = int(on[0] * sr), int(on[1] * sr)
    x[a:b] = 0.3 * np.sin(2 * np.pi * freq * t[a:b])
    return x


def test_silero_vad_runs_and_ignores_pure_tone():
    r = vad.detect(_tone())
    assert r["provider"] == "silero-vad" and vad.status()["state"] == "ready"
    assert r["segments"] == []  # a sine wave is not speech


def test_energy_vad_fallback_finds_the_loud_part(monkeypatch):
    monkeypatch.setattr(vad, "speech_probabilities", lambda pcm: None)
    r = vad.detect(_tone())
    assert r["provider"] == "energy-vad" and len(r["segments"]) == 1
    s0, s1 = r["segments"][0]
    assert 0.4 <= s0 <= 0.6 and 1.4 <= s1 <= 1.6


def test_prosody_on_a_steady_tone_shows_no_pitch_variation():
    r = prosody.analyse(_tone(on=(0.2, 2.8)))
    assert r["provider"] == "praat-parselmouth" and r["pitch_variation_semitones"] == 0.0


def test_audio_segments_from_two_recorder_runs_are_joined():
    from tests.helpers import make_webm

    pcm = audio.assemble([make_webm(1.0), make_webm(1.5)])
    assert abs(len(pcm) / audio.SR - 2.5) < 0.1
    assert len(audio.waveform_peaks(pcm, 50)) == 50


# ----- LLM judge: evidence validation and consistency ---------------------------------------------

def _q():
    return SimpleNamespace(category="technical", difficulty="medium", text="How do you cache?", ideal_answer="",
                           expected_keywords=["cache|caching", "ttl"])


def _comps():
    return [SimpleNamespace(key="technical_accuracy", name="Technical accuracy", description="d", anchors={str(i): f"a{i}" for i in range(1, 6)})]


def _ix():
    return TextIndex([{"w": w, "start": i * 0.4, "end": i * 0.4 + 0.35, "p": 0.9} for i, w in
                      enumerate("I would add caching with a short ttl so stale data expires quickly and then measure the hit rate".split())])


def test_judge_disagreeing_runs_are_low_confidence(monkeypatch):
    from app.pipeline import judge as jmod

    _keys(monkeypatch, groq_api_key="gsk")
    levels = iter([2, 5])

    def fake(system, user, max_tokens=1500, temperature=0.4):
        assert "accent" in system and temperature == settings.llm_judge_temperature
        return ({"competencies": [{"key": "technical_accuracy", "level": next(levels), "quotes": ["add caching with a short ttl"], "rationale": "r"}]},
                SimpleNamespace(as_dict=lambda: {"provider": "groq", "model": "m", "latency_ms": 5}))

    monkeypatch.setattr(jmod.llm, "complete_json_meta", fake)
    r = jmod.judge(_q(), _ix(), {}, None, _comps())
    assert r["method"] == "llm" and r["runs"] == 2 and r["low_confidence"] is True
    assert r["competencies"]["technical_accuracy"]["status"] == "low_confidence"
    assert r["competencies"]["technical_accuracy"]["evidence"][0]["quote"].startswith("add caching")


def test_judge_marks_invented_quotes_unverified_and_never_counts_them(monkeypatch):
    from app.pipeline import judge as jmod

    _keys(monkeypatch, groq_api_key="gsk")
    monkeypatch.setattr(jmod.llm, "complete_json_meta", lambda *a, **k: (
        {"competencies": [{"key": "technical_accuracy", "level": 5, "quotes": ["I designed a global CDN from scratch"], "rationale": "r"}]},
        SimpleNamespace(as_dict=lambda: {"provider": "groq", "model": "m", "latency_ms": 5})))
    r = jmod.judge(_q(), _ix(), {}, None, _comps())
    c = r["competencies"]["technical_accuracy"]
    assert c["level"] is None and c["status"] == "unverified"
    assert c["claimed_level"] == 5 and c["unmatched_quotes"] == ["I designed a global CDN from scratch"]
    from app.pipeline.scoring import category_score, judged_parameter
    p = judged_parameter(c, None)
    assert p["status"] == "unverified" and p["score"] is None and p["claimed_level"] == 5
    # an unverified claim of level 5 must not lift the category
    assert category_score({"a": {"score": 50}, "b": {"score": 50}, "c": p}) == 50


def test_rules_judge_is_used_without_a_model(monkeypatch):
    from app.pipeline import judge as jmod

    _keys(monkeypatch)
    r = jmod.judge(_q(), _ix(), {}, None, _comps())
    assert r["method"] == "rules" and r["competencies"]["technical_accuracy"]["evidence"]


# ----- DeepFace (optional, informational only) -------------------------------------------------

def test_deepface_provider_summarises_expressions(monkeypatch):
    from app.pipeline import vision

    fake = types.ModuleType("deepface")
    fake.DeepFace = SimpleNamespace(analyze=lambda f, **kw: [{"dominant_emotion": "neutral" if f % 2 else "happy"}])
    monkeypatch.setitem(sys.modules, "deepface", fake)
    r = vision.analyse_frames([1, 2, 3, 4, 5])
    assert r["frames_analysed"] == 5 and r["dominant_expressions"] == {"neutral": 3, "happy": 2}
    assert "never used in any score" in r["note"]


def test_provider_status_reports_what_is_mocked(monkeypatch):
    from app import providers

    _keys(monkeypatch)
    monkeypatch.setattr(settings, "smtp_host", None)
    st = providers.status()
    assert st["demo_mode"] and st["llm"]["active"] == "rules"
    assert any("rule engine" in m for m in st["mocked"]) and any("Emails" in m for m in st["mocked"])
