import json

import pytest
from django.core.cache import cache
from django.db.migrations.executor import MigrationExecutor

from apps.system import health

pytestmark = pytest.mark.django_db


def body(response):
    return json.loads(response.content)


def test_the_original_health_url_still_answers(client):
    response = client.get("/api/health/")
    assert response.status_code == 200 and body(response) == {"status": "ok"}


def test_live_says_the_process_is_up(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "2026.12.14-abc123")
    response = client.get("/api/health/live/")
    assert response.status_code == 200
    assert body(response) == {"status": "ok", "check": "live", "version": "2026.12.14-abc123"}
    assert response["Content-Type"] == "application/json" and response["Cache-Control"] == "no-store"


def test_ready_checks_the_database_migrations_and_cache(client):
    response = client.get("/api/health/ready/")
    assert response.status_code == 200
    data = body(response)
    assert data["status"] == "ok" and data["check"] == "ready" and data["checks"] == {"database": "ok", "migrations": "ok", "cache": "ok"}


def test_the_version_defaults_to_unknown(client, monkeypatch):
    monkeypatch.delenv("APP_VERSION", raising=False)
    assert body(client.get("/api/health/live/"))["version"] == "unknown"


@pytest.mark.parametrize("path", ["/api/health/live", "/api/health/ready"])
def test_the_slash_is_optional(client, path):
    assert client.get(path).status_code == 200


def test_head_requests_work_and_have_no_body(client):
    for path in ("/api/health/", "/api/health/live/", "/api/health/ready/"):
        response = client.head(path)
        assert response.status_code == 200 and response.content == b""


def test_no_sign_in_is_needed_and_other_methods_are_not_answered(client):
    assert client.get("/api/health/ready/").status_code == 200
    assert client.post("/api/health/ready/").status_code in (404, 405)   # only GET and HEAD are answered here


def test_a_load_balancer_using_the_servers_own_address_still_gets_an_answer(client):
    """ALLOWED_HOSTS would reject this Host header on every other URL, but a health check must still work."""
    assert client.get("/api/health/ready/", HTTP_HOST="10.0.4.17").status_code == 200
    assert client.get("/api/health/live/", HTTP_HOST="10.0.4.17").status_code == 200
    assert client.get("/api/auth/me/", HTTP_HOST="evil.example.com").status_code == 400   # everything else is still protected


def test_ready_says_unavailable_while_a_migration_is_waiting(client, monkeypatch):
    monkeypatch.setattr(MigrationExecutor, "migration_plan", lambda self, targets, clean_start=False: [("app", False)])
    response = client.get("/api/health/ready/")
    assert response.status_code == 503
    data = body(response)
    assert data["status"] == "unavailable" and data["checks"] == {"database": "ok", "migrations": "failed", "cache": "ok"}
    assert client.get("/api/health/live/").status_code == 200    # still alive: it just should not get traffic yet


def test_ready_says_unavailable_when_the_database_is_down_and_skips_the_rest(client, monkeypatch):
    monkeypatch.setitem(health.CHECKS, "database", lambda: (_ for _ in ()).throw(RuntimeError("connection refused to db.internal:5432")))
    response = client.get("/api/health/ready/")
    assert response.status_code == 503
    assert body(response)["checks"] == {"database": "failed", "migrations": "skipped", "cache": "skipped"}
    assert client.get("/api/health/live/").status_code == 200


def test_ready_says_unavailable_when_the_cache_does_not_work(client, monkeypatch):
    monkeypatch.setattr(cache, "get", lambda *a, **k: None)
    response = client.get("/api/health/ready/")
    assert response.status_code == 503 and body(response)["checks"]["cache"] == "failed" and body(response)["checks"]["database"] == "ok"


def test_failure_details_never_leave_the_server(client, monkeypatch):
    monkeypatch.setitem(health.CHECKS, "database", lambda: (_ for _ in ()).throw(RuntimeError("password authentication failed for user smarthire at db.internal")))
    text = client.get("/api/health/ready/").content.decode()
    assert "password" not in text and "db.internal" not in text and "smarthire" not in text


def test_the_checks_are_cheap(client, django_assert_max_num_queries):
    with django_assert_max_num_queries(4):
        assert client.get("/api/health/ready/").status_code == 200
    with django_assert_max_num_queries(0):
        assert client.get("/api/health/live/").status_code == 200
