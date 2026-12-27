import asyncio
import logging
import os
import re
import ssl
import time
import uuid
import weakref
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import certifi
import httpx
import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth import repository
from app.auth.dependencies import AuthContext
from app.auth.email import EmailSender
from app.auth.models import OneTimeToken, RefreshSession, RevokeReason, TokenPurpose
from app.core.clock import utcnow
from app.core.config import Settings
from app.core.exceptions import (
    AccountConflictError,
    AccountSuspendedError,
    EmailTakenError,
    GoogleAuthFailedError,
    GoogleAuthUnavailableError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    InvalidResetTokenError,
    PasswordUnchangedError,
    RefreshConflictError,
    RegistrationRestrictedError,
    WrongPasswordError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    needs_rehash,
    new_opaque_token,
    verify_dummy,
    verify_password,
)
from app.notifications import service as notif_service
from app.users import repository as users_repo
from app.users.models import RoleName, User, UserStatus

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClientInfo:
    ip: str | None
    user_agent: str | None


@dataclass(frozen=True)
class LoginResult:
    user: User
    access_token: str
    expires_in: int
    refresh_token: str


@dataclass(frozen=True)
class RefreshResult:
    access_token: str
    expires_in: int
    refresh_token: str


# ----------------------------------------------------------------------------- registration


def _enforce_demo_signup_access(
    settings: Settings | None, *, email: str, invite_code: str | None = None
) -> None:
    if settings is None:
        return
    mode = settings.resolved_registration_mode
    if mode == "closed":
        raise RegistrationRestrictedError(
            "New account registration is currently closed. Existing accounts can still sign in."
        )
    if mode == "invite_only":
        if not settings.has_demo_invite_code:
            raise RegistrationRestrictedError(
                "New account registration is closed until an invitation code is configured."
            )
        if not settings.is_valid_demo_invite_code(invite_code):
            raise RegistrationRestrictedError(
                "Please enter a valid invitation code to create an account."
            )
    if not settings.is_email_allowed_for_demo(email):
        raise RegistrationRestrictedError(
            "Registration is currently restricted to approved email addresses."
        )


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    request_recruiter_access: bool = False,
    invite_code: str | None = None,
    settings: Settings | None = None,
) -> User:
    _enforce_demo_signup_access(settings, email=email, invite_code=invite_code)
    password_hash = await hash_password(password)
    role = await users_repo.get_role_by_name(db, RoleName.CANDIDATE.value)
    if role is None:  # the migration seeds roles; a missing one is a deployment error
        raise RuntimeError("Role 'candidate' is missing; run `alembic upgrade head`.")
    user = User(
        email=email,
        password_hash=password_hash,
        full_name=full_name,
        recruiter_approval_requested=request_recruiter_access,
        recruiter_requested_at=utcnow() if request_recruiter_access else None,
    )
    user.roles = [role]  # public registration only ever grants the candidate role
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_users_email" in str(exc.orig):
            raise EmailTakenError from exc
        raise
    return user


# ----------------------------------------------------------------------------- login


async def _create_session(
    db: AsyncSession, settings: Settings, user_id: uuid.UUID, client: ClientInfo
) -> tuple[RefreshSession, str]:
    now = utcnow()
    raw, token_hash = new_opaque_token()
    absolute = now + timedelta(days=settings.session_absolute_ttl_days)
    expires = min(now + timedelta(days=settings.refresh_token_ttl_days), absolute)
    session = RefreshSession(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires,
        absolute_expires_at=absolute,
        user_agent=client.user_agent,
        ip_address=client.ip,
    )
    await repository.add_session(db, session)
    return session, raw


