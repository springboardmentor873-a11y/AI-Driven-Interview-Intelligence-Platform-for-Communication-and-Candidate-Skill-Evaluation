"""Isolated tests for Supabase PostgreSQL TLS config and private Supabase Storage backend."""

import io
import json
import ssl
import uuid

import httpx
import pytest
from pydantic import ValidationError
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.candidate import storage_service
from app.candidate.storage_service import StorageError, SupabaseResumeStorage
from app.core.config import Settings
from app.db.session import prepare_asyncpg_engine_config
from tests.auth.helpers import (
    bearer,
    mock_google_jwks_client,
    sign_google_id_token,
    user_with_token,
)


def _sample_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def _make_settings(**overrides) -> Settings:
    overrides.setdefault("database_url", "postgresql+asyncpg://user:pass@localhost:5433/db")
    overrides.setdefault("jwt_secret_key", "test-only-secret-key-that-is-at-least-32-characters")
    return Settings(_env_file=None, **overrides)


def test_prepare_asyncpg_config_for_supabase_session_pooler_and_local_docker():
    supa_url = (
        "postgresql+asyncpg://postgres.projref:UrlSafePass@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
        "?sslmode=require"
    )
    clean_url, connect_args = prepare_asyncpg_engine_config(supa_url, db_ssl_mode="auto")
    assert "sslmode" not in clean_url
    assert isinstance(connect_args.get("ssl"), ssl.SSLContext)
    assert "statement_cache_size" not in connect_args

    # Transaction pooler (6543) automatically disables statement cache for PgBouncer compatibility
    _, tx_args = prepare_asyncpg_engine_config(
        "postgresql+asyncpg://postgres.projref:UrlSafePass@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
        db_ssl_mode="auto",
    )
    assert tx_args["statement_cache_size"] == 0
    assert isinstance(tx_args.get("ssl"), ssl.SSLContext)

    # Local Docker remains non-TLS cleanly
    local_clean, local_args = prepare_asyncpg_engine_config(
        "postgresql+asyncpg://smarthire:pass@localhost:5433/smarthire", db_ssl_mode="auto"
    )
    assert local_clean == "postgresql+asyncpg://smarthire:pass@localhost:5433/smarthire"
    assert "ssl" not in local_args


def test_supabase_storage_settings_validation_and_secret_masking():
    with pytest.raises(ValidationError):
        _make_settings(
            storage_backend="supabase", supabase_url="", supabase_secret_key="sb_secret_abc"
        )

    with pytest.raises(ValidationError):
        _make_settings(
            storage_backend="supabase",
            supabase_url="https://example.supabase.co",
            supabase_secret_key="",
        )

    s = _make_settings(
        storage_backend="supabase",
        supabase_url="https://example.supabase.co/",
        supabase_secret_key="sb_secret_super_hidden_value",
        supabase_storage_bucket="resumes",
    )
    assert s.supabase_url == "https://example.supabase.co"
    assert "sb_secret_super_hidden_value" not in repr(s)
    assert "sb_secret_super_hidden_value" not in str(s)


async def test_supabase_storage_uses_apikey_only_and_handles_crud(monkeypatch):
    stored: dict[str, bytes] = {}
    calls: list[tuple[str, str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url), dict(request.headers)))
        # Ensure PostgREST Data API (/rest/v1) is never touched
        assert "/rest/v1" not in request.url.path
        assert request.headers.get("apikey") == "sb_secret_test_key"
        # Modern sb_secret_* keys must NEVER be placed in Authorization Bearer
        assert "authorization" not in {k.lower() for k in request.headers}

        if request.method == "POST" and "/storage/v1/object/resumes/" in request.url.path:
            key = request.url.path.split("/storage/v1/object/resumes/", 1)[1]
            stored[key] = request.content
            return httpx.Response(200, json={"Key": f"resumes/{key}"})
        if (
            request.method == "GET"
            and "/storage/v1/object/authenticated/resumes/" in request.url.path
        ):
            key = request.url.path.split("/storage/v1/object/authenticated/resumes/", 1)[1]
            if key not in stored:
                return httpx.Response(404, json={"error": "not_found"})
            return httpx.Response(200, content=stored[key])
        if request.method == "DELETE" and request.url.path == "/storage/v1/object/resumes":
            body = json.loads(request.content.decode())
            for prefix in body.get("prefixes", []):
                stored.pop(prefix, None)
            return httpx.Response(200, json=[])
        return httpx.Response(400)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    monkeypatch.setattr(storage_service.httpx, "AsyncClient", mock_client)

    backend = SupabaseResumeStorage(
        supabase_url="https://mockproj.supabase.co",
        secret_key="sb_secret_test_key",
        bucket="resumes",
    )
    uid = uuid.uuid4()
    rid = uuid.uuid4()
    locator = await backend.save_file(
        user_id=uid,
        resume_id=rid,
        ext=".pdf",
        file_bytes=b"%PDF-1.4 payload",
        content_type="application/pdf",
    )
    assert locator == f"supabase://resumes/{uid}/{rid}.pdf"

    downloaded = await backend.download_file(locator)
    assert downloaded == b"%PDF-1.4 payload"

    await backend.delete_file(locator, strict=True)
    with pytest.raises(FileNotFoundError):
        await backend.download_file(locator)


