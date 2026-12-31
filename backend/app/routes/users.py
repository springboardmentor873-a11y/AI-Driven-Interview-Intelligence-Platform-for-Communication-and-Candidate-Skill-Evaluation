import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User, UserRole, AccountStatus
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.session import UserSession
from app.models.role_audit import RoleChangeAuditLog
from app.models.admin_audit import AdminActionAuditLog, PasswordResetToken
from app.models.resume import Resume
from app.models.interview import InterviewSession
from app.models.job import JobApplication
from app.services.notification_service import NotificationService
from app.schemas.user import (
    UserResponse,
    UserUpdate,
    UserStatusUpdate,
    UserRoleUpdateRequest,
    RoleChangeAuditResponse,
    AdminUserCreate,
    AdminCreateAnyUserRequest,
    AdminEditUserRequest,
    PasswordResetCompleteRequest,
    AdminActionAuditResponse,
    RegistrationSuccessResponse,
)
from app.core.security import hash_password
from app.schemas.profile import (
    CandidateProfileUpdate,
    CandidateProfileResponse,
    RecruiterProfileUpdate,
    RecruiterProfileResponse,
)
from app.core.dependencies import (
    get_current_user,
    require_candidate,
    require_recruiter,
    require_admin,
    verify_resource_ownership,
)

router = APIRouter(prefix="/users", tags=["Users & Profiles"])