async def login(
    db: AsyncSession, settings: Settings, *, email: str, password: str, client: ClientInfo
) -> LoginResult:
    now = utcnow()
    user = await users_repo.get_by_email(db, email)

    # Every failure below returns the same generic error, after doing comparable work,
    # so neither the message nor the response time reveals whether the account exists.
    if user is None:
        await verify_dummy(password)
        raise InvalidCredentialsError
    if user.locked_until is not None and user.locked_until > now:
        await verify_dummy(password)
        raise InvalidCredentialsError
    if not await verify_password(user.password_hash, password):
        locked = await users_repo.register_failed_login(
            db,
            user.id,
            settings.max_failed_logins,
            now + timedelta(minutes=settings.lockout_minutes),
        )
        await db.commit()
        if locked:
            logger.warning("Account locked after repeated failed logins user_id=%s", user.id)
        raise InvalidCredentialsError

    if user.status != UserStatus.ACTIVE.value:  # only revealed once the password is correct
        raise AccountSuspendedError

    assert user.password_hash is not None  # verified above  # noqa: S101
    if needs_rehash(user.password_hash):  # parameters were strengthened since this was stored
        user.password_hash = await hash_password(password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    session, raw_refresh = await _create_session(db, settings, user.id, client)
    await db.commit()
    access, expires_in = create_access_token(
        user_id=user.id, session_id=session.id, settings=settings, now=now
    )
    return LoginResult(user, access, expires_in, raw_refresh)


# ----------------------------------------------------------------------------- google oauth

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_DEFAULT_CERT_TTL_SECONDS = 300.0
_MIN_CERT_TTL_SECONDS = 60.0
_MAX_CERT_TTL_SECONDS = 3600.0
_MAX_AGE_RE = re.compile(r"max-age=(\d+)", re.IGNORECASE)

_google_jwks_by_kid: dict[str, dict] = {}
_google_jwks_expires_at: float = 0.0
_google_jwks_locks: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


def clear_google_cert_cache() -> None:
    """Clear cached Google JWK signing keys (used in tests or key rotation)."""
    global _google_jwks_by_kid, _google_jwks_expires_at
    _google_jwks_by_kid = {}
    _google_jwks_expires_at = 0.0


def _get_cert_fetch_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _google_jwks_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _google_jwks_locks[loop] = lock
    return lock


def _build_google_ssl_context() -> ssl.SSLContext:
    """Build a strict verifying SSLContext using configured CA bundle or certifi."""
    for env_var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        raw_path = os.environ.get(env_var, "").strip()
        if raw_path:
            if Path(raw_path).is_file():
                return ssl.create_default_context(cafile=raw_path)
            logger.warning(
                "Configured %s does not point to an existing file; falling back to certifi",
                env_var,
            )

    certifi_path = certifi.where()
    if certifi_path and Path(certifi_path).is_file():
        return ssl.create_default_context(cafile=certifi_path)
    return ssl.create_default_context()


def _parse_cache_ttl(cache_control: str | None) -> float:
    if not cache_control:
        return _DEFAULT_CERT_TTL_SECONDS
    match = _MAX_AGE_RE.search(cache_control)
    if not match:
        return _DEFAULT_CERT_TTL_SECONDS
    seconds = float(match.group(1))
    return max(_MIN_CERT_TTL_SECONDS, min(_MAX_CERT_TTL_SECONDS, seconds))


def _is_tls_exception(exc: BaseException) -> bool:
    cur: BaseException | None = exc
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, ssl.SSLError):
            return True
        msg = str(cur).lower()
        if any(term in msg for term in ("certificate", "ssl", "tls", "cert_verify")):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


async def _fetch_google_jwks(certs_url: str, timeout_seconds: float) -> dict[str, dict]:
    """Fetch Google's OpenID Connect JWK set over verified HTTPS."""
    global _google_jwks_by_kid, _google_jwks_expires_at

    ssl_context = _build_google_ssl_context()
    timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
    try:
        async with httpx.AsyncClient(timeout=timeout, verify=ssl_context) as client:
            resp = await client.get(certs_url)
    except httpx.TimeoutException as exc:
        logger.error(
            "Google signing certificate fetch timed out type=%s",
            type(exc).__name__,
        )
        raise GoogleAuthUnavailableError from exc
    except httpx.HTTPError as exc:
        if _is_tls_exception(exc):
            logger.error(
                "Google signing certificate TLS verification failed type=%s",
                type(exc).__name__,
            )
        else:
            logger.error(
                "Google signing certificate network error type=%s",
                type(exc).__name__,
            )
        raise GoogleAuthUnavailableError from exc
    except ssl.SSLError as exc:
        logger.error(
            "Google signing certificate SSL error type=%s",
            type(exc).__name__,
        )
        raise GoogleAuthUnavailableError from exc

    if resp.status_code != 200:
        logger.error("Google signing certificate endpoint returned status=%d", resp.status_code)
        raise GoogleAuthUnavailableError

    try:
        data = resp.json()
    except ValueError as exc:
        logger.error("Google signing certificate response contained invalid JSON")
        raise GoogleAuthUnavailableError from exc

    keys = data.get("keys")
    if not isinstance(keys, list) or not keys:
        logger.error("Google signing certificate response missing JWK keys")
        raise GoogleAuthUnavailableError

    parsed: dict[str, dict] = {}
    for entry in keys:
        if isinstance(entry, dict) and isinstance(entry.get("kid"), str) and entry["kid"]:
            parsed[entry["kid"]] = entry

    if not parsed:
        logger.error("Google signing certificate response contained no keyed JWKs")
        raise GoogleAuthUnavailableError

    ttl = _parse_cache_ttl(resp.headers.get("cache-control"))
    _google_jwks_by_kid = parsed
    _google_jwks_expires_at = time.monotonic() + ttl
    logger.info(
        "Refreshed Google signing certificates key_count=%d ttl_s=%d",
        len(parsed),
        int(ttl),
    )
    return parsed