async def test_resume_upload_download_replace_delete_and_recruiter_auth_with_cloud_storage(
    client, session, monkeypatch
):
    cloud_objects: dict[str, bytes] = {}

    class FakeCloudStorage:
        async def save_file(self, *, user_id, resume_id, ext, file_bytes, content_type):
            loc = f"supabase://resumes/{user_id}/{resume_id}{ext}"
            cloud_objects[loc] = file_bytes
            return loc

        async def download_file(self, storage_path: str) -> bytes:
            if storage_path not in cloud_objects:
                raise FileNotFoundError("Resume file not found on storage")
            return cloud_objects[storage_path]

        async def delete_file(self, storage_path: str | None, *, strict: bool = False) -> None:
            if storage_path:
                cloud_objects.pop(storage_path, None)

    monkeypatch.setattr(
        storage_service, "get_storage_backend", lambda _settings: FakeCloudStorage()
    )

    cand, cand_token = await user_with_token(
        client, session, ("candidate",), "c_cloud@example.com"
    )
    _other, other_token = await user_with_token(
        client, session, ("candidate",), "o_cloud@example.com"
    )
    _rec, rec_token = await user_with_token(
        client, session, ("recruiter",), "r_cloud@example.com"
    )

    pdf1 = _sample_pdf("Fictional Candidate Alice | Python FastAPI PostgreSQL | Experience 2 years")
    up = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(cand_token),
        files={"file": ("alice_v1.pdf", pdf1, "application/pdf")},
    )
    assert up.status_code == 201, up.text
    rid = up.json()["id"]
    loc1 = up.json()["storage_path"]
    assert loc1.startswith("supabase://resumes/")
    assert loc1 in cloud_objects

    # Owner, cross-candidate 404, recruiter 200, candidate-on-recruiter-route 403
    dl_ok = await client.get(f"/api/v1/candidate/resumes/{rid}/file", headers=bearer(cand_token))
    assert dl_ok.status_code == 200
    assert dl_ok.content == pdf1

    dl_cross = await client.get(
        f"/api/v1/candidate/resumes/{rid}/file", headers=bearer(other_token)
    )
    assert dl_cross.status_code == 404

    dl_rec = await client.get(
        f"/api/v1/recruiter/candidates/{cand.id}/resumes/{rid}/file",
        headers=bearer(rec_token),
    )
    assert dl_rec.status_code == 200
    assert dl_rec.content == pdf1

    dl_rec_forbidden = await client.get(
        f"/api/v1/recruiter/candidates/{cand.id}/resumes/{rid}/file",
        headers=bearer(other_token),
    )
    assert dl_rec_forbidden.status_code == 403

    # Atomic replace updates DB metadata & removes old object from cloud storage
    pdf2 = _sample_pdf(
        "Fictional Candidate Alice V2 | Docker Kubernetes React | Updated Experience"
    )
    rep = await client.put(
        f"/api/v1/candidate/resumes/{rid}/file",
        headers=bearer(cand_token),
        files={"file": ("alice_v2.pdf", pdf2, "application/pdf")},
    )
    assert rep.status_code == 200, rep.text
    loc2 = rep.json()["storage_path"]
    assert rep.json()["id"] == rid
    assert rep.json()["filename"] == "alice_v2.pdf"
    assert loc2 != loc1
    assert loc1 not in cloud_objects
    assert loc2 in cloud_objects

    dl_v2 = await client.get(f"/api/v1/candidate/resumes/{rid}/file", headers=bearer(cand_token))
    assert dl_v2.content == pdf2

    # Delete removes both cloud object and DB row
    d_res = await client.delete(f"/api/v1/candidate/resumes/{rid}", headers=bearer(cand_token))
    assert d_res.status_code == 204
    assert loc2 not in cloud_objects


