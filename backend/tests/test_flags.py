"""Every beyond-spec feature can be switched off, and switching it off removes it on the server."""
import pytest

from app.config import settings
from tests.helpers import auth


@pytest.fixture
def flag(monkeypatch):
    def set_flag(name: str, value: bool):
        monkeypatch.setattr(settings, f"feature_{name}", value)
    return set_flag


@pytest.mark.parametrize("name,method,path,body", [
    ("calibration", "get", "/api/recruiter/calibration", None),
    ("jd_bank", "post", "/api/recruiter/question-banks", {"title": "Data engineer", "jd_text": "Python SQL Airflow pipelines " * 5}),
    ("live_status", "get", "/api/jobs/1/events", None),
])
def test_flag_off_disables_endpoint(client, staff_tokens, flag, name, method, path, body):
    tok = staff_tokens["recruiter"]
    flag(name, False)
    r = getattr(client, method)(path, headers=auth(tok), **({"json": body} if body else {}))
    assert r.status_code == 404, (name, r.status_code, r.text)


def test_flags_are_published_to_the_client(client, flag):
    flag("calibration", False)
    flags = client.get("/api/auth/config").json()["flags"]
    assert flags["calibration"] is False
    assert set(flags) >= {"preflight", "resumable_upload", "followups", "replay", "retry_diff", "jd_bank",
                          "calibration", "overrides", "share_links", "command_palette", "live_status", "deepface"}