async def _get_google_jwk(
    kid: str,
    *,
    certs_url: str,
    timeout_seconds: float,
) -> dict | None:
    now_mono = time.monotonic()
    if _google_jwks_by_kid and now_mono < _google_jwks_expires_at and kid in _google_jwks_by_kid:
        return _google_jwks_by_kid[kid]

    lock = _get_cert_fetch_lock()
    async with lock:
        now_mono = time.monotonic()
        if (
            _google_jwks_by_kid
            and now_mono < _google_jwks_expires_at
            and kid in _google_jwks_by_kid
        ):
            return _google_jwks_by_kid[kid]
        keys = await _fetch_google_jwks(certs_url, timeout_seconds)
        return keys.get(kid)


async def verify_google_credential(
    credential: str,
    expected_client_id: str,
    *,
    certs_url: str = "https://www.googleapis.com/oauth2/v3/certs",
    timeout_seconds: float = 10.0,
) -> dict:
    """Cryptographically verify a Google ID token using Google's JWK signing certificates."""
    clean_client_id = (expected_client_id or "").strip()
    if not clean_client_id:
        logger.warning("Google Sign-In rejected: GOOGLE_CLIENT_ID is not configured")
        raise GoogleAuthUnavailableError(
            "Google Sign-In is not configured on this server."
        )

    try:
        header = jwt.get_unverified_header(credential)
    except jwt.PyJWTError as exc:
        logger.warning(
            "Google ID token rejected reason=malformed_header err=%s",
            type(exc).__name__,
        )
        raise GoogleAuthFailedError from exc

    alg = header.get("alg")
    kid = header.get("kid")
    if alg != "RS256" or not isinstance(kid, str) or not kid.strip():
        logger.warning("Google ID token rejected reason=unsupported_header alg=%s", alg)
        raise GoogleAuthFailedError

    jwk_dict = await _get_google_jwk(
        kid, certs_url=certs_url, timeout_seconds=timeout_seconds
    )
    if jwk_dict is None:
        logger.warning("Google ID token rejected reason=unknown_kid")
        raise GoogleAuthFailedError

    try:
        public_key = jwt.algorithms.RSAAlgorithm.from_jwk(jwk_dict)
    except Exception as exc:
        logger.error("Failed to construct RSA public key from Google JWK: %s", type(exc).__name__)
        raise GoogleAuthUnavailableError from exc

    try:
        payload = jwt.decode(
            credential,
            public_key,
            algorithms=["RS256"],
            audience=clean_client_id,
            issuer=GOOGLE_ISSUERS,
            leeway=10,
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_aud": True,
                "verify_iss": True,
                "require": ["exp", "sub", "iss", "aud"],
            },
        )
    except jwt.ExpiredSignatureError as exc:
        logger.warning("Google ID token rejected reason=expired")
        raise GoogleAuthFailedError(
            "Your Google Sign-In session expired. Please try signing in with Google again."
        ) from exc
    except jwt.InvalidAudienceError as exc:
        logger.warning("Google ID token rejected reason=audience_mismatch")
        raise GoogleAuthFailedError from exc
    except jwt.InvalidIssuerError as exc:
        logger.warning("Google ID token rejected reason=invalid_issuer")
        raise GoogleAuthFailedError from exc
    except jwt.ImmatureSignatureError as exc:
        logger.warning("Google ID token rejected reason=immature_token")
        raise GoogleAuthFailedError from exc
    except jwt.PyJWTError as exc:
        logger.warning("Google ID token rejected reason=invalid_token err=%s", type(exc).__name__)
        raise GoogleAuthFailedError from exc

    azp = payload.get("azp")
    if isinstance(azp, str) and azp.strip() and azp.strip() != clean_client_id:
        logger.warning("Google ID token rejected reason=azp_mismatch")
        raise GoogleAuthFailedError

    email = payload.get("email")
    email_verified = payload.get("email_verified")
    sub = payload.get("sub")
    verified_flag = email_verified is True or (
        isinstance(email_verified, str) and email_verified.strip().lower() in ("true", "1")
    )
    if (
        not isinstance(email, str)
        or "@" not in email
        or not verified_flag
        or not isinstance(sub, str)
        or not sub.strip()
        or len(sub.strip()) > 100
    ):
        logger.warning("Google ID token rejected reason=missing_or_unverified_claims")
        raise GoogleAuthFailedError("Your Google account email must be verified to sign in.")

    normalized_email = email.strip().lower()
    raw_name = payload.get("name")
    display_name = (
        raw_name.strip()
        if isinstance(raw_name, str) and raw_name.strip()
        else normalized_email.split("@")[0]
    )
    picture = payload.get("picture")
    return {
        "email": normalized_email,
        "sub": sub.strip(),
        "name": display_name,
        "picture": picture if isinstance(picture, str) and picture.strip() else None,
    }


