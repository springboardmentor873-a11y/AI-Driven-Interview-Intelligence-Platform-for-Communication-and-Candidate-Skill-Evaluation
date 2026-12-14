
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.database import get_db
from app.models import (
    User,
    UserSession,
    InterviewSession,
    Job,
    Application,
)
from app.dependencies import require_roles


router = APIRouter(
    prefix="/api/admin/activity",
    tags=["Admin - Platform Activity"]
)


# --------------------------------------------------
# 1. LOGIN SESSIONS
# --------------------------------------------------

@router.get("/login-sessions")
def get_login_sessions(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0)
):
    now = datetime.now(timezone.utc)

    results = (
        db.query(
            UserSession.id,
            UserSession.user_id,
            User.full_name,
            User.email,
            User.role,
            UserSession.created_at,
            UserSession.expires_at
        )
        .join(User, User.id == UserSession.user_id)
        .order_by(desc(UserSession.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )

    total_sessions = db.query(UserSession).count()

    active_sessions = (
        db.query(UserSession)
        .filter(UserSession.expires_at > now)
        .count()
    )

    return {
        "total_sessions": total_sessions,
        "active_sessions": active_sessions,
        "sessions": [
            {
                "session_id": row.id,
                "user_id": row.user_id,
                "full_name": row.full_name,
                "email": row.email,
                "role": row.role,
                "login_time": row.created_at,
                "expires_at": row.expires_at
            }
            for row in results
        ]
    }


# --------------------------------------------------
# 2. PLATFORM ACTIVITY OVERVIEW
# --------------------------------------------------

@router.get("/overview")
def get_activity_overview(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    total_login_sessions = db.query(UserSession).count()

    total_interviews = db.query(InterviewSession).count()

    total_jobs = db.query(Job).count()

    total_applications = db.query(Application).count()

    return {
        "total_login_sessions": total_login_sessions,
        "total_interviews": total_interviews,
        "total_jobs": total_jobs,
        "total_applications": total_applications
    }


# --------------------------------------------------
# 3. RECENT PLATFORM ACTIVITIES
# --------------------------------------------------

@router.get("/recent-activities")
def get_recent_activities(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0)
):
    fetch_limit = limit + offset

    activities = []

    # LOGIN ACTIVITIES

    login_records = (
        db.query(
            UserSession.id,
            UserSession.user_id,
            User.full_name,
            User.email,
            User.role,
            UserSession.created_at
        )
        .join(User, User.id == UserSession.user_id)
        .order_by(desc(UserSession.created_at))
        .limit(fetch_limit)
        .all()
    )

    for row in login_records:
        activities.append({
            "activity_id": f"login-{row.id}",
            "activity_type": "Login",
            "user_id": row.user_id,
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
            "details": "User logged into the platform",
            "status": "successful",
            "activity_time": row.created_at
        })

    # INTERVIEW ACTIVITIES

    interview_records = (
        db.query(
            InterviewSession.id,
            InterviewSession.candidate_id,
            InterviewSession.interview_type,
            InterviewSession.difficulty,
            InterviewSession.status,
            InterviewSession.started_at,
            InterviewSession.created_at,
            User.full_name,
            User.email,
            User.role
        )
        .join(
            User,
            User.id == InterviewSession.candidate_id
        )
        .order_by(desc(InterviewSession.started_at))
        .limit(fetch_limit)
        .all()
    )

    for row in interview_records:
        activities.append({
            "activity_id": f"interview-{row.id}",
            "activity_type": "Interview",
            "user_id": row.candidate_id,
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
            "details": (
                f"{row.interview_type} interview "
                f"({row.difficulty})"
            ),
            "status": row.status,
            "activity_time": row.started_at or row.created_at
        })

    # JOB POSTING ACTIVITIES

    job_records = (
        db.query(
            Job.id,
            Job.recruiter_id,
            Job.title,
            Job.status,
            Job.posted_at,
            User.full_name,
            User.email,
            User.role
        )
        .join(
            User,
            User.id == Job.recruiter_id
        )
        .order_by(desc(Job.posted_at))
        .limit(fetch_limit)
        .all()
    )

    for row in job_records:
        activities.append({
            "activity_id": f"job-{row.id}",
            "activity_type": "Job Posted",
            "user_id": row.recruiter_id,
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
            "details": row.title,
            "status": row.status,
            "activity_time": row.posted_at
        })

    # APPLICATION ACTIVITIES

    application_records = (
        db.query(
            Application.id,
            Application.candidate_id,
            Application.status,
            Application.applied_at,
            Job.title,
            User.full_name,
            User.email,
            User.role
        )
        .join(
            User,
            User.id == Application.candidate_id
        )
        .join(
            Job,
            Job.id == Application.job_id
        )
        .order_by(desc(Application.applied_at))
        .limit(fetch_limit)
        .all()
    )

    for row in application_records:
        activities.append({
            "activity_id": f"application-{row.id}",
            "activity_type": "Application",
            "user_id": row.candidate_id,
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
            "details": row.title,
            "status": row.status,
            "activity_time": row.applied_at
        })

    # SORT ALL ACTIVITIES BY DATE

    def get_sort_time(activity):
        activity_time = activity["activity_time"]

        if activity_time is None:
            return datetime.min.replace(tzinfo=timezone.utc)

        if activity_time.tzinfo is None:
            return activity_time.replace(tzinfo=timezone.utc)

        return activity_time

    activities.sort(
        key=get_sort_time,
        reverse=True
    )

    total_activities = (
        db.query(UserSession).count()
        + db.query(InterviewSession).count()
        + db.query(Job).count()
        + db.query(Application).count()
    )

    paginated_activities = activities[offset:offset + limit]

    return {
        "total_activities": total_activities,
        "limit": limit,
        "offset": offset,
        "activities": paginated_activities
    }
