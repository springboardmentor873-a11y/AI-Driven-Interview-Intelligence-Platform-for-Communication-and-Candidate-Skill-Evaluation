import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlencode
import httpx
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from ..config import settings
from ..deps import audit, current_user, get_db
from ..models import EmailVerificationToken, Notification, PasswordResetToken, RefreshToken, RevokedToken, User, aware
from ..notify import send_email
from ..security import (
    check_login_lockout,
    cleanup_expired_tokens,
    clear_failed_logins,
    create_oauth_state,
    create_refresh_token_value,
    create_token,
    hash_password,
    hash_token,
    rate_limit,
    record_failed_login,
    verify_oauth_state,
    verify_password,
)

log = logging.getLogger("smarthire.auth")
router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class LogoutIn(BaseModel):
    refresh_token: str | None = None
    all_sessions: bool = False


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailIn(BaseModel):
    token: str = Field(min_length=16, max_length=256)


def user_out(u: User):
    return {
        "id": u.id,
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role,
        "auth_provider": u.auth_provider,
        "email_verified": u.email_verified,
    }


def _send_verification_email(db: Session, u: User):
    raw_token = secrets.token_urlsafe(32)
    exp = datetime.now(timezone.utc) + timedelta(hours=24)
    db.add(EmailVerificationToken(user_id=u.id, token_hash=hash_token(raw_token), expires_at=exp))
    verify_link = f"{settings.frontend_url.rstrip('/')}/verify-email?token={raw_token}"
    sent = send_email(
        u.email,
        "SmartHire AI — Verify your email",
        f"Click this link within 24 hours to verify your SmartHire AI email:\n\n{verify_link}\n",
    )
    if not sent:
        log.warning("SMTP not configured; verification email was not sent for user_id=%s", u.id)


def _issue_session(db: Session, u: User, user_agent: str = "", family_id: str | None = None) -> dict:
    tok, _, _ = create_token(u.id, u.role)
    raw_ref, ref_hash, ref_exp = create_refresh_token_value()
    fam = family_id or uuid.uuid4().hex
    db.add(
        RefreshToken(
            user_id=u.id,
            token_hash=ref_hash,
            family_id=fam,
            user_agent=(user_agent or "")[:200],
            expires_at=ref_exp,
        )
    )
    return {"access_token": tok, "refresh_token": raw_ref, "token_type": "bearer", "user": user_out(u)}


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("register", 10, 60))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    """Self-registration creates Candidates only. Recruiters/Admins are created by an admin."""
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already registered")
    u = User(
        email=body.email.lower(),
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role="candidate",
        auth_provider="local",
        email_verified=False,
    )
    db.add(u)
    db.flush()
    _send_verification_email(db, u)
    audit(db, None, "register", u.email)
    db.commit()
    return user_out(u)


@router.post("/verify-email", dependencies=[Depends(rate_limit("verify_email", 10, 60))])
def verify_email(body: VerifyEmailIn, db: Session = Depends(get_db)):
    now_dt = datetime.now(timezone.utc)
    evt = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash == hash_token(body.token)))
    if not evt or evt.used_at is not None or aware(evt.expires_at) <= now_dt:
        raise HTTPException(400, "Invalid or expired verification token")
    u = db.get(User, evt.user_id)
    if not u or not u.is_active:
        raise HTTPException(400, "Account unavailable")
    u.email_verified = True
    evt.used_at = now_dt
    audit(db, u.id, "email_verified")
    db.commit()
    return {"message": "Email verified successfully.", "user": user_out(u)}


@router.post("/resend-verification", dependencies=[Depends(rate_limit("resend_verification", 3, 60))])
def resend_verification(u: User = Depends(current_user), db: Session = Depends(get_db)):
    if u.email_verified:
        return {"message": "Email is already verified."}
    _send_verification_email(db, u)
    db.commit()
    return {"message": "Verification email sent if SMTP is configured."}