async def login_google(
    db: AsyncSession,
    settings: Settings,
    *,
    credential: str,
    client: ClientInfo,
    invite_code: str | None = None,
) -> LoginResult:
    """Authenticate or register a user using a verified Google OAuth identity token."""
    now = utcnow()
    google_data = await verify_google_credential(
        credential,
        settings.google_client_id,
        certs_url=settings.google_certs_url,
        timeout_seconds=settings.google_auth_timeout_seconds,
    )
    email = google_data["email"]
    sub = google_data["sub"]

    user_by_sub = await users_repo.get_by_google_id(db, sub)
    user_by_email = await users_repo.get_by_email(db, email)

    if user_by_sub is not None:
        if user_by_email is not None and user_by_email.id != user_by_sub.id:
            logger.warning("Google auth rejected reason=account_conflict_cross_record")
            raise AccountConflictError

        user = user_by_sub
        if user.status != UserStatus.ACTIVE.value:
            logger.warning("Google auth rejected reason=account_suspended user_id=%s", user.id)
            raise AccountSuspendedError

        if user.email_verified_at is None:
            user.email_verified_at = now
        if not user.avatar_url and google_data.get("picture"):
            user.avatar_url = google_data["picture"]

        # Only clear expired/untriggered failed attempts; never bypass active password lockout
        if user.locked_until is None or user.locked_until <= now:
            user.failed_login_attempts = 0
            user.locked_until = None
    elif user_by_email is not None:
        # Never auto-link a Google identity to an existing account solely by matching email.
        # Protects local password-based candidate, recruiter, and admin accounts from takeover.
        logger.warning(
            "Google auth blocked automatic_linking_disallowed user_id=%s has_google_id=%s",
            user_by_email.id,
            bool(user_by_email.google_id),
        )
        raise AccountConflictError
    else:
        try:
            _enforce_demo_signup_access(settings, email=email, invite_code=invite_code)
        except RegistrationRestrictedError:
            logger.warning(
                "Google registration rejected reason=registration_policy mode=%s",
                settings.resolved_registration_mode,
            )
            raise

        # First-time Google user: auto-create candidate account (never elevated roles)
        candidate_role = await users_repo.get_role_by_name(db, RoleName.CANDIDATE.value)
        if candidate_role is None:
            raise RuntimeError("Role 'candidate' is missing; run `alembic upgrade head`.")

        user = User(
            email=email,
            full_name=google_data["name"][:255],
            google_id=sub,
            auth_provider="google",
            avatar_url=google_data.get("picture"),
            email_verified_at=now,
        )
        user.roles = [candidate_role]
        db.add(user)
        try:
            await db.flush()
        except IntegrityError as exc:
            await db.rollback()
            logger.warning("Google registration failed reason=account_conflict_integrity")
            raise EmailTakenError from exc
        logger.info("Google account registered user_id=%s", user.id)

    user.last_login_at = now
    session, raw_refresh = await _create_session(db, settings, user.id, client)
    await db.commit()
    access, expires_in = create_access_token(
        user_id=user.id, session_id=session.id, settings=settings, now=now
    )
    return LoginResult(user, access, expires_in, raw_refresh)


