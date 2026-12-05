
from datetime import datetime, timezone
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from app.db.database import get_db
from app.models.user import User
from app.models.email_otp import EmailOTP
from app.models.activity_log import ActivityLog
from app.schemas.auth import (
    RegisterRequest,
    VerifyOTPRequest,
    LoginRequest,
    AdminLoginRequest,
    AuthResponse,
    TokenResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest
)
from app.services.otp_service import (
    generate_otp,
    hash_otp,
    otp_expiry,
    verify_otp
)
from app.services.email_service import send_otp_email
from app.core.security import create_access_token
from app.core.dependencies import get_current_user
from app.core.config import settings


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

password_hash = PasswordHash.recommended()


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=1)


# USER REGISTRATION
@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED
)
async def register_user(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    if data.role not in ["job_seeker", "recruiter"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    otp = generate_otp()

    new_user = User(
        full_name=data.full_name,
        email=email,
        hashed_password=password_hash.hash(data.password),
        role=data.role,
        is_verified=False
    )

    db.add(new_user)
    db.flush()

    new_otp = EmailOTP(
        user_id=new_user.id,
        otp_hash=hash_otp(otp),
        expires_at=otp_expiry(),
        is_used=False,
        attempts=0
    )

    db.add(new_otp)

    stage = "OTP email sending"

    try:
        await send_otp_email(email, otp)

        stage = "Database commit"
        db.commit()

    except Exception as exc:
        print(
            f"REGISTRATION FAILURE during {stage}: "
            f"{type(exc).__name__}",
            flush=True
        )

        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to complete registration or send verification email."
        )

    return {
        "message": "Registration successful. Please verify your email."
    }

# EMAIL OTP VERIFICATION
@router.post(
    "/verify-otp",
    response_model=AuthResponse
)
def verify_email_otp(
    data: VerifyOTPRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_verified:
        raise HTTPException(
            status_code=400,
            detail="Email already verified"
        )

    otp_record = db.query(EmailOTP).filter(
        EmailOTP.user_id == user.id,
        EmailOTP.is_used == False
    ).order_by(
        EmailOTP.created_at.desc()
    ).first()

    if not otp_record:
        raise HTTPException(status_code=400, detail="OTP not found")

    if otp_record.attempts >= 5:
        raise HTTPException(status_code=429, detail="Too many attempts")

    otp_record.attempts += 1
    expiry = otp_record.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        db.commit()
        raise HTTPException(status_code=400, detail="OTP expired")

    if not verify_otp(data.otp, otp_record.otp_hash):
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP")

    otp_record.is_used = True
    user.is_verified = True

    db.commit()

    return {"message": "Email verified successfully!"}


# EMAIL/PASSWORD LOGIN
@router.post(
    "/login",
    response_model=TokenResponse
)
def login_user(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not password_hash.verify(
        data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )
    if user.role != data.role:
        raise HTTPException(
            status_code=403,
            detail=f"This account is not registered as a {data.role.replace('_', ' ')}."
    )
    if not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email first"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated"
        )

    login_activity = ActivityLog(
        user_id=user.id,
        action="LOGIN",
        details="User logged in successfully"
    )

    db.add(login_activity)
    db.commit()

    token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": "Login successful"
    }

# ADMIN LOGIN
@router.post(
    "/admin-login",
    response_model=TokenResponse
)
def admin_login(
    data: AdminLoginRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not password_hash.verify(
        data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied. Admin account required."
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email first"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated"
        )

    db.add(ActivityLog(
        user_id=user.id,
        action="LOGIN",
        details="Admin logged in successfully"
    ))

    db.commit()

    token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": "Admin login successful"
    }
# GOOGLE OAUTH LOGIN
@router.post(
    "/google",
    response_model=TokenResponse
)
def google_login(
    data: GoogleLoginRequest,
    db: Session = Depends(get_db)
):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=503,
            detail="Google login is not configured"
        )

    try:
        id_info = id_token.verify_oauth2_token(
            data.credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID
        )
    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid Google credential"
        )

    if id_info.get("iss") not in [
        "accounts.google.com",
        "https://accounts.google.com"
    ]:
        raise HTTPException(
            status_code=401,
            detail="Invalid Google token issuer"
        )

    if id_info.get("email_verified") is not True:
        raise HTTPException(
            status_code=403,
            detail="Google email is not verified"
        )

    email = id_info.get("email", "").lower().strip()
    full_name = id_info.get("name", "").strip()

    if not email or not full_name:
        raise HTTPException(
            status_code=400,
            detail="Google account information is incomplete"
        )

    user = db.query(User).filter(
        User.email == email
    ).first()

    if user:
        if not user.is_verified:
            raise HTTPException(
                status_code=403,
                detail="Please verify your email using the existing login method first"
            )
    else:
        user = User(
            full_name=full_name,
            email=email,
            hashed_password=password_hash.hash(
                secrets.token_urlsafe(32)
            ),
            role="job_seeker",
            is_verified=True,
            is_active=True
        )

        db.add(user)
        db.flush()

    if not user.is_active:
        db.rollback()
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated"
        )

    db.add(ActivityLog(
        user_id=user.id,
        action="LOGIN",
        details="User logged in using Google OAuth"
    ))

    try:
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Google login could not be completed"
        )

    token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "message": "Google login successful"
    }


# FORGOT PASSWORD
@router.post(
    "/forgot-password",
    response_model=AuthResponse
)
async def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    user = db.query(User).filter(
        User.email == email,
        User.is_verified == True
    ).first()

    if not user:
        return {
            "message": "If the account exists, a password reset OTP has been sent."
        }

    otp = generate_otp()

    db.query(EmailOTP).filter(
        EmailOTP.user_id == user.id,
        EmailOTP.is_used == False
    ).update(
        {"is_used": True},
        synchronize_session=False
    )

    new_otp = EmailOTP(
        user_id=user.id,
        otp_hash=hash_otp(otp),
        expires_at=otp_expiry(),
        is_used=False,
        attempts=0
    )

    db.add(new_otp)

    try:
        await send_otp_email(email, otp)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Unable to send password reset email."
        )

    return {
        "message": "If the account exists, a password reset OTP has been sent."
    }


# RESET PASSWORD
@router.post(
    "/reset-password",
    response_model=AuthResponse
)
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower().strip()

    user = db.query(User).filter(
        User.email == email,
        User.is_verified == True
    ).first()

    if not user:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset OTP"
        )

    otp_record = db.query(EmailOTP).filter(
        EmailOTP.user_id == user.id,
        EmailOTP.is_used == False
    ).order_by(
        EmailOTP.created_at.desc()
    ).first()

    if not otp_record:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset OTP"
        )

    if otp_record.attempts >= 5:
        raise HTTPException(
            status_code=429,
            detail="Too many OTP attempts"
        )

    expiry = otp_record.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        otp_record.is_used = True
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Reset OTP expired"
        )

    otp_record.attempts += 1

    if not verify_otp(data.otp, otp_record.otp_hash):
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Invalid reset OTP"
        )

    user.hashed_password = password_hash.hash(data.new_password)
    otp_record.is_used = True

    db.commit()

    return {
        "message": "Password reset successful. Please login with your new password."
    }


# PROTECTED USER PROFILE
@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "role": current_user.role,
        "is_verified": current_user.is_verified,
        "created_at": current_user.created_at
    }
