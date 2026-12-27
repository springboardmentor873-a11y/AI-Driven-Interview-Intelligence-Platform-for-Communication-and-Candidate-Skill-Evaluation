import ssl
from datetime import timedelta

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import ValidationError
from sqlalchemy import select

from app.auth.schemas import GoogleAuthRequest
from app.auth.service import clear_google_cert_cache, verify_google_credential
from app.core.config import Settings
from app.core.exceptions import GoogleAuthFailedError, GoogleAuthUnavailableError
from app.users.models import User
from tests.auth.helpers import (
    bearer,
    create_user,
    login_ok,
    mock_google_jwks_client,
    set_status_sql,
    sign_google_id_token,
)


def test_google_auth_schema_accepts_credential_or_id_token():
    with pytest.raises(ValidationError):
        GoogleAuthRequest()

    with pytest.raises(ValidationError):
        GoogleAuthRequest(credential="too-short")

    valid_cred = GoogleAuthRequest(credential="valid-google-credential-token-string-1234567890")
    assert valid_cred.credential == "valid-google-credential-token-string-1234567890"

    valid_id_token = GoogleAuthRequest(id_token="valid-google-id-token-string-1234567890")
    assert valid_id_token.credential == "valid-google-id-token-string-1234567890"


@pytest.mark.asyncio
async def test_google_auth_verification_rejects_malformed_and_tampered_tokens(monkeypatch):
    mock_google_jwks_client(monkeypatch)

    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential("not-a-jwt", "test_client_id")

    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = sign_google_id_token(aud="test_client_id", private_key=other_key)
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(forged, "test_client_id")


@pytest.mark.asyncio
async def test_google_auth_verification_rejects_invalid_issuer(monkeypatch):
    mock_google_jwks_client(monkeypatch)
    token = sign_google_id_token(aud="test_client_id", iss="https://malicious-issuer.com")
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(token, "test_client_id")


@pytest.mark.asyncio
async def test_google_auth_verification_rejects_aud_mismatch_and_unconfigured_client(monkeypatch):
    mock_google_jwks_client(monkeypatch)
    token = sign_google_id_token(aud="wrong_audience_id")
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(token, "expected_client_id")

    with pytest.raises(GoogleAuthUnavailableError):
        await verify_google_credential(token, "")


@pytest.mark.asyncio
async def test_google_auth_verification_rejects_expired_token(monkeypatch):
    mock_google_jwks_client(monkeypatch)
    expired_token = sign_google_id_token(
        aud="test_client_id",
        expires_delta=timedelta(minutes=-5),
    )
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(expired_token, "test_client_id")


@pytest.mark.asyncio
async def test_google_auth_verification_rejects_unverified_email_and_missing_sub(monkeypatch):
    mock_google_jwks_client(monkeypatch)

    unverified = sign_google_id_token(aud="test_client_id", email_verified=False)
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(unverified, "test_client_id")

    missing_sub = sign_google_id_token(aud="test_client_id", drop=("sub",))
    with pytest.raises(GoogleAuthFailedError):
        await verify_google_credential(missing_sub, "test_client_id")


@pytest.mark.asyncio
async def test_google_auth_verification_succeeds_and_caches_jwks(monkeypatch):
    calls = {"calls": 0}
    mock_google_jwks_client(monkeypatch, counter=calls)

    token = sign_google_id_token(
        aud="test_client_id",
        email="  Candidate@Example.com ",
        sub="google-sub-123456",
        name="Jane Candidate",
        picture="https://example.com/avatar.jpg",
    )
    result = await verify_google_credential(token, "  test_client_id  ")
    assert result["email"] == "candidate@example.com"
    assert result["sub"] == "google-sub-123456"
    assert result["name"] == "Jane Candidate"
    assert result["picture"] == "https://example.com/avatar.jpg"
    assert calls["calls"] == 1

    # Second verification reuses cached JWK set without redundant network hit
    await verify_google_credential(token, "test_client_id")
    assert calls["calls"] == 1