async def test_storage_failure_preserves_db_consistency(client, session, monkeypatch):
    class FailingUploadStorage:
        async def save_file(self, **kwargs):
            raise StorageError("Unable to store uploaded resume document.")

    monkeypatch.setattr(storage_service, "get_storage_backend", lambda _s: FailingUploadStorage())
    _cand, token = await user_with_token(client, session, ("candidate",), "fail_up@example.com")

    up = await client.post(
        "/api/v1/candidate/resumes/upload",
        headers=bearer(token),
        files={
            "file": (
                "fail.pdf",
                _sample_pdf("Fictional Resume Content Text >= 50 chars"),
                "application/pdf",
            )
        },
    )
    assert up.status_code == 503
    # No orphaned DB row left behind
    lst = await client.get("/api/v1/candidate/resumes", headers=bearer(token))
    assert lst.status_code == 200
    assert lst.json() == []


async def test_public_config_hides_secrets_and_demo_allowlist_restricts_signups(
    client, session, monkeypatch
):
    from app.core.config import get_settings

    try:
        # Unconfigured Google OAuth -> hidden safely in runtime config
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
        get_settings.cache_clear()
        pub = await client.get("/api/v1/config/public")
        assert pub.status_code == 200
        body = pub.json()
        assert "jwt_secret_key" not in str(body).lower()
        assert "supabase_secret_key" not in str(body).lower()
        assert body["google_auth_enabled"] is False
        assert body["google_client_id"] is None

        # Enable Google OAuth + demo allowlist via monkeypatched env and clear settings cache
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "demo-client.apps.googleusercontent.com")
        monkeypatch.setenv("DEMO_MODE", "true")
        monkeypatch.setenv("DEMO_ALLOWED_EMAILS", "reviewer@example.com,@smarthire-demo.com")
        get_settings.cache_clear()

        pub2 = await client.get("/api/v1/config/public")
        assert pub2.status_code == 200
        assert pub2.json()["google_auth_enabled"] is True
        assert pub2.json()["google_client_id"] == "demo-client.apps.googleusercontent.com"
        assert pub2.json()["demo_mode"] is True
        assert pub2.json()["registration_restricted"] is True

        # Unauthorized email blocked with 403
        denied = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "stranger@gmail.com",
                "password": "StrongPassword123!",
                "full_name": "Unauthorized User",
            },
        )
        assert denied.status_code == 403

        # Allowed domain email succeeds
        allowed = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "faculty@smarthire-demo.com",
                "password": "StrongPassword123!",
                "full_name": "Authorized Reviewer",
            },
        )
        assert allowed.status_code == 201
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


async def test_spa_static_routing_and_api_404_isolation(tmp_path):
    from app.main import create_app

    dist = tmp_path / "static"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text("<html><body>SMARTHIRE_SPA_ROOT</body></html>")
    (assets / "app.js").write_text("console.log('ok');")

    s = _make_settings(environment="test", static_dist_dir=str(dist))
    from app.core import config as cfg_mod

    orig = cfg_mod.get_settings
    cfg_mod.get_settings.cache_clear()
    # Patch get_settings via env var so create_app picks up static_dist_dir cleanly
    import os

    prev = os.environ.get("STATIC_DIST_DIR")
    os.environ["STATIC_DIST_DIR"] = str(dist)
    try:
        cfg_mod.get_settings.cache_clear()
        spa_app = create_app()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=spa_app), base_url="http://test"
        ) as c:
            root_res = await c.get("/")
            assert root_res.status_code == 200
            assert "SMARTHIRE_SPA_ROOT" in root_res.text

            deep_res = await c.get("/app/interview")
            assert deep_res.status_code == 200
            assert "SMARTHIRE_SPA_ROOT" in deep_res.text

            asset_res = await c.get("/assets/app.js")
            assert asset_res.status_code == 200
            assert "console.log" in asset_res.text

            api_miss = await c.get("/api/v1/nonexistent-endpoint")
            assert api_miss.status_code == 404
            assert root_res.headers.get("cross-origin-opener-policy") == "same-origin-allow-popups"
            assert deep_res.headers.get("cross-origin-opener-policy") == "same-origin-allow-popups"
    finally:
        if prev is None:
            os.environ.pop("STATIC_DIST_DIR", None)
        else:
            os.environ["STATIC_DIST_DIR"] = prev
        orig.cache_clear()
        _ = s


