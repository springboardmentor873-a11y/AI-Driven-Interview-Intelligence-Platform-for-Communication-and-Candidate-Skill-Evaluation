
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.schemas.ai_config import (
    AIConfigurationUpdate,
    AIConfigurationResponse,
)

from app.core.dependencies import require_role
from app.db.database import get_db

from app.models.user import User
from app.models.activity_log import ActivityLog
from app.models.resume import Resume
from app.models.interview import InterviewSession
from app.models.interview_evaluation import InterviewEvaluation
from app.models.platform_setting import PlatformSetting
from app.models.recruiter_candidate_assignment import RecruiterCandidateAssignment

from app.schemas.platform_setting import (
    PlatformSettingUpdate,
    PlatformSettingResponse,
)

from app.schemas.admin import (
    AdminUserResponse,
    AdminUserStatusUpdate,
    AdminPlatformAnalytics
)
from app.schemas.activity import AdminActivityResponse
from app.schemas.recruiter_assignment import (
    RecruiterAssignmentCreate,
    RecruiterAssignmentResponse,
)


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)


# ==========================================
# 1. USER MANAGEMENT
# ==========================================

@router.get(
    "/users",
    response_model=list[AdminUserResponse]
)
def get_all_users(
    role: str | None = Query(
        default=None,
        pattern="^(job_seeker|recruiter|admin)$"
    ),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin"))
):
    query = db.query(User)

    if role:
        query = query.filter(User.role == role)

    users = query.order_by(User.created_at.desc()).all()

    return users


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserResponse
)
def update_user_status(
    user_id: int,
    data: AdminUserStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin"))
):
    target_user = db.query(User).filter(
        User.id == user_id
    ).first()

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if target_user.id == current_admin.id and not data.is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account"
        )

    if (
        target_user.role == "admin"
        and target_user.is_active
        and not data.is_active
    ):
        active_admin_count = db.query(User).filter(
            User.role == "admin",
            User.is_active.is_(True)
        ).count()

        if active_admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot deactivate the last active administrator"
            )

    if target_user.is_active == data.is_active:
        return target_user

    target_user.is_active = data.is_active

    activity = ActivityLog(
        user_id=current_admin.id,
        action=(
            "ACCOUNT_ACTIVATED"
            if data.is_active
            else "ACCOUNT_DEACTIVATED"
        ),
        details=f"Admin changed account status for {target_user.email}"
    )

    db.add(activity)
    db.commit()
    db.refresh(target_user)

    return target_user


# ==========================================
# 2. SYSTEM ACTIVITY MONITORING
# ==========================================