async def link_google_account(
    db: AsyncSession,
    settings: Settings,
    ctx: AuthContext,
    *,
    credential: str,
    current_password: str | None = None,
) -> User:
    """Explicitly link a verified Google identity to an authenticated existing user.

    Requires an active authenticated session, valid current password verification when
    the account uses a password, matching verified email, and an unused Google subject.
    """
    now = utcnow()
    user = ctx.user
    if user.status != UserStatus.ACTIVE.value:
        raise AccountSuspendedError

    if user.password_hash is not None:
        if user.locked_until is not None and user.locked_until > now:
            raise InvalidCredentialsError
        if not current_password or not await verify_password(user.password_hash, current_password):
            raise WrongPasswordError

    google_data = await verify_google_credential(
        credential,
        settings.google_client_id,
        certs_url=settings.google_certs_url,
        timeout_seconds=settings.google_auth_timeout_seconds,
    )
    email = google_data["email"]
    sub = google_data["sub"]

    if email != user.email.strip().lower():
        logger.warning("Google link rejected reason=email_mismatch user_id=%s", user.id)
        raise AccountConflictError("Google account email must match your signed-in account email.")

    if user.google_id is not None and user.google_id != sub:
        logger.warning(
            "Google link rejected reason=already_linked_different_sub user_id=%s",
            user.id,
        )
        raise AccountConflictError("This account is already linked to a different Google identity.")

    existing_sub = await users_repo.get_by_google_id(db, sub)
    if existing_sub is not None and existing_sub.id != user.id:
        logger.warning("Google link rejected reason=google_id_in_use user_id=%s", user.id)
        raise AccountConflictError("This Google identity is already linked to another account.")

    if not user.google_id:
        user.google_id = sub
        if user.auth_provider == "local":
            user.auth_provider = "google+local"
    if user.email_verified_at is None:
        user.email_verified_at = now
    if not user.avatar_url and google_data.get("picture"):
        user.avatar_url = google_data["picture"]

    await db.commit()
    logger.info("Google identity linked after ownership check user_id=%s", user.id)
    return user


# ----------------------------------------------------------------------------- refresh


async def refresh_session(db: AsyncSession, settings: Settings, raw_token: str) -> RefreshResult:
    """Rotate the refresh token in one transaction.

    The session row is locked (SELECT ... FOR UPDATE) so two concurrent refreshes with the
    same token cannot both succeed.
    """
    now = utcnow()
    token_hash = hash_token(raw_token)
    session = await repository.get_session_by_token_hash(db, token_hash, for_update=True)

    if session is None:
        # Not the current token. It may be the *previous* one: either a harmless race between
        # two tabs (within the grace window) or a replay of a stolen, already-rotated token.
        old = await repository.get_session_by_previous_hash(db, token_hash, for_update=True)
        if old is None or old.revoked_at is not None:
            raise InvalidRefreshTokenError
        assert old.rotated_at is not None  # guaranteed by ck_refresh_sessions_rotation_consistent  # noqa: S101
        if now - old.rotated_at <= timedelta(seconds=settings.refresh_grace_seconds):
            raise RefreshConflictError
        await repository.revoke_session(db, old.id, RevokeReason.REUSE_DETECTED, now)
        await db.commit()  # persist the revocation even though we are about to raise
        logger.warning(
            "Refresh token reuse detected; session revoked session_id=%s user_id=%s",
            old.id,
            old.user_id,
        )
        raise InvalidRefreshTokenError

    if (
        session.revoked_at is not None
        or session.expires_at <= now
        or session.absolute_expires_at <= now
    ):
        raise InvalidRefreshTokenError
    user = await users_repo.get_by_id(db, session.user_id)
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise InvalidRefreshTokenError

    new_raw, new_hash = new_opaque_token()
    session.previous_token_hash = session.token_hash
    session.token_hash = new_hash
    session.rotated_at = now
    session.last_used_at = now
    session.expires_at = min(
        now + timedelta(days=settings.refresh_token_ttl_days), session.absolute_expires_at
    )
    await db.commit()
    access, expires_in = create_access_token(
        user_id=user.id, session_id=session.id, settings=settings, now=now
    )
    return RefreshResult(access, expires_in, new_raw)