async def test_production_demo_invite_code_gating_for_register_google_and_existing_logins(
    client, session, monkeypatch, caplog
):
    from app.auth.service import register_user
    from app.core.config import get_settings

    secret_code = "SUP3R-S3CR3T-INV1T3-CODE"
    try:
        # 1. Seed an existing local candidate in non-demo/normal mode (simulates normal local dev)
        monkeypatch.setenv("ENVIRONMENT", "development")
        monkeypatch.setenv("DEMO_MODE", "false")
        monkeypatch.setenv("DEMO_INVITE_CODE", "")
        get_settings.cache_clear()
        local_reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "existing.local@example.com",
                "password": "StrongPassword123!",
                "full_name": "Existing User",
            },
        )
        assert local_reg.status_code == 201

        # Create an existing Google user (already linked by sub) before production DEMO_MODE
        existing_google = await register_user(
            session,
            email="existing.google@example.com",
            password="StrongPassword123!",
            full_name="Existing Google",
        )
        existing_google.google_id = "google-sub-existing-1"
        existing_google.auth_provider = "google+local"
        await session.commit()
        assert existing_google.email == "existing.google@example.com"

        def _mock_google(monkeypatch_obj, *, email: str, sub: str, name: str) -> str:
            monkeypatch_obj.setenv(
                "GOOGLE_CLIENT_ID", "test-google-client.apps.googleusercontent.com"
            )
            get_settings.cache_clear()
            mock_google_jwks_client(monkeypatch_obj)
            return sign_google_id_token(email=email, sub=sub, name=name)

        # 2. Production DEMO_MODE without DEMO_INVITE_CODE keeps registration closed
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        monkeypatch.setenv("DEMO_MODE", "true")
        monkeypatch.setenv("DEMO_INVITE_CODE", "")
        get_settings.cache_clear()

        pub_closed = await client.get("/api/v1/config/public")
        assert pub_closed.status_code == 200
        pub_closed_json = pub_closed.json()
        assert pub_closed_json["demo_mode"] is True
        assert pub_closed_json["registration_mode"] == "closed"
        assert pub_closed_json["registration_open"] is False

        closed_reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "new.user@example.com",
                "password": "StrongPassword123!",
                "full_name": "Blocked User",
                "invite_code": "ANY-FAKE-CODE",
            },
        )
        assert closed_reg.status_code == 403

        g_tok_closed = _mock_google(
            monkeypatch,
            email="new.google@example.com",
            sub="google-sub-closed-1",
            name="Blocked Google",
        )
        closed_google = await client.post(
            "/api/v1/auth/google",
            json={"credential": g_tok_closed, "invite_code": "ANY"},
        )
        assert closed_google.status_code == 403

        # Existing email login and existing Google account login remain preserved
        ok_existing_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "existing.local@example.com", "password": "StrongPassword123!"},
        )
        assert ok_existing_login.status_code == 200

        g_tok_existing = _mock_google(
            monkeypatch,
            email="existing.google@example.com",
            sub="google-sub-existing-1",
            name="Existing Google",
        )
        ok_existing_google = await client.post(
            "/api/v1/auth/google",
            json={"credential": g_tok_existing},
        )
        assert ok_existing_google.status_code == 200

        # 3. Production DEMO_MODE WITH DEMO_INVITE_CODE requires exact code and never leaks it
        monkeypatch.setenv("DEMO_INVITE_CODE", secret_code)
        get_settings.cache_clear()

        pub_open = await client.get("/api/v1/config/public")
        assert pub_open.status_code == 200
        assert pub_open.json()["invite_code_required"] is True
        assert pub_open.json()["registration_open"] is True
        assert secret_code not in pub_open.text
        assert "demo_invite_code" not in pub_open.text

        # Missing or invalid invite code rejected
        bad_reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "invite.user@example.com",
                "password": "StrongPassword123!",
                "full_name": "Invite Candidate",
                "invite_code": "WRONG-CODE",
            },
        )
        assert bad_reg.status_code == 403
        assert secret_code not in bad_reg.text

        # Valid invite code creates email/password account
        good_reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "invite.user@example.com",
                "password": "StrongPassword123!",
                "full_name": "Invite Candidate",
                "invite_code": secret_code,
            },
        )
        assert good_reg.status_code == 201

        # First-time Google signup fails without valid invite code, succeeds with valid code
        g_tok_first = _mock_google(
            monkeypatch,
            email="first.google@example.com",
            sub="google-sub-first-1",
            name="First Google",
        )
        bad_google = await client.post(
            "/api/v1/auth/google",
            json={"credential": g_tok_first},
        )
        assert bad_google.status_code == 403
        assert secret_code not in bad_google.text

        good_google = await client.post(
            "/api/v1/auth/google",
            json={
                "credential": g_tok_first,
                "invite_code": secret_code,
            },
        )
        assert good_google.status_code == 200

        # Returning Google login succeeds without invite code
        returning_google = await client.post(
            "/api/v1/auth/google",
            json={"credential": g_tok_first},
        )
        assert returning_google.status_code == 200

        # Confirm invite code was never logged or exposed via repr(settings)
        assert secret_code not in repr(get_settings())
        assert secret_code not in caplog.text
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