# =====================================================================
# 1. Common Authenticated User Endpoints (All Logged-in Users)
# =====================================================================

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get Current User Profile",
    description="Retrieve account details and domain-specific profile of the currently logged-in user.",
)
def read_current_user_profile(current_user: User = Depends(get_current_user)):
    """Retrieve details and domain profile of the currently logged-in user."""
    return current_user


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update Personal Account Details",
    description="Update personal details (name, email, phone). Security Note: Users cannot alter their assigned role.",
)
def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update core personal account details.
    Security: Users cannot change their own role to Admin through this endpoint.
    """
    if user_update.email and user_update.email.lower() != current_user.email:
        existing = db.query(User).filter(User.email == user_update.email.lower()).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This email address is already in use by another account.",
            )
        current_user.email = user_update.email.lower()

    if user_update.full_name is not None:
        current_user.full_name = user_update.full_name

    if user_update.phone_number is not None:
        current_user.phone_number = user_update.phone_number

    db.commit()
    db.refresh(current_user)
    return current_user


# =====================================================================
# 2. Candidate Role Specific Endpoints (Candidate / Admin)
# =====================================================================

@router.get(
    "/me/candidate-profile",
    response_model=CandidateProfileResponse,
    summary="Get Candidate Profile",
    description="Retrieve the domain-specific profile for the authenticated candidate.",
)
def get_candidate_profile(
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Retrieve candidate profile (headline, skills, experience, portfolio links)."""
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.put(
    "/me/candidate-profile",
    response_model=CandidateProfileResponse,
    summary="Update Candidate Profile",
    description="Update candidate-specific profile details (headline, skills, experience, links).",
)
def update_candidate_profile(
    profile_data: CandidateProfileUpdate,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Update candidate-specific profile (headline, skills, experience, links)."""
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)

    update_dict = profile_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


# =====================================================================
# 3. Recruiter Role Specific Endpoints (Recruiter / Admin)
# =====================================================================

@router.get(
    "/me/recruiter-profile",
    response_model=RecruiterProfileResponse,
    summary="Get Recruiter Profile",
    description="Retrieve recruiter-specific profile (company name, website, designation).",
)
def get_recruiter_profile(
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """Retrieve recruiter-specific profile details."""
    profile = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == current_user.id).first()
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.put(
    "/me/recruiter-profile",
    response_model=RecruiterProfileResponse,
    summary="Update Recruiter Profile",
    description="Update recruiter company name, designation, website, and company bio.",
)
def update_recruiter_profile(
    profile_data: RecruiterProfileUpdate,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """Update recruiter company and professional metadata."""
    profile = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == current_user.id).first()
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id)
        db.add(profile)

    update_dict = profile_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.get(
    "/candidates",
    response_model=List[UserResponse],
    summary="Search & List Candidates",
    description="Recruiter / Admin access to discover active candidates with resumes and profiles.",
)
def list_candidates(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by candidate name or email"),
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """Search and list registered candidates for recruiters."""
    query = db.query(User).filter(
        User.role == UserRole.CANDIDATE.value,
        User.account_status == AccountStatus.ACTIVE.value
    )
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            (User.full_name.ilike(search_filter)) | (User.email.ilike(search_filter))
        )
    return query.offset(skip).limit(limit).all()


@router.get(
    "/candidates/{candidate_id}",
    response_model=UserResponse,
    summary="View Candidate Details",
    description="Permitted view of a specific candidate's profile and resumes for authorized recruiters/admins.",
)
def get_candidate_details(
    candidate_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """Retrieve detailed candidate information for authorized recruiters and admins."""
    candidate = db.query(User).filter(
        User.id == candidate_id,
        User.role == UserRole.CANDIDATE.value,
        User.account_status == AccountStatus.ACTIVE.value
    ).first()
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or candidate account is not active.",
        )
    return candidate


# =====================================================================
# 4. Administrator Role Endpoints (Admin Only)
# =====================================================================

@router.get(
    "/admin/stats",
    summary="Platform User Statistics",
    description="Administrative metrics showing user counts categorized by role and account status.",
)
def get_platform_stats_admin(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Administrative metrics: user counts by role and account status."""
    total_users = db.query(User).count()
    total_candidates = db.query(User).filter(User.role == UserRole.CANDIDATE.value).count()
    total_recruiters = db.query(User).filter(User.role == UserRole.RECRUITER.value).count()
    total_admins = db.query(User).filter(User.role == UserRole.ADMIN.value).count()
    active_users = db.query(User).filter(User.account_status == AccountStatus.ACTIVE.value).count()
    suspended_users = db.query(User).filter(User.account_status == AccountStatus.SUSPENDED.value).count()
    inactive_users = db.query(User).filter(User.account_status != AccountStatus.ACTIVE.value).count()

    return {
        "status": "success",
        "data": {
            "total_users": total_users,
            "candidates": total_candidates,
            "recruiters": total_recruiters,
            "admins": total_admins,
            "active_users": active_users,
            "inactive_users": inactive_users,
            "suspended_users": suspended_users,
        }
    }


def _log_admin_action(
    db: Session,
    admin_id: Optional[str],
    target_user_id: Optional[str],
    action: str,
    details: str,
) -> None:
    db.add(AdminActionAuditLog(
        admin_id=admin_id,
        target_user_id=target_user_id,
        action=action,
        details=details,
    ))


def _attach_last_login(db: Session, users: List[User]) -> List[User]:
    if not users:
        return users
    ids = [u.id for u in users]
    rows = (
        db.query(UserSession.user_id, func.max(UserSession.created_at))
        .filter(UserSession.user_id.in_(ids))
        .group_by(UserSession.user_id)
        .all()
    )
    last_map = {uid: ts for uid, ts in rows}
    for u in users:
        setattr(u, "last_login_at", last_map.get(u.id))
    return users


@router.get(
    "/admin/users",
    response_model=List[UserResponse],
    summary="Admin User Management: List All Users",
    description="Full administrative overview of all registered accounts with search (name, email, role) and role filtering.",
)
def get_all_users_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    role: Optional[str] = Query(None, description="Filter by role: candidate, recruiter, admin"),
    search: Optional[str] = Query(None, description="Search users by name, email, or role"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Administrative overview of all platform users with optional search (name, email, role) & role filter."""
    query = db.query(User)
    if role and role.strip().lower() != "all":
        role_val = role.strip().lower()
        if role_val not in (UserRole.CANDIDATE.value, UserRole.RECRUITER.value, UserRole.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role filter '{role}'. Allowed values: candidate, recruiter, admin.",
            )
        query = query.filter(User.role == role_val)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.role.ilike(term),
            )
        )
    users = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
    return _attach_last_login(db, users)


@router.get(
    "/admin/users/{user_id}",
    response_model=UserResponse,
    summary="Admin Inspection: Get User by ID",
    description="Administrative inspection of any registered user account on the platform.",
)
def get_user_by_id_admin(
    user_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin inspection: Retrieve full details for any user account on the platform."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )
    return _attach_last_login(db, [user])[0]


@router.post(
    "/admin/users",
    response_model=RegistrationSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin User Management: Create New User",
    description="Allows an Admin to create a Candidate, Recruiter, or Admin account with strong password enforcement and audit logging.",
)
def create_user_admin(
    user_in: AdminCreateAnyUserRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create a new user of any role (never returns plaintext password)."""
    email_norm = user_in.email.lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with email '{email_norm}' already exists.",
        )

    user = User(
        full_name=user_in.full_name,
        email=email_norm,
        phone_number=user_in.phone_number,
        hashed_password=hash_password(user_in.password),
        role=user_in.role.value,
        account_status=user_in.account_status.value,
    )
    db.add(user)
    db.flush()

    if user.role == UserRole.CANDIDATE.value:
        db.add(CandidateProfile(user_id=user.id))
    elif user.role == UserRole.RECRUITER.value:
        db.add(RecruiterProfile(user_id=user.id))

    _log_admin_action(
        db,
        admin_id=current_user.id,
        target_user_id=user.id,
        action="user_created",
        details=f"Created user {user.email} with role={user.role}, status={user.account_status}.",
    )
    db.commit()
    db.refresh(user)
    return RegistrationSuccessResponse(
        status="success",
        message=f"User account created successfully as {user.role.capitalize()}.",
        user=user,
    )


@router.put(
    "/admin/users/{user_id}",
    response_model=UserResponse,
    summary="Admin User Management: Edit User Profile Details",
    description="Allows an Admin to edit name, email, phone, and domain profile metadata without modifying role privileges.",
)
def edit_user_profile_admin(
    user_id: str,
    payload: AdminEditUserRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Edit user profile details. Role changes must go through PATCH /admin/users/{user_id}/role."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    changes = []
    if payload.email is not None:
        new_email = str(payload.email).strip().lower()
        if new_email != user.email:
            if db.query(User).filter(User.email == new_email).first():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Email '{new_email}' is already in use.",
                )
            changes.append(f"email: {user.email} -> {new_email}")
            user.email = new_email

    if payload.full_name is not None and payload.full_name.strip():
        clean_name = payload.full_name.strip()
        if clean_name != user.full_name:
            changes.append(f"full_name: {user.full_name} -> {clean_name}")
            user.full_name = clean_name

    if payload.phone_number is not None:
        clean_phone = payload.phone_number.strip() or None
        if clean_phone != user.phone_number:
            changes.append("phone_number updated")
            user.phone_number = clean_phone

    if payload.headline is not None and user.role == UserRole.CANDIDATE.value:
        cp = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if not cp:
            cp = CandidateProfile(user_id=user.id)
            db.add(cp)
        cp.headline = payload.headline.strip()
        changes.append("candidate headline updated")

    if (payload.company_name is not None or payload.designation is not None) and user.role == UserRole.RECRUITER.value:
        rp = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == user.id).first()
        if not rp:
            rp = RecruiterProfile(user_id=user.id)
            db.add(rp)
        if payload.company_name is not None:
            rp.company_name = payload.company_name.strip()
        if payload.designation is not None:
            rp.designation = payload.designation.strip()
        changes.append("recruiter profile updated")

    if changes:
        _log_admin_action(
            db,
            admin_id=current_user.id,
            target_user_id=user.id,
            action="profile_updated",
            details="; ".join(changes),
        )
    db.commit()
    db.refresh(user)
    return _attach_last_login(db, [user])[0]