# ----------------------------------------------------------------------------- logout


async def logout(db: AsyncSession, raw_token: str | None) -> None:
    """Revoke the session this cookie belongs to. Idempotent; unknown tokens are ignored."""
    if not raw_token:
        return
    token_hash = hash_token(raw_token)
    session = await repository.get_session_by_token_hash(db, token_hash)
    if session is None:
        session = await repository.get_session_by_previous_hash(db, token_hash)
    if session is not None and session.revoked_at is None:
        await repository.revoke_session(db, session.id, RevokeReason.LOGOUT, utcnow())
        await db.commit()


async def logout_all(db: AsyncSession, ctx: AuthContext) -> None:
    await repository.revoke_user_sessions(db, ctx.user.id, RevokeReason.LOGOUT_ALL, utcnow())
    await db.commit()


# ----------------------------------------------------------------------------- passwords


async def change_password(
    db: AsyncSession, ctx: AuthContext, *, current_password: str, new_password: str
) -> None:
    user = ctx.user
    if not await verify_password(user.password_hash, current_password):
        raise WrongPasswordError
    if current_password == new_password:
        raise PasswordUnchangedError
    now = utcnow()
    user.password_hash = await hash_password(new_password)
    user.password_changed_at = now
    # Every other device is signed out; the session making this request stays alive.
    await repository.revoke_user_sessions(
        db, user.id, RevokeReason.PASSWORD_CHANGED, now, except_session_id=ctx.session_id
    )
    await db.commit()
    await notif_service.emit_notification(
        db,
        user_id=user.id,
        kind="account_alert",
        title="Account Password Changed",
        message="Your account password was changed and other active sessions were signed out.",
        link_url="/profile",
    )


def build_reset_url(settings: Settings, raw_token: str) -> str:
    return f"{settings.frontend_url}/reset-password?token={raw_token}"


async def request_password_reset(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    email_sender: EmailSender,
    email: str,
) -> None:
    """Background job behind POST /auth/password/forgot.

    Runs after the HTTP response is sent, so the response is identical (and equally fast)
    whether or not the account exists. It must never raise or log the token or link.
    """
    try:
        async with session_factory() as db:
            user = await users_repo.get_by_email_for_update(db, email)
            if user is None or user.status != UserStatus.ACTIVE.value:
                return
            raw, token_hash = new_opaque_token()
            await repository.delete_unused_tokens(db, user.id, TokenPurpose.PASSWORD_RESET)
            db.add(
                OneTimeToken(
                    user_id=user.id,
                    purpose=TokenPurpose.PASSWORD_RESET.value,
                    token_hash=token_hash,
                    expires_at=utcnow() + timedelta(minutes=settings.password_reset_ttl_minutes),
                )
            )
            await db.commit()
            to_email = user.email
        await email_sender.send_password_reset(to_email, build_reset_url(settings, raw))
    except Exception as exc:  # background task: log the type only, never the message
        logger.error("Password reset processing failed: %s", type(exc).__name__)


async def confirm_password_reset(db: AsyncSession, *, raw_token: str, new_password: str) -> None:
    now = utcnow()
    token = await repository.get_token_for_update(
        db, hash_token(raw_token), TokenPurpose.PASSWORD_RESET
    )
    if token is None or token.used_at is not None or token.expires_at <= now:
        raise InvalidResetTokenError
    user = await users_repo.get_by_id(db, token.user_id)
    if user is None:
        raise InvalidResetTokenError

    new_hash = await hash_password(new_password)
    token.used_at = now  # single use: consumed in the same transaction as the password change
    await db.flush()
    await repository.delete_unused_tokens(db, user.id, TokenPurpose.PASSWORD_RESET)
    user.password_hash = new_hash
    user.password_changed_at = now
    user.failed_login_attempts = 0
    user.locked_until = None
    await repository.revoke_user_sessions(db, user.id, RevokeReason.PASSWORD_RESET, now)
    await db.commit()
    await notif_service.emit_notification(
        db,
        user_id=user.id,
        kind="account_alert",
        title="Password Reset Completed",
        message="Your account password was reset and previous active sessions were signed out.",
        link_url="/profile",
    )