async def test_registration_mode_open_invite_only_closed_allowlist_and_rate_limit(
    client, session, monkeypatch
):
    from app.auth.service import register_user
    from app.core.config import get_settings

    def _mock_google(monkeypatch_obj, *, email: str, sub: str, name: str) -> str:
        monkeypatch_obj.setenv("GOOGLE_CLIENT_ID", "test-google-client.apps.googleusercontent.com")
        get_settings.cache_clear()
        mock_google_jwks_client(monkeypatch_obj)
        return sign_google_id_token(email=email, sub=sub, name=name)

    try:
        # Seed returning password account and returning Google account
        await register_user(
            session,
            email="returning@example.com",
            password="StrongPassword123!",
            full_name="Returning User",
        )
        ret_google = await register_user(
            session,
            email="returning.google@example.com",
            password="StrongPassword123!",
            full_name="Returning Google",
        )
        ret_google.google_id = "sub-returning-google"
        ret_google.auth_provider = "google+local"
        await session.commit()

        # 1. REGISTRATION_MODE=open in production DEMO_MODE=true needs NO invite code
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        monkeypatch.setenv("DEMO_MODE", "true")
        monkeypatch.setenv("REGISTRATION_MODE", "open")
        monkeypatch.setenv("DEMO_INVITE_CODE", "")
        monkeypatch.setenv("DEMO_ALLOWED_EMAILS", "")
        monkeypatch.setenv("RATE_LIMIT_REGISTER", "10")
        get_settings.cache_clear()

        pub_open = await client.get("/api/v1/config/public")
        assert pub_open.status_code == 200
        assert pub_open.json()["registration_mode"] == "open"
        assert pub_open.json()["invite_code_required"] is False
        assert pub_open.json()["registration_open"] is True
        assert pub_open.json()["demo_mode"] is True

        r_open = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "open.email@example.com",
                "password": "StrongPassword123!",
                "full_name": "Open Email",
            },
        )
        assert r_open.status_code == 201

        g_tok_open = _mock_google(
            monkeypatch,
            email="open.google@example.com",
            sub="sub-open-google",
            name="Open Google",
        )
        g_open = await client.post(
            "/api/v1/auth/google",
            json={"credential": g_tok_open},
        )
        assert g_open.status_code == 200
        assert g_open.json()["user"]["roles"] == ["candidate"]
        # RBAC boundary preserved for newly registered user
        admin_check = await client.get(
            "/api/v1/admin/analytics",
            headers=bearer(g_open.json()["access_token"]),
        )
        assert admin_check.status_code == 403

        # Allowlist still enforced when explicitly configured in open mode
        monkeypatch.setenv("DEMO_ALLOWED_EMAILS", "@approved.example.com")
        get_settings.cache_clear()
        r_denied = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "blocked@gmail.com",
                "password": "StrongPassword123!",
                "full_name": "Blocked Domain",
            },
        )
        assert r_denied.status_code == 403
        monkeypatch.setenv("DEMO_ALLOWED_EMAILS", "")

        # 2. REGISTRATION_MODE=invite_only requires code for email & first-time Google
        monkeypatch.setenv("REGISTRATION_MODE", "invite_only")
        monkeypatch.setenv("DEMO_INVITE_CODE", "INV-2026")
        get_settings.cache_clear()

        pub_inv = await client.get("/api/v1/config/public")
        assert pub_inv.json()["registration_mode"] == "invite_only"
        assert pub_inv.json()["invite_code_required"] is True
        assert pub_inv.json()["registration_open"] is True

        assert (
            await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "inv.fail@example.com",
                    "password": "StrongPassword123!",
                    "full_name": "Fail Invite",
                },
            )
        ).status_code == 403

        assert (
            await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "inv.ok@example.com",
                    "password": "StrongPassword123!",
                    "full_name": "Ok Invite",
                    "invite_code": "INV-2026",
                },
            )
        ).status_code == 201

        g_tok_inv = _mock_google(
            monkeypatch,
            email="inv.google@example.com",
            sub="sub-inv-google",
            name="Invite Google",
        )
        assert (
            await client.post(
                "/api/v1/auth/google",
                json={"credential": g_tok_inv},
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/auth/google",
                json={"credential": g_tok_inv, "invite_code": "INV-2026"},
            )
        ).status_code == 200

        # 3. REGISTRATION_MODE=closed blocks all new signups, preserves existing logins
        monkeypatch.setenv("REGISTRATION_MODE", "closed")
        get_settings.cache_clear()
        pub_cls = await client.get("/api/v1/config/public")
        assert pub_cls.json()["registration_mode"] == "closed"
        assert pub_cls.json()["registration_open"] is False

        assert (
            await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "closed.new@example.com",
                    "password": "StrongPassword123!",
                    "full_name": "Closed New",
                    "invite_code": "INV-2026",
                },
            )
        ).status_code == 403

        g_tok_cls = _mock_google(
            monkeypatch,
            email="closed.new.google@example.com",
            sub="sub-closed-new",
            name="Closed Google",
        )
        assert (
            await client.post(
                "/api/v1/auth/google",
                json={"credential": g_tok_cls, "invite_code": "INV-2026"},
            )
        ).status_code == 403

        # Returning email login & returning Google login succeed in closed mode
        assert (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "returning@example.com", "password": "StrongPassword123!"},
            )
        ).status_code == 200
        # Generic error on wrong password (prevents enumeration)
        bad_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "unknown.person@example.com", "password": "WrongPassword123!"},
        )
        assert bad_login.status_code == 401
        assert bad_login.json()["error"]["message"] == "Invalid email or password."

        g_tok_ret = _mock_google(
            monkeypatch,
            email="returning.google@example.com",
            sub="sub-returning-google",
            name="Returning Google",
        )
        assert (
            await client.post(
                "/api/v1/auth/google",
                json={"credential": g_tok_ret},
            )
        ).status_code == 200
        # Password-only returning account cannot be auto-linked via Google email match
        g_tok_no_autolink = _mock_google(
            monkeypatch,
            email="returning@example.com",
            sub="sub-unlinked-attempt",
            name="Returning User",
        )
        assert (
            await client.post(
                "/api/v1/auth/google",
                json={"credential": g_tok_no_autolink},
            )
        ).status_code == 409

        # 4. Verify registration rate limiting returns 429 when limit exceeded
        monkeypatch.setenv("REGISTRATION_MODE", "open")
        monkeypatch.setenv("RATE_LIMIT_REGISTER", "1")
        get_settings.cache_clear()
        rl_resp = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "ratelimit@example.com",
                "password": "StrongPassword123!",
                "full_name": "Rate Limited",
            },
        )
        assert rl_resp.status_code == 429
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