@pytest.mark.asyncio
async def test_google_auth_handles_tls_and_network_failures_without_leaking_tokens(
    monkeypatch, caplog
):
    clear_google_cert_cache()
    token = sign_google_id_token(aud="test_client_id", email="secret_user@example.com")

    for exc_factory in (
        lambda: httpx.ConnectError(
            "TLS failure", request=httpx.Request("GET", "https://www.googleapis.com/oauth2/v3/certs")
        ),
        lambda: httpx.ReadTimeout("Timed out"),
        lambda: ssl.SSLCertVerificationError("certificate verify failed"),
    ):
        clear_google_cert_cache()

        class FailingClient:
            def __init__(self, **kwargs):
                assert kwargs.get("verify") is not False

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

            async def get(self, url, params=None, _make_exc=exc_factory):
                raise _make_exc()

        monkeypatch.setattr("app.auth.service.httpx.AsyncClient", FailingClient)
        with caplog.at_level("INFO"), pytest.raises(GoogleAuthUnavailableError):
            await verify_google_credential(token, "test_client_id")

    assert token not in caplog.text
    assert "secret_user@example.com" not in caplog.text


def test_settings_normalizes_google_client_id_quotes_and_whitespace():
    s = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost:5433/db",
        jwt_secret_key="x" * 32,
        google_client_id='  "7968-demo.apps.googleusercontent.com" \n',
    )
    assert s.google_client_id == "7968-demo.apps.googleusercontent.com"


@pytest.mark.asyncio
async def test_post_auth_google_registers_open_mode_and_authenticates_returning_user(
    client, session, monkeypatch
):
    """End-to-end Google Sign-In in production open mode: new signup + returning login."""
    mock_google_jwks_client(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("REGISTRATION_MODE", "open")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "7968-prod.apps.googleusercontent.com")
    from app.core.config import get_settings

    get_settings.cache_clear()

    token = sign_google_id_token(
        aud="7968-prod.apps.googleusercontent.com",
        sub="google-sub-999888",
        email="new.candidate@example.com",
        name="New Candidate",
        picture="https://lh3.googleusercontent.com/avatar.jpg",
    )

    res1 = await client.post("/api/v1/auth/google", json={"credential": token})
    assert res1.status_code == 200
    data1 = res1.json()
    assert "access_token" in data1
    assert data1["user"]["email"] == "new.candidate@example.com"
    assert data1["user"]["roles"] == ["candidate"]
    assert data1["user"]["auth_provider"] == "google"
    assert "refresh_token" in res1.cookies

    me_res = await client.get("/api/v1/users/me", headers=bearer(data1["access_token"]))
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "new.candidate@example.com"

    # Returning Google login reuses the same account
    res2 = await client.post("/api/v1/auth/google", json={"credential": token})
    assert res2.status_code == 200
    assert res2.json()["user"]["id"] == data1["user"]["id"]


@pytest.mark.asyncio
async def test_google_auth_blocks_automatic_linking_for_password_accounts_and_protects_roles(
    client, session, monkeypatch
):
    """Google Sign-In must NEVER auto-link to existing password accounts solely by email."""
    mock_google_jwks_client(monkeypatch)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "7968-link.apps.googleusercontent.com")
    from app.core.config import get_settings

    get_settings.cache_clear()

    # Create password-based candidate, recruiter, and admin accounts (google_id=None)
    for role_tuple, email_addr, sub_id in (
        (("candidate",), "cand.local@example.com", "google-sub-cand-attempt"),
        (("candidate", "recruiter"), "recruiter.local@example.com", "google-sub-rec-attempt"),
        (("admin",), "admin.local@example.com", "google-sub-admin-attempt"),
    ):
        user = await create_user(
            session,
            email=email_addr,
            password="LocalStrongPassword123!",
            roles=role_tuple,
        )
        orig_hash = user.password_hash

        token = sign_google_id_token(
            aud="7968-link.apps.googleusercontent.com",
            sub=sub_id,
            email=email_addr,
            name="Email Collision Attempt",
        )
        res = await client.post("/api/v1/auth/google", json={"credential": token})
        assert res.status_code == 409
        assert res.json()["error"]["code"] == "account_conflict"

        refreshed = (
            await session.execute(select(User).where(User.id == user.id))
        ).scalar_one()
        assert refreshed.google_id is None
        assert refreshed.auth_provider == "local"
        assert refreshed.password_hash == orig_hash

    # Returning Google account matched by Google sub works cleanly, even if primary email changed
    google_user = await create_user(
        session,
        email="primary.google@example.com",
        password="BackupPassword123!",
        google_id="google-sub-primary-1",
        auth_provider="google+local",
        roles=("candidate",),
    )
    sub_login_tok = sign_google_id_token(
        aud="7968-link.apps.googleusercontent.com",
        sub="google-sub-primary-1",
        email="alias.google@example.com",
    )
    sub_res = await client.post("/api/v1/auth/google", json={"credential": sub_login_tok})
    assert sub_res.status_code == 200
    assert sub_res.json()["user"]["id"] == str(google_user.id)

    # Different Google subject claiming the same email is rejected with 409 conflict
    conflict_token = sign_google_id_token(
        aud="7968-link.apps.googleusercontent.com",
        sub="google-sub-hijack-attempt",
        email="primary.google@example.com",
    )
    conflict_res = await client.post("/api/v1/auth/google", json={"credential": conflict_token})
    assert conflict_res.status_code == 409
    assert conflict_res.json()["error"]["code"] == "account_conflict"

    # Suspended Google-linked account is blocked with 403 account_suspended
    suspended = await create_user(
        session,
        email="suspended.google@example.com",
        google_id="google-sub-suspended",
        auth_provider="google",
    )
    await set_status_sql(session, suspended.id, "suspended")
    susp_token = sign_google_id_token(
        aud="7968-link.apps.googleusercontent.com",
        sub="google-sub-suspended",
        email="suspended.google@example.com",
    )
    susp_res = await client.post("/api/v1/auth/google", json={"credential": susp_token})
    assert susp_res.status_code == 403
    assert susp_res.json()["error"]["code"] == "account_suspended"

    # Invalid token returns 401 with Google-specific message (not "Invalid email or password.")
    bad_res = await client.post(
        "/api/v1/auth/google",
        json={"credential": "malformed.token.value.123456"},
    )
    assert bad_res.status_code == 401
    assert bad_res.json()["error"]["code"] == "google_auth_failed"
    assert "Invalid email or password" not in bad_res.json()["error"]["message"]