@router.post(
    "/admin/users/{user_id}/password-reset",
    summary="Admin Security: Initiate Secure Password Reset",
    description="Creates a hashed one-time reset token (30-min expiry), revokes active sessions, and logs the action. Never stores or exposes plaintext passwords.",
)
def initiate_password_reset_admin(
    user_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)

    db.add(PasswordResetToken(
        user_id=user.id,
        initiated_by_admin_id=current_user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    ))

    # Revoke active sessions immediately for security
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    _log_admin_action(
        db,
        admin_id=current_user.id,
        target_user_id=user.id,
        action="password_reset_initiated",
        details=f"One-time password reset token issued (expires {expires_at.isoformat()}). Active sessions revoked.",
    )
    try:
        NotificationService.create(
            db=db,
            user_id=user.id,
            notification_type="system",
            title="Password Reset Initiated",
            message="An administrator initiated a secure password reset for your account. Use the provided one-time token within 30 minutes.",
            action_url="/login",
            commit=False,
        )
    except Exception:
        pass
    db.commit()

    return {
        "status": "success",
        "user_id": user.id,
        "email": user.email,
        "expires_at": expires_at.isoformat(),
        "reset_token": raw_token,
        "message": "One-time password reset token generated (30 min expiry). Share securely with the user; plaintext passwords are never stored or displayed.",
    }