@router.post("/login", dependencies=[Depends(rate_limit("login", 10, 60))])
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    check_login_lockout(form.username)
    u = db.scalar(select(User).where(User.email == form.username.lower()))
    if not u or not u.is_active or not verify_password(form.password, u.hashed_password):
        record_failed_login(form.username)
        raise HTTPException(401, "Incorrect email or password")
    clear_failed_logins(form.username)
    res = _issue_session(db, u, request.headers.get("user-agent", ""))
    audit(db, u.id, "login")
    db.commit()
    return res


@router.post("/refresh")
def refresh_session(request: Request, body: RefreshIn, db: Session = Depends(get_db)):
    now_dt = datetime.now(timezone.utc)
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token)))
    if not rt:
        raise HTTPException(401, "Invalid refresh token")
    if rt.revoked_at is not None:
        # Reuse detected: revoke entire token family
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now_dt)
        )
        audit(db, rt.user_id, "refresh_reuse_detected", rt.family_id)
        db.commit()
        raise HTTPException(401, "Refresh token revoked")
    if aware(rt.expires_at) <= now_dt:
        raise HTTPException(401, "Refresh token expired")
    u = db.get(User, rt.user_id)
    if not u or not u.is_active:
        raise HTTPException(401, "Account unavailable")

    rt.revoked_at = now_dt
    res = _issue_session(db, u, request.headers.get("user-agent", ""), family_id=rt.family_id)
    db.commit()
    return res


@router.post("/logout", status_code=204)
def logout(
    body: LogoutIn | None = Body(default=None),
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    now_dt = datetime.now(timezone.utc)
    db.add(RevokedToken(jti=u._jti, expires_at=datetime.fromtimestamp(u._exp, timezone.utc)))
    if body and body.all_sessions:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == u.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now_dt)
        )
    elif body and body.refresh_token:
        rt = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_token(body.refresh_token),
                RefreshToken.user_id == u.id,
            )
        )
        if rt and rt.revoked_at is None:
            rt.revoked_at = now_dt
    cleanup_expired_tokens(db)
    db.commit()


@router.get("/sessions")
def list_sessions(u: User = Depends(current_user), db: Session = Depends(get_db)):
    now_dt = datetime.now(timezone.utc)
    rows = db.scalars(
        select(RefreshToken)
        .where(
            RefreshToken.user_id == u.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now_dt,
        )
        .order_by(RefreshToken.id.desc())
    )
    return [
        {"id": r.id, "user_agent": r.user_agent, "created_at": r.created_at, "expires_at": r.expires_at}
        for r in rows
    ]


@router.delete("/sessions/{sid}", status_code=204)
def revoke_session(sid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(RefreshToken, sid)
    if not r or r.user_id != u.id:
        raise HTTPException(404, "Session not found")
    r.revoked_at = datetime.now(timezone.utc)
    db.commit()


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot_password", 5, 60))])
def forgot_password(body: ForgotPasswordIn, db: Session = Depends(get_db)):
    msg = {"message": "If an account with that email exists, a password reset link has been sent."}
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u or not u.is_active:
        return msg

    raw_token = secrets.token_urlsafe(32)
    exp = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.add(PasswordResetToken(user_id=u.id, token_hash=hash_token(raw_token), expires_at=exp))
    audit(db, u.id, "password_reset_requested")
    db.commit()

    reset_link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={raw_token}"
    sent = send_email(
        u.email,
        "SmartHire AI — Password Reset",
        f"Use this link within 30 minutes to reset your SmartHire AI password:\n\n{reset_link}\n",
    )
    if not sent:
        log.warning("SMTP not configured; password reset email was not sent for user_id=%s", u.id)
    return msg


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset_password", 10, 60))])
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    now_dt = datetime.now(timezone.utc)
    prt = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(body.token)))
    if not prt or prt.used_at is not None or aware(prt.expires_at) <= now_dt:
        raise HTTPException(400, "Invalid or expired password reset token")

    u = db.get(User, prt.user_id)
    if not u or not u.is_active:
        raise HTTPException(400, "Account unavailable")

    u.hashed_password = hash_password(body.new_password)
    prt.used_at = now_dt
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == u.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now_dt)
    )
    audit(db, u.id, "password_reset_completed")
    db.commit()
    return {"message": "Password reset successful. Please sign in with your new password."}


