"""Authentication, sessions, account security, privacy rights and production guard (ledger A1-A5, L1, Q4)."""
import re

from app.services.text_utils import numbers_in
from tests.helpers import auth


def test_text_utils():
    assert 42.0 in numbers_in("the answer is forty two")
    assert 1000.0 in numbers_in("one thousand rupees")


def test_jwt_required_and_rbac(client, staff_tokens):
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth("not.a.token")).status_code == 401
    r = client.post("/api/auth/register", json={"email": "rbac@example.com", "password": "Secret123", "name": "Rb Ac", "consent": True})
    tok = r.json()["access_token"]
    assert client.get("/api/recruiter/candidates", headers=auth(tok)).status_code == 403
    assert client.get("/api/admin/users", headers=auth(tok)).status_code == 403
    assert client.get("/api/admin/users", headers=auth(staff_tokens["admin"])).status_code == 200


def test_google_oauth_verifies_id_token(client, monkeypatch):
    import httpx

    from app.config import settings

    monkeypatch.setattr(settings, "google_client_id", "cid.apps.googleusercontent.com")

    class R:
        status_code = 200

        @staticmethod
        def json():
            return {"aud": "cid.apps.googleusercontent.com", "email_verified": "true", "email": "g@example.com", "name": "G User"}

    monkeypatch.setattr(httpx, "get", lambda *a, **k: R())
    assert client.post("/api/auth/google", json={"credential": "x"}).status_code == 400  # consent needed for a new account
    r = client.post("/api/auth/google", json={"credential": "x", "consent": True})
    assert r.status_code == 200 and r.json()["user"]["auth_provider"] == "google"


def test_security_and_privacy(client, monkeypatch):
    sent = []
    monkeypatch.setattr("app.routers.auth.send_email", lambda to, subj, body: sent.append(body))
    r = client.post("/api/auth/register", json={"email": "sec@example.com", "password": "Secret123", "name": "Sec User", "consent": True})
    tok = r.json()["access_token"]
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "camera=(self)" in r.headers.get("permissions-policy", "")

    # weak password rejected
    assert client.post("/api/auth/register", json={"email": "w@example.com", "password": "abcdefgh", "name": "Weak", "consent": True}).status_code == 400

    # lockout after repeated failures
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "sec@example.com", "password": "Wrong1234"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "sec@example.com", "password": "Secret123"}).status_code == 423

    # password reset unlocks and signs out old sessions
    assert client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 200
    assert client.post("/api/auth/forgot-password", json={"email": "sec@example.com"}).status_code == 200
    token = re.search(r"token=([\w-]+)", sent[-1]).group(1)
    r = client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewSecret456"})
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=auth(tok)).status_code == 401, "old token must be revoked"
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "Another789x"}).status_code == 400
    tok = client.post("/api/auth/login", json={"email": "sec@example.com", "password": "NewSecret456"}).json()["access_token"]

    # export and erase
    exp = client.get("/api/auth/me/export", headers=auth(tok)).json()
    assert exp["account"]["email"] == "sec@example.com" and exp["account"]["consent_at"]
    assert client.request("DELETE", "/api/auth/me", headers=auth(tok), json={"password": "bad"}).status_code == 400
    assert client.request("DELETE", "/api/auth/me", headers=auth(tok), json={"password": "NewSecret456"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "sec@example.com", "password": "NewSecret456"}).status_code == 401

    # readiness
    assert client.get("/api/ready").json()["status"] == "ok"


def test_rate_limit(client, monkeypatch):
    from app import ratelimit
    from app.config import settings
    monkeypatch.setattr(settings, "rate_limit_auth", "3/60")
    ratelimit.reset()
    codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "Nope12345"}).status_code for _ in range(4)]
    assert codes[-1] == 429 and codes[0] == 401
    ratelimit.reset()


def test_production_guard():
    from app.config import Settings
    p = Settings(environment="production", database_url="sqlite:///x.db", jwt_secret="short").production_problems()
    assert any("SIGNING_PRIVATE_KEY" in x for x in p)
    assert any("JWT_SECRET" in x for x in p) and any("PostgreSQL" in x for x in p)
    ok = Settings(environment="production", signing_private_key="A" * 44, jwt_secret="x" * 40, admin_password="Strong-Pass-2026", seed_demo=False,
                  database_url="postgresql://u:p@h/db", storage_backend="s3").production_problems()
    assert ok == []


def test_session_cookie_is_httponly_and_writes_need_header(client):
    client.cookies.clear()
    r = client.post("/api/auth/register", json={"email": "cookie@example.com", "password": "Secret123", "name": "Co Okie", "consent": True})
    assert r.status_code == 200
    set_cookie = r.headers.get("set-cookie", "").lower()
    assert "sh_session=" in set_cookie and "httponly" in set_cookie and "samesite=lax" in set_cookie
    assert client.get("/api/auth/me").status_code == 200  # browsers read with the cookie alone
    # A cookie-authenticated write without the header is refused (cross-site forgery guard)
    assert client.post("/api/auth/logout-all").status_code == 403
    assert client.post("/api/auth/logout-all", headers={"X-Requested-With": "SmartHire"}).status_code == 200
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": "cookie@example.com", "password": "Secret123"})
    out = client.post("/api/auth/logout")
    assert out.status_code == 200 and "sh_session=" in out.headers.get("set-cookie", "")
    assert client.get("/api/auth/me").status_code == 401