@router.post(
    "/admin/users/{user_id}/complete-password-reset",
    summary="Complete Secure Password Reset Using One-Time Token",
    description="Validates the hashed one-time reset token, enforces password strength, updates bcrypt hash, and records the audit entry.",
)
def complete_password_reset_admin(
    user_id: str,
    payload: PasswordResetCompleteRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    reset_row = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.token_hash == token_hash,
        )
        .first()
    )
    if not reset_row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid password reset token.")
    if reset_row.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This password reset token has already been used.")

    now = datetime.now(timezone.utc)
    exp = reset_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This password reset token has expired.")

    user.hashed_password = hash_password(payload.new_password)
    reset_row.used_at = now
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    _log_admin_action(
        db,
        admin_id=current_user.id,
        target_user_id=user.id,
        action="password_reset_completed",
        details="Password updated via verified one-time reset token. Active sessions revoked.",
    )
    db.commit()
    return {"status": "success", "message": "Password reset completed securely. User must sign in with the new password."}


@router.get(
    "/admin/users/{user_id}/activity",
    summary="Admin User Detail: Profile & Activity History",
    description="Returns complete user details, registration/last-login timestamps, summary counts, and chronological activity history.",
)
def get_user_activity_admin(
    user_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id)
        .order_by(UserSession.created_at.desc())
        .limit(20)
        .all()
    )
    last_login = sessions[0].created_at.isoformat() if sessions and sessions[0].created_at else None

    resumes = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.uploaded_at.desc()).all()
    interviews = db.query(InterviewSession).filter(InterviewSession.user_id == user.id).order_by(InterviewSession.created_at.desc()).all()
    applications = db.query(JobApplication).filter(JobApplication.user_id == user.id).order_by(JobApplication.applied_at.desc()).all()
    role_logs = (
        db.query(RoleChangeAuditLog)
        .filter(RoleChangeAuditLog.affected_user_id == user.id)
        .order_by(RoleChangeAuditLog.created_at.desc())
        .all()
    )
    action_logs = (
        db.query(AdminActionAuditLog)
        .filter(AdminActionAuditLog.target_user_id == user.id)
        .order_by(AdminActionAuditLog.created_at.desc())
        .all()
    )

    timeline = []
    for s in sessions:
        timeline.append({
            "type": "login",
            "title": "User Login Session",
            "detail": f"IP: {s.ip_address or 'Unknown'} | Active: {s.is_active}",
            "timestamp": s.created_at.isoformat() if s.created_at else None,
        })
    for r in resumes:
        timeline.append({
            "type": "resume",
            "title": "Resume Uploaded",
            "detail": f"{r.original_filename} (ATS: {r.ats_score or 0}/100)",
            "timestamp": r.uploaded_at.isoformat() if r.uploaded_at else None,
        })
    for iv in interviews:
        timeline.append({
            "type": "interview",
            "title": f"Mock Interview ({iv.status})",
            "detail": f"{iv.role_title or 'Interview'} | {iv.interview_type or ''}",
            "timestamp": iv.created_at.isoformat() if iv.created_at else None,
        })
    for al in action_logs:
        adm = db.query(User).filter(User.id == al.admin_id).first() if al.admin_id else None
        timeline.append({
            "type": "admin_action",
            "title": f"Admin Action: {al.action.replace('_', ' ').title()}",
            "detail": f"{al.details} (by {adm.full_name if adm else 'System'})",
            "timestamp": al.created_at.isoformat() if al.created_at else None,
        })
    for rl in role_logs:
        adm = db.query(User).filter(User.id == rl.admin_id).first() if rl.admin_id else None
        timeline.append({
            "type": "role_change",
            "title": "Role Changed",
            "detail": f"{rl.previous_role} -> {rl.new_role} (by {adm.full_name if adm else 'System'})",
            "timestamp": rl.created_at.isoformat() if rl.created_at else None,
        })
    timeline.sort(key=lambda x: x["timestamp"] or "", reverse=True)

    cp = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    rp = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == user.id).first()

    return {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone_number": user.phone_number,
            "role": user.role,
            "account_status": user.account_status,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            "last_login_at": last_login,
            "headline": cp.headline if cp else None,
            "company_name": rp.company_name if rp else None,
            "designation": rp.designation if rp else None,
        },
        "counts": {
            "sessions": len(sessions),
            "resumes": len(resumes),
            "interviews": len(interviews),
            "applications": len(applications),
            "role_changes": len(role_logs),
            "admin_actions": len(action_logs),
        },
        "activity_timeline": timeline[:50],
    }


