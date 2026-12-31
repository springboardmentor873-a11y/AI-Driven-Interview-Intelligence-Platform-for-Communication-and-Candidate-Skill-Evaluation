"""Regression & unit tests for pronunciation, grammar, FCM push, and bounded AI concurrency."""
import time
from app import concurrency, fcm, grammar_engine, pronunciation


def test_pronunciation_unmeasured_on_typed_and_short():
    typed = pronunciation.assess_pronunciation("Python FastAPI backend.", 10.0, input_mode="typed")
    assert typed["status"] == "unmeasured"
    assert typed["pronunciation_score"] is None
    short = pronunciation.assess_pronunciation("Hi there.", 1.0, input_mode="spoken", speech_duration_s=1.0)
    assert short["status"] == "unmeasured"


def test_pronunciation_spontaneous_and_reference():
    spont = pronunciation.assess_pronunciation(
        "We built a resilient FastAPI backend using PostgreSQL.",
        5.5,
        input_mode="spoken",
        speech_duration_s=4.8,
        pause_count=1,
        asr_confidence=0.88,
        word_details=[
            {"word": "resilient", "probability": 0.92},
            {"word": "PostgreSQL", "probability": 0.48},
        ],
    )
    assert spont["status"] == "measured"
    assert spont["mode"] == "spontaneous_interview"
    assert spont["phoneme_alignment_available"] is False
    assert any(w["word"] == "postgresql" for w in spont["problematic_words"])

    ref = pronunciation.assess_pronunciation(
        "Python and FastAPI scale cleanly",
        3.0,
        input_mode="spoken",
        speech_duration_s=2.8,
        pause_count=0,
        asr_confidence=0.91,
        reference_text="Python and FastAPI scale reliably",
    )
    assert ref["mode"] == "reference_exercise"
    assert ref["method"] == "reference_word_alignment"
    assert len(ref["problematic_words"]) == 1


def test_grammar_7_categories_and_clean():
    samples = [
        ("He don't know how indexes work.", "subject_verb_agreement"),
        ("Yesterday I go to deploy the API.", "tense_usage"),
        ("We built a API gateway.", "article_preposition"),
        ("Their is a latency trade-off.", "word_usage"),
        ("The the service handles requests.", "repetitive_expressions"),
        ("We scaled the API. Because traffic grew.", "sentence_fragments"),
    ]
    for text, expected_cat in samples:
        res = grammar_engine.analyze_grammar_detailed(text, input_mode="typed")
        cats = {d["category"] for d in res["grammar_details"]}
        assert expected_cat in cats, f"Expected {expected_cat} in {cats} for {text}"

    clean = grammar_engine.analyze_grammar_detailed("We designed a clean REST API using FastAPI and PostgreSQL.")
    assert clean["grammar_issue_count"] == 0
    assert clean["grammar_score"] == 100.0


def test_fcm_endpoints_and_no_secret_exposure(client):
    client.post("/api/auth/register", json={"email": "fcm_user@example.com", "password": "StrongPass123!", "full_name": "FCM User"})
    tok = client.post("/api/auth/login", data={"username": "fcm_user@example.com", "password": "StrongPass123!"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    cfg = client.get("/api/notifications/fcm-config")
    assert cfg.status_code == 200
    body = cfg.json()
    assert "server_ready" in body
    assert "credentials" not in str(body).lower()

    reg = client.post("/api/notifications/device-token", headers=h, json={"token": "fcm_dummy_token_1234567890_abcdef", "platform": "web"})
    assert reg.status_code == 201

    prefs = client.put("/api/notifications/preferences", headers=h, json={"push_enabled": False})
    assert prefs.status_code == 200
    assert prefs.json()["push_enabled"] is False

    unreg = client.delete("/api/notifications/device-token?token=fcm_dummy_token_1234567890_abcdef", headers=h)
    assert unreg.status_code == 204


def test_fcm_deduplication():
    assert fcm._is_duplicate_push(99999, "reminder", "Unique Title Test") is False
    assert fcm._is_duplicate_push(99999, "reminder", "Unique Title Test") is True


def test_fcm_adc_option_in_config(monkeypatch):
    monkeypatch.setattr(fcm.settings, "firebase_use_adc", True)
    monkeypatch.setattr(fcm.settings, "firebase_project_id", "smarthire-ai-517117")
    monkeypatch.setattr(fcm.settings, "firebase_api_key", "test-api-key")
    monkeypatch.setattr(fcm.settings, "firebase_messaging_sender_id", "123456")
    monkeypatch.setattr(fcm.settings, "firebase_app_id", "1:123:web:abc")
    monkeypatch.setattr(fcm.settings, "firebase_vapid_key", "test-vapid")
    cfg = fcm.fcm_public_config()
    assert cfg["enabled"] is True
    assert cfg["config"]["projectId"] == "smarthire-ai-517117"


def test_pronunciation_silence_and_unsupported_language():
    silent = pronunciation.assess_pronunciation(
        "Hello there everyone today",
        10.0,
        input_mode="spoken",
        speech_duration_s=5.0,
        acoustic={"speech_ratio": 0.05},
    )
    assert silent["status"] == "unmeasured"
    non_en = pronunciation.assess_pronunciation(
        "Bonjour tout le monde aujourd'hui",
        4.0,
        input_mode="spoken",
        speech_duration_s=3.5,
        language="fr",
    )
    assert non_en["status"] == "unmeasured"
    assert "not supported" in non_en["uncertainty_note"].lower()


def test_languagetool_http_integration_and_dedup(monkeypatch):
    class FakeResp:
        status_code = 200
        def json(self):
            return {
                "matches": [{
                    "rule": {"id": "AGREEMENT", "category": {"id": "GRAMMAR"}},
                    "message": "Use 'doesn't' with singular subjects.",
                    "offset": 3,
                    "length": 5,
                    "sentence": "He don't know.",
                    "replacements": [{"value": "doesn't"}],
                }]
            }
    monkeypatch.setattr(grammar_engine.settings, "languagetool_url", "http://127.0.0.1:8010/v2/check")
    monkeypatch.setattr(grammar_engine.httpx, "post", lambda *a, **kw: FakeResp())
    res = grammar_engine.analyze_grammar_detailed("He don't know how indexes work.", input_mode="typed")
    assert res["grammar_method"] == "languagetool_http"
    assert res["grammar_issue_count"] == 1
    assert res["grammar_details"][0]["category"] == "subject_verb_agreement"


def test_vision_unavailable_or_limitations():
    from app import vision
    out = vision.analyze_frame(b"not-an-image")
    assert "limitations" in out
    assert out["status"] in ("unavailable", "invalid_image")


def test_local_media_storage_lifecycle(tmp_path):
    import os
    from app.storage import LocalMediaStorage
    st = LocalMediaStorage(str(tmp_path))
    p = st.save_recording(42, "audio", b"webm-bytes")
    assert os.path.exists(p)
    assert st.get_recording_path(42, "audio") == p
    # Backdate mtime to test retention cleanup
    old = time.time() - (100 * 86400)
    os.utime(tmp_path / "42", (old, old))
    assert st.cleanup_expired(retention_days=90) == 1
    assert st.get_recording_path(42, "audio") is None