@router.get(
    "/activities",
    response_model=list[AdminActivityResponse]
)
def get_admin_activities(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin"))
):
    activities = (
        db.query(
            ActivityLog.id,
            ActivityLog.user_id,
            User.full_name.label("user_name"),
            User.email.label("user_email"),
            ActivityLog.action,
            ActivityLog.details,
            ActivityLog.created_at
        )
        .outerjoin(User, ActivityLog.user_id == User.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        AdminActivityResponse.model_validate(
            activity._mapping
        )
        for activity in activities
    ]


# ==========================================
# 3. PLATFORM-WIDE ANALYTICS
# ==========================================

@router.get(
    "/analytics",
    response_model=AdminPlatformAnalytics
)
def get_platform_analytics(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin"))
):
    # User statistics
    total_users = db.query(User).count()

    total_candidates = db.query(User).filter(
        User.role == "job_seeker"
    ).count()

    total_recruiters = db.query(User).filter(
        User.role == "recruiter"
    ).count()

    total_admins = db.query(User).filter(
        User.role == "admin"
    ).count()

    # Resume statistics
    total_resumes = db.query(Resume).count()

    # Interview statistics
    total_interviews = db.query(InterviewSession).count()

    completed_interviews = db.query(InterviewSession).filter(
        InterviewSession.status == "completed"
    ).count()

    active_interviews = db.query(InterviewSession).filter(
        InterviewSession.status == "active"
    ).count()

    # Evaluation statistics
    total_evaluations = db.query(InterviewEvaluation).count()

    average_overall_score = db.query(
        func.avg(InterviewEvaluation.overall_score)
    ).scalar()

    average_communication_score = db.query(
        func.avg(InterviewEvaluation.communication_score)
    ).scalar()

    average_technical_score = db.query(
        func.avg(InterviewEvaluation.technical_relevance_score)
    ).scalar()

    average_professionalism_score = db.query(
        func.avg(InterviewEvaluation.professionalism_score)
    ).scalar()

    return AdminPlatformAnalytics(
        total_users=total_users,
        total_candidates=total_candidates,
        total_recruiters=total_recruiters,
        total_admins=total_admins,
        total_resumes=total_resumes,
        total_interviews=total_interviews,
        completed_interviews=completed_interviews,
        active_interviews=active_interviews,
        total_evaluations=total_evaluations,

        average_overall_score=(
            float(average_overall_score)
            if average_overall_score is not None else None
        ),

        average_communication_score=(
            float(average_communication_score)
            if average_communication_score is not None else None
        ),

        average_technical_score=(
            float(average_technical_score)
            if average_technical_score is not None else None
        ),

        average_professionalism_score=(
            float(average_professionalism_score)
            if average_professionalism_score is not None else None
        )
    )
# ==========================================
# 4. PLATFORM SETTINGS
# ==========================================

def get_or_create_platform_settings(db: Session):
    setting = db.query(PlatformSetting).filter(
        PlatformSetting.id == 1
    ).first()

    if setting is None:
        setting = PlatformSetting(
            id=1,
            max_resume_size_mb=5,
            allowed_resume_extensions="pdf,docx",
        )

        db.add(setting)
        db.commit()
        db.refresh(setting)

    return setting


@router.get(
    "/settings",
    response_model=PlatformSettingResponse,
)
def get_platform_settings(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    return get_or_create_platform_settings(db)


@router.put(
    "/settings",
    response_model=PlatformSettingResponse,
)
def update_platform_settings(
    data: PlatformSettingUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    extensions = sorted({
        extension.strip().lower().lstrip(".")
        for extension in data.allowed_resume_extensions
    })

    if not extensions or any(
        extension not in {"pdf", "docx"}
        for extension in extensions
    ):
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX formats are supported",
        )

    setting = get_or_create_platform_settings(db)

    setting.max_resume_size_mb = data.max_resume_size_mb
    setting.allowed_resume_extensions = ",".join(extensions)
    setting.updated_by = current_admin.id

    db.commit()
    db.refresh(setting)

    return setting


# ==========================================
# 5. AI CONFIGURATION
# ==========================================

@router.get(
    "/ai-config",
    response_model=AIConfigurationResponse,
)
def get_ai_configuration(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    setting = get_or_create_platform_settings(db)

    return AIConfigurationResponse(
        ai_resume_extraction_enabled=setting.ai_resume_extraction_enabled,
        provider="Groq",
        model="openai/gpt-oss-20b",
        api_key_configured=bool(settings.GROQ_API_KEY),
    )


@router.put(
    "/ai-config",
    response_model=AIConfigurationResponse,
)
def update_ai_configuration(
    data: AIConfigurationUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    setting = get_or_create_platform_settings(db)

    setting.ai_resume_extraction_enabled = (
        data.ai_resume_extraction_enabled
    )
    setting.updated_by = current_admin.id

    activity = ActivityLog(
        user_id=current_admin.id,
        action="AI_CONFIGURATION_UPDATED",
        details=(
            "AI resume extraction "
            + (
                "enabled"
                if data.ai_resume_extraction_enabled
                else "disabled"
            )
        ),
    )

    db.add(activity)
    db.commit()
    db.refresh(setting)

    return AIConfigurationResponse(
        ai_resume_extraction_enabled=setting.ai_resume_extraction_enabled,
        provider="Groq",
        model="openai/gpt-oss-20b",
        api_key_configured=bool(settings.GROQ_API_KEY),
    )



# ==========================================
# 6. RECRUITER-CANDIDATE ASSIGNMENTS
# ==========================================

@router.post(
    "/assignments",
    response_model=RecruiterAssignmentResponse,
    status_code=201,
)
def create_recruiter_assignment(
    data: RecruiterAssignmentCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    recruiter = db.query(User).filter(
        User.id == data.recruiter_id
    ).first()

    if recruiter is None or recruiter.role != "recruiter":
        raise HTTPException(
            status_code=400,
            detail="Invalid recruiter account",
        )

    if not recruiter.is_active:
        raise HTTPException(
            status_code=400,
            detail="Recruiter account is inactive",
        )

    candidate = db.query(User).filter(
        User.id == data.candidate_id
    ).first()

    if candidate is None or candidate.role != "job_seeker":
        raise HTTPException(
            status_code=400,
            detail="Invalid candidate account",
        )

    if not candidate.is_active:
        raise HTTPException(
            status_code=400,
            detail="Candidate account is inactive",
        )

    existing = db.query(RecruiterCandidateAssignment).filter(
        RecruiterCandidateAssignment.recruiter_id == data.recruiter_id,
        RecruiterCandidateAssignment.candidate_id == data.candidate_id,
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This candidate is already assigned to this recruiter",
        )

    assignment = RecruiterCandidateAssignment(
        recruiter_id=data.recruiter_id,
        candidate_id=data.candidate_id,
        assigned_by=current_admin.id,
    )

    db.add(assignment)

    db.add(ActivityLog(
        user_id=current_admin.id,
        action="CANDIDATE_ASSIGNED_TO_RECRUITER",
        details=(
            f"Assigned candidate {candidate.id} "
            f"to recruiter {recruiter.id}"
        ),
    ))

    db.commit()
    db.refresh(assignment)

    return assignment


@router.get(
    "/assignments",
    response_model=list[RecruiterAssignmentResponse],
)
def get_recruiter_assignments(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    return (
        db.query(RecruiterCandidateAssignment)
        .order_by(RecruiterCandidateAssignment.created_at.desc())
        .all()
    )


@router.delete("/assignments/{assignment_id}")
def delete_recruiter_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role("admin")),
):
    assignment = db.query(RecruiterCandidateAssignment).filter(
        RecruiterCandidateAssignment.id == assignment_id
    ).first()

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Assignment not found",
        )

    details = (
        f"Removed assignment {assignment.id}: "
        f"candidate {assignment.candidate_id}, "
        f"recruiter {assignment.recruiter_id}"
    )

    db.delete(assignment)

    db.add(ActivityLog(
        user_id=current_admin.id,
        action="CANDIDATE_RECRUITER_ASSIGNMENT_REMOVED",
        details=details,
    ))

    db.commit()

    return {"message": "Recruiter-candidate assignment removed successfully"}