@router.get(
    "/admin/audit-logs",
    response_model=List[AdminActionAuditResponse],
    summary="Admin Audit: List All Administrative Actions",
    description="Returns unified audit records for user creation, edits, status changes, role changes, and password resets.",
)
def list_admin_action_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AdminActionAuditLog)
        .order_by(AdminActionAuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    out = []
    for log in logs:
        adm = db.query(User).filter(User.id == log.admin_id).first() if log.admin_id else None
        tgt = db.query(User).filter(User.id == log.target_user_id).first() if log.target_user_id else None
        out.append(AdminActionAuditResponse(
            id=log.id,
            admin_id=log.admin_id,
            admin_name=adm.full_name if adm else "System",
            admin_email=adm.email if adm else None,
            target_user_id=log.target_user_id,
            target_user_name=tgt.full_name if tgt else "Deleted User",
            target_user_email=tgt.email if tgt else None,
            action=log.action,
            details=log.details,
            created_at=log.created_at,
        ))
    return out


def _apply_secure_role_change(db: Session, admin_user: User, target_user: User, new_role_val: str) -> bool:
    """
    Applies a validated role transition with strict security invariants:
      1. Prevents users from changing their own role.
      2. Prevents removing/demoting the last active Admin account.
      3. Logs every role change in role_change_audit_logs.
      4. Revokes all active UserSession records so outdated JWTs cannot retain old permissions.
      5. Notifies the affected user in-app.
    Returns True if the role actually changed, False if unchanged.
    """
    allowed_roles = {UserRole.CANDIDATE.value, UserRole.RECRUITER.value, UserRole.ADMIN.value}
    if new_role_val not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{new_role_val}'. Allowed roles: candidate, recruiter, admin.",
        )

    if target_user.id == admin_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role.",
        )

    previous_role = target_user.role
    if previous_role == new_role_val:
        return False

    # Protect the last active Admin account from accidental removal/demotion
    if previous_role == UserRole.ADMIN.value and new_role_val != UserRole.ADMIN.value:
        active_admin_count = (
            db.query(User)
            .filter(
                User.role == UserRole.ADMIN.value,
                User.account_status == AccountStatus.ACTIVE.value,
            )
            .count()
        )
        if active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last active Admin account on the platform.",
            )

    target_user.role = new_role_val

    # Record immutable role change audit entry + unified admin action log
    db.add(RoleChangeAuditLog(
        admin_id=admin_user.id,
        affected_user_id=target_user.id,
        previous_role=previous_role,
        new_role=new_role_val,
    ))
    _log_admin_action(
        db,
        admin_id=admin_user.id,
        target_user_id=target_user.id,
        action="role_changed",
        details=f"Role changed from {previous_role} to {new_role_val}. Active sessions revoked.",
    )

    # Invalidate active auth sessions so outdated tokens cannot keep old role permissions
    db.query(UserSession).filter(
        UserSession.user_id == target_user.id,
        UserSession.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    # Notify affected user in-app
    try:
        NotificationService.create(
            db=db,
            user_id=target_user.id,
            notification_type="system",
            title="Account Role Updated",
            message=(
                f"Your SmartHire AI account role was changed from "
                f"{previous_role.title()} to {new_role_val.title()} by an administrator. "
                f"Please sign in again to refresh your permissions."
            ),
            action_url="/login",
            commit=False,
        )
    except Exception:
        pass

    return True


@router.patch(
    "/admin/users/{user_id}/role",
    response_model=UserResponse,
    summary="Admin Role Management: Change User Role",
    description="Securely changes a user's role with self-change guard, last-admin guard, audit logging, and session revocation.",
)
def update_user_role_admin(
    user_id: str,
    role_in: UserRoleUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint to update a registered user's role."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    _apply_secure_role_change(db, current_user, user, role_in.role.value)
    db.commit()
    db.refresh(user)
    return user


@router.get(
    "/admin/role-audit-logs",
    response_model=List[RoleChangeAuditResponse],
    summary="Admin Audit: List Role Change History",
    description="Returns recent administrative role change audit records.",
)
def list_role_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint listing recorded role transitions."""
    logs = (
        db.query(RoleChangeAuditLog)
        .order_by(RoleChangeAuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    results = []
    for log in logs:
        admin_u = db.query(User).filter(User.id == log.admin_id).first() if log.admin_id else None
        aff_u = db.query(User).filter(User.id == log.affected_user_id).first()
        results.append(RoleChangeAuditResponse(
            id=log.id,
            admin_id=log.admin_id,
            admin_name=admin_u.full_name if admin_u else "System",
            admin_email=admin_u.email if admin_u else None,
            affected_user_id=log.affected_user_id,
            affected_user_name=aff_u.full_name if aff_u else "Deleted User",
            affected_user_email=aff_u.email if aff_u else None,
            previous_role=log.previous_role,
            new_role=log.new_role,
            created_at=log.created_at,
        ))
    return results


@router.patch(
    "/admin/users/{user_id}/status",
    response_model=UserResponse,
    summary="Admin Control: Update Account Status & Role",
    description="Allows administrators to activate, deactivate, suspend users, or promote/demote roles.",
)
def update_user_status_admin(
    user_id: str,
    status_in: UserStatusUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin control: Activate/deactivate an account or change role."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # Prevent admin from deactivating their own administrative account
    if user.id == current_user.id and (
        status_in.account_status == AccountStatus.SUSPENDED or status_in.is_active is False
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate or suspend your own administrative account.",
        )

    previous_status = user.account_status
    if status_in.account_status is not None:
        # Prevent deactivating the last active Admin
        if (
            user.role == UserRole.ADMIN.value
            and status_in.account_status != AccountStatus.ACTIVE
            and user.account_status == AccountStatus.ACTIVE.value
        ):
            active_admins = db.query(User).filter(
                User.role == UserRole.ADMIN.value,
                User.account_status == AccountStatus.ACTIVE.value,
            ).count()
            if active_admins <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate or suspend the last active Admin account.",
                )
        user.account_status = status_in.account_status.value
    elif status_in.is_active is not None:
        user.account_status = AccountStatus.ACTIVE.value if status_in.is_active else AccountStatus.INACTIVE.value

    if user.account_status != previous_status:
        _log_admin_action(
            db,
            admin_id=current_user.id,
            target_user_id=user.id,
            action="status_changed",
            details=f"Account status changed from {previous_status} to {user.account_status}.",
        )
        if user.account_status != AccountStatus.ACTIVE.value:
            db.query(UserSession).filter(
                UserSession.user_id == user.id,
                UserSession.is_active.is_(True),
            ).update({"is_active": False}, synchronize_session=False)

    if status_in.role is not None:
        _apply_secure_role_change(db, current_user, user, status_in.role.value)

    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/admin/create-admin",
    response_model=RegistrationSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Authorized Admin Provisioning",
    description="Authorized endpoint: Allows an authenticated Admin to create a new Administrator account.",
)
def create_admin_user(
    admin_in: AdminUserCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Authorized Administrative Endpoint:
    Allows an existing Admin to provision a new Administrator account.
    Restricted: Unauthenticated or non-admin users receive 403 Forbidden.
    """
    existing_user = db.query(User).filter(User.email == admin_in.email.lower()).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with email '{admin_in.email}' already exists.",
        )

    user = User(
        full_name=admin_in.full_name,
        email=admin_in.email.lower(),
        phone_number=admin_in.phone_number,
        hashed_password=hash_password(admin_in.password),
        role=UserRole.ADMIN.value,
        account_status=AccountStatus.ACTIVE.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return RegistrationSuccessResponse(
        status="success",
        message="New Administrator account provisioned successfully.",
        user=user,
    )