# ---- OAuth2 (Google & GitHub) ----
def _oauth_configured(provider: str) -> bool:
    if provider == "google":
        return bool(settings.google_client_id and settings.google_client_secret)
    if provider == "github":
        return bool(settings.github_client_id and settings.github_client_secret)
    return False


@router.get("/oauth/providers")
def oauth_providers():
    return {"google": _oauth_configured("google"), "github": _oauth_configured("github")}


@router.get("/oauth/{provider}/login")
def oauth_login(provider: Literal["google", "github"]):
    if not _oauth_configured(provider):
        raise HTTPException(503, f"{provider.title()} OAuth is not configured on this server")
    state = create_oauth_state(provider)
    redirect_uri = f"{settings.backend_url.rstrip('/')}/api/auth/oauth/{provider}/callback"

    if provider == "google":
        params = urlencode({
            "client_id": settings.google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        })
        return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")

    params = urlencode({
        "client_id": settings.github_client_id,
        "redirect_uri": redirect_uri,
        "scope": "read:user user:email",
        "state": state,
    })
    return RedirectResponse(f"https://github.com/login/oauth/authorize?{params}")


@router.get("/oauth/{provider}/callback")
def oauth_callback(
    provider: Literal["google", "github"],
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    frontend_login = f"{settings.frontend_url.rstrip('/')}/login"
    if error or not code or not state or not verify_oauth_state(state, provider):
        return RedirectResponse(f"{frontend_login}?oauth_error=invalid_state_or_denied")
    if not _oauth_configured(provider):
        return RedirectResponse(f"{frontend_login}?oauth_error=provider_not_configured")

    redirect_uri = f"{settings.backend_url.rstrip('/')}/api/auth/oauth/{provider}/callback"
    email: str | None = None
    full_name = ""

    try:
        if provider == "google":
            tok_res = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
                timeout=10,
            )
            tok_res.raise_for_status()
            access_tok = tok_res.json().get("access_token")
            info_res = httpx.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access_tok}"},
                timeout=10,
            )
            info_res.raise_for_status()
            info = info_res.json()
            if info.get("verified_email") is not False:
                email = info.get("email")
            full_name = info.get("name") or ""
        else:
            tok_res = httpx.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "client_id": settings.github_client_id,
                    "client_secret": settings.github_client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                timeout=10,
            )
            tok_res.raise_for_status()
            access_tok = tok_res.json().get("access_token")
            gh_headers = {"Authorization": f"Bearer {access_tok}", "Accept": "application/vnd.github+json"}
            user_res = httpx.get("https://api.github.com/user", headers=gh_headers, timeout=10)
            user_res.raise_for_status()
            gh_user = user_res.json()
            full_name = gh_user.get("name") or gh_user.get("login") or ""
            emails_res = httpx.get("https://api.github.com/user/emails", headers=gh_headers, timeout=10)
            emails_res.raise_for_status()
            emails = emails_res.json()
            primary = next((e for e in emails if e.get("primary") and e.get("verified")), None)
            verified = primary or next((e for e in emails if e.get("verified")), None)
            email = verified.get("email") if verified else None
    except Exception as e:
        log.warning("OAuth %s callback failed: %s", provider, e)
        return RedirectResponse(f"{frontend_login}?oauth_error=exchange_failed")

    if not email:
        return RedirectResponse(f"{frontend_login}?oauth_error=no_verified_email")

    u = db.scalar(select(User).where(User.email == email.lower()))
    if not u:
        u = User(
            email=email.lower(),
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            full_name=full_name[:120],
            role="candidate",
            auth_provider=provider,
        )
        db.add(u)
        db.flush()
        audit(db, u.id, "oauth_register", f"{provider}:{u.email}")
    elif not u.is_active:
        return RedirectResponse(f"{frontend_login}?oauth_error=account_disabled")

    session_data = _issue_session(db, u, request.headers.get("user-agent", ""))
    audit(db, u.id, "oauth_login", provider)
    db.commit()

    fragment = urlencode({
        "access_token": session_data["access_token"],
        "refresh_token": session_data["refresh_token"],
    })
    return RedirectResponse(f"{frontend_login}#{fragment}")