@pytest.mark.asyncio
async def test_explicit_google_link_requires_authenticated_ownership_and_password_verification(
    client, session, monkeypatch
):
    mock_google_jwks_client(monkeypatch)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "7968-own.apps.googleusercontent.com")
    from app.core.config import get_settings

    get_settings.cache_clear()

    local_admin = await create_user(
        session,
        email="owner.admin@example.com",
        password="AdminStrongPassword123!",
        roles=("admin",),
    )
    access_token, _ = await login_ok(
        client, "owner.admin@example.com", "AdminStrongPassword123!"
    )

    matching_google_tok = sign_google_id_token(
        aud="7968-own.apps.googleusercontent.com",
        sub="google-sub-owner-admin",
        email="owner.admin@example.com",
    )

    # 1. Unauthenticated link attempt rejected
    unauth = await client.post(
        "/api/v1/auth/google/link",
        json={"credential": matching_google_tok, "current_password": "AdminStrongPassword123!"},
    )
    assert unauth.status_code == 401

    # 2. Wrong password rejected without linking
    wrong_pw = await client.post(
        "/api/v1/auth/google/link",
        headers=bearer(access_token),
        json={"credential": matching_google_tok, "current_password": "WrongPassword123!"},
    )
    assert wrong_pw.status_code == 400
    assert wrong_pw.json()["error"]["code"] == "wrong_password"

    # 3. Mismatched Google email rejected even with right password
    wrong_email_tok = sign_google_id_token(
        aud="7968-own.apps.googleusercontent.com",
        sub="google-sub-other-email",
        email="someone.else@example.com",
    )
    mismatch = await client.post(
        "/api/v1/auth/google/link",
        headers=bearer(access_token),
        json={"credential": wrong_email_tok, "current_password": "AdminStrongPassword123!"},
    )
    assert mismatch.status_code == 409

    # 4. Correct session + Argon2id password + matching Google email links cleanly
    ok_link = await client.post(
        "/api/v1/auth/google/link",
        headers=bearer(access_token),
        json={"credential": matching_google_tok, "current_password": "AdminStrongPassword123!"},
    )
    assert ok_link.status_code == 200
    assert ok_link.json()["auth_provider"] == "google+local"
    assert ok_link.json()["roles"] == ["admin"]

    # Subsequent returning Google login via matching Google sub now succeeds
    sub_login = await client.post("/api/v1/auth/google", json={"credential": matching_google_tok})
    assert sub_login.status_code == 200
    assert sub_login.json()["user"]["id"] == str(local_admin.id)
    assert sub_login.json()["user"]["roles"] == ["admin"]
