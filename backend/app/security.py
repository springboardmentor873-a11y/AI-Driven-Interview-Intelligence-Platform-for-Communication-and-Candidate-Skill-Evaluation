import hashlib
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import bcrypt
from fastapi import HTTPException, Request
from jose import JWTError, jwt
from sqlalchemy import delete
from sqlalchemy.orm import Session
from .config import settings

ALGO = "HS256"

# In-memory sliding-window rate limiter keyed by (bucket, client_ip)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
# Per-account brute-force tracking: email -> (failed_count, locked_until_monotonic)
_LOGIN_FAILURES: dict[str, tuple[int, float]] = {}


def check_login_lockout(email: str):
    rec = _LOGIN_FAILURES.get(email.lower())
    if rec and rec[1] > time.monotonic():
        retry_after = max(1, int(rec[1] - time.monotonic()))
        raise HTTPException(
            429,
            "Too many failed login attempts. Account temporarily locked.",
            headers={"Retry-After": str(retry_after)},
        )


def record_failed_login(email: str, max_attempts: int = 5, lockout_seconds: int = 300):
    key = email.lower()
    count, locked_until = _LOGIN_FAILURES.get(key, (0, 0.0))
    now_ts = time.monotonic()
    if locked_until > now_ts:
        return
    count += 1
    if count >= max_attempts:
        _LOGIN_FAILURES[key] = (0, now_ts + lockout_seconds)
    else:
        _LOGIN_FAILURES[key] = (count, 0.0)


def clear_failed_logins(email: str):
    _LOGIN_FAILURES.pop(email.lower(), None)


def rate_limit(bucket: str, max_requests: int = 10, window_seconds: int = 60):
    """FastAPI dependency enforcing a sliding-window rate limit per client IP."""
    def dep(request: Request):
        ip = request.client.host if request.client else "unknown"
        key = f"{bucket}:{ip}"
        now_ts = time.monotonic()
        q = _RATE_BUCKETS[key]
        while q and now_ts - q[0] >= window_seconds:
            q.popleft()
        if len(q) >= max_requests:
            retry_after = max(1, int(window_seconds - (now_ts - q[0])))
            raise HTTPException(
                429,
                "Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        q.append(now_ts)
    return dep


def _prehash(pw: str) -> bytes:
    # SHA-256 pre-hash avoids bcrypt's 72-byte silent truncation while preserving full entropy
    return hashlib.sha256(pw.encode("utf-8")).hexdigest().encode("ascii")


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(_prehash(pw), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        if bcrypt.checkpw(_prehash(pw), hashed.encode()):
            return True
        return bcrypt.checkpw(pw.encode("utf-8")[:72], hashed.encode())
    except ValueError:
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def create_token(user_id: int, role: str) -> tuple[str, str, datetime]:
    jti = uuid.uuid4().hex
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    tok = jwt.encode({"sub": str(user_id), "role": role, "jti": jti, "exp": exp}, settings.secret_key, ALGO)
    return tok, jti, exp


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[ALGO])
    except JWTError:
        return None


def create_refresh_token_value() -> tuple[str, str, datetime]:
    raw = secrets.token_urlsafe(48)
    exp = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)
    return raw, hash_token(raw), exp


def create_oauth_state(provider: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=10)
    return jwt.encode({"provider": provider, "nonce": uuid.uuid4().hex, "exp": exp}, settings.secret_key, ALGO)


def verify_oauth_state(state: str, provider: str) -> bool:
    try:
        payload = jwt.decode(state, settings.secret_key, algorithms=[ALGO])
        return payload.get("provider") == provider
    except JWTError:
        return False


def cleanup_expired_tokens(db: Session) -> dict[str, int]:
    """Delete expired revoked access tokens, expired/revoked refresh tokens, and expired/used reset/verification tokens."""
    from .models import EmailVerificationToken, PasswordResetToken, RefreshToken, RevokedToken

    now_dt = datetime.now(timezone.utc)
    revoked_del = db.execute(
        delete(RevokedToken).where(RevokedToken.expires_at < now_dt).execution_options(synchronize_session=False)
    ).rowcount or 0
    refresh_del = db.execute(
        delete(RefreshToken)
        .where((RefreshToken.expires_at < now_dt) | RefreshToken.revoked_at.is_not(None))
        .execution_options(synchronize_session=False)
    ).rowcount or 0
    reset_del = db.execute(
        delete(PasswordResetToken)
        .where((PasswordResetToken.expires_at < now_dt) | PasswordResetToken.used_at.is_not(None))
        .execution_options(synchronize_session=False)
    ).rowcount or 0
    verify_del = db.execute(
        delete(EmailVerificationToken)
        .where((EmailVerificationToken.expires_at < now_dt) | EmailVerificationToken.used_at.is_not(None))
        .execution_options(synchronize_session=False)
    ).rowcount or 0
    db.commit()
    return {
        "revoked_tokens": revoked_del,
        "refresh_tokens": refresh_del,
        "password_reset_tokens": reset_del,
        "email_verification_tokens": verify_del,
    }