@router.get("/me")
def me(u: User = Depends(current_user)):
    return user_out(u)


@router.delete("/me", status_code=204)
def delete_account(u: User = Depends(current_user), db: Session = Depends(get_db)):
    """Right to erasure: removes the account and all resumes, interviews, evaluations, notifications and media."""
    from .interviews import purge_media
    from ..models import Interview
    for iv in db.scalars(select(Interview).where(Interview.user_id == u.id)):
        purge_media(iv.id)
    audit(db, u.id, "account_deleted")
    db.delete(u)
    db.commit()


def _is_demo_enabled() -> bool:
    return bool(settings.demo_login_enabled and settings.environment.strip().lower() != "production")


class DemoLoginIn(BaseModel):
    role: Literal["candidate", "recruiter", "admin"]


@router.get("/demo-status")
def demo_status():
    """Returns whether one-click local demo access is enabled (dev-only)."""
    return {"enabled": _is_demo_enabled()}


@router.post("/demo-login", dependencies=[Depends(rate_limit("demo_login", 30, 60))])
def demo_login(body: DemoLoginIn, request: Request, db: Session = Depends(get_db)):
    """Development-only one-click demo authentication. Never exposes passwords; disabled in production."""
    if not _is_demo_enabled():
        raise HTTPException(403, "Demo login is disabled in this environment")
    demo_accounts = {
        "candidate": ("candidate.demo@smarthire.local", "Demo Candidate", "candidate"),
        "recruiter": ("recruiter.demo@smarthire.local", "Demo Recruiter", "recruiter"),
        "admin": ("admin.demo@smarthire.local", "Demo Admin", "admin"),
    }
    email, full_name, role = demo_accounts[body.role]
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        u = User(
            email=email,
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            full_name=full_name,
            role=role,
            auth_provider="local",
            is_active=True,
            email_verified=True,
        )
        db.add(u)
        db.flush()
    if not u.is_active:
        raise HTTPException(403, "Demo account is disabled")
    session_data = _issue_session(db, u, request.headers.get("user-agent", ""))
    audit(db, u.id, "demo_login", role)
    db.commit()
    return session_data


class RecruiterRequestIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    organization: str = Field(min_length=2, max_length=160)
    note: str = Field(default="", max_length=500)


@router.post("/recruiter-request", status_code=201, dependencies=[Depends(rate_limit("recruiter_request", 5, 60))])
def request_recruiter_access(body: RecruiterRequestIn, db: Session = Depends(get_db)):
    """Submits a recruiter access request for administrator review instead of direct self-elevation."""
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists. Contact an administrator for role changes.")
    detail = f"{email} | {body.full_name.strip()} | {body.organization.strip()} | {body.note.strip()}"
    audit(db, None, "recruiter_access_request", detail[:240])
    admins = db.scalars(select(User).where(User.role == "admin", User.is_active.is_(True))).all()
    for adm in admins:
        db.add(
            Notification(
                user_id=adm.id,
                kind="recruiter_request",
                title="Recruiter Access Request",
                body=f"{body.full_name.strip()} ({email}) from {body.organization.strip()} requested recruiter access.",
            )
        )
    db.commit()
    return {"message": "Recruiter access request submitted. An administrator will review and provision your account."}
