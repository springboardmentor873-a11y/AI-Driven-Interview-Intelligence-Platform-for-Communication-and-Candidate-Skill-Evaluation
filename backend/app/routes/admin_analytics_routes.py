
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import (
    User,
    UserSession,
    Job,
    Application,
    InterviewSession,
)
from app.dependencies import require_roles


router = APIRouter(
    prefix="/api/admin/analytics",
    tags=["Admin - Platform Analytics"]
)


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def apply_date_filter(query, column, start_dt, end_dt):
    if start_dt:
        query = query.filter(column >= start_dt)

    if end_dt:
        query = query.filter(column < end_dt)

    return query


def get_grouped_counts(db, model, date_column, filters=None):
    query = db.query(
        func.date(date_column).label("activity_date"),
        func.count().label("total")
    )

    query = query.select_from(model)

    if filters:
        query = apply_date_filter(
            query,
            date_column,
            filters["start_dt"],
            filters["end_dt"]
        )

    results = (
        query
        .group_by(func.date(date_column))
        .order_by(func.date(date_column))
        .all()
    )

    return {
        row.activity_date.isoformat(): row.total
        for row in results
        if row.activity_date is not None
    }


def get_distribution(db, model, column, date_column, filters=None):
    query = db.query(
        column.label("category"),
        func.count().label("total")
    ).select_from(model)

    if filters:
        query = apply_date_filter(
            query,
            date_column,
            filters["start_dt"],
            filters["end_dt"]
        )

    results = query.group_by(column).all()

    return [
        {
            "name": str(row.category or "Unknown"),
            "value": row.total
        }
        for row in results
    ]


# --------------------------------------------------
# PLATFORM ANALYTICS OVERVIEW
# --------------------------------------------------

@router.get("/overview")
def get_platform_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):

    # Validate date range

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date."
        )

    start_dt = (
        datetime.combine(
            start_date,
            time.min,
            tzinfo=timezone.utc
        )
        if start_date else None
    )

    end_dt = (
        datetime.combine(
            end_date + timedelta(days=1),
            time.min,
            tzinfo=timezone.utc
        )
        if end_date else None
    )

    filters = {
        "start_dt": start_dt,
        "end_dt": end_dt
    }

    # --------------------------------------------------
    # 1. OVERVIEW STATISTICS
    # --------------------------------------------------

    total_users = apply_date_filter(
        db.query(User).filter(User.role.in_(["candidate", "recruiter", "admin"])),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    total_candidates = apply_date_filter(
        db.query(User).filter(User.role == "candidate"),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    total_recruiters = apply_date_filter(
        db.query(User).filter(User.role == "recruiter"),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    total_admins = apply_date_filter(
        db.query(User).filter(User.role == "admin"),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    active_users = apply_date_filter(
        db.query(User).filter(User.is_active.is_(True)),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    inactive_users = apply_date_filter(
        db.query(User).filter(User.is_active.is_(False)),
        User.created_at,
        start_dt,
        end_dt
    ).count()

    total_jobs = apply_date_filter(
        db.query(Job),
        Job.posted_at,
        start_dt,
        end_dt
    ).count()

    total_applications = apply_date_filter(
        db.query(Application),
        Application.applied_at,
        start_dt,
        end_dt
    ).count()

    total_interviews = apply_date_filter(
        db.query(InterviewSession),
        InterviewSession.created_at,
        start_dt,
        end_dt
    ).count()

    total_login_sessions = apply_date_filter(
        db.query(UserSession),
        UserSession.created_at,
        start_dt,
        end_dt
    ).count()

    # Unexpired sessions are not necessarily currently active users.

    now = datetime.now(timezone.utc)

    unexpired_sessions = (
        apply_date_filter(
            db.query(UserSession).filter(UserSession.expires_at > now),
            UserSession.created_at,
            start_dt,
            end_dt
        ).count()
    )

    # --------------------------------------------------
    # 2. USER DISTRIBUTION
    # --------------------------------------------------

    user_distribution = get_distribution(
        db,
        User,
        User.role,
        User.created_at,
        filters
    )

    # --------------------------------------------------
    # 3. JOB DISTRIBUTION
    # --------------------------------------------------

    job_status_distribution = get_distribution(
        db,
        Job,
        Job.status,
        Job.posted_at,
        filters
    )

    employment_type_distribution = get_distribution(
        db,
        Job,
        Job.employment_type,
        Job.posted_at,
        filters
    )

    # --------------------------------------------------
    # 4. APPLICATION DISTRIBUTION
    # --------------------------------------------------

    application_status_distribution = get_distribution(
        db,
        Application,
        Application.status,
        Application.applied_at,
        filters
    )

    # --------------------------------------------------
    # 5. INTERVIEW DISTRIBUTION
    # --------------------------------------------------

    interview_status_distribution = get_distribution(
        db,
        InterviewSession,
        InterviewSession.status,
        InterviewSession.created_at,
        filters
    )

    interview_type_distribution = get_distribution(
        db,
        InterviewSession,
        InterviewSession.interview_type,
        InterviewSession.created_at,
        filters
    )

    interview_difficulty_distribution = get_distribution(
        db,
        InterviewSession,
        InterviewSession.difficulty,
        InterviewSession.created_at,
        filters
    )

    # --------------------------------------------------
    # 6. DATE-WISE PLATFORM TRENDS
    # --------------------------------------------------

    user_trend = get_grouped_counts(
        db, User, User.created_at, filters
    )

    job_trend = get_grouped_counts(
        db, Job, Job.posted_at, filters
    )

    application_trend = get_grouped_counts(
        db, Application, Application.applied_at, filters
    )

    interview_trend = get_grouped_counts(
        db, InterviewSession, InterviewSession.created_at, filters
    )

    all_dates = sorted(
        set(user_trend)
        | set(job_trend)
        | set(application_trend)
        | set(interview_trend)
    )

    platform_trends = [
        {
            "date": activity_date,
            "users": user_trend.get(activity_date, 0),
            "jobs": job_trend.get(activity_date, 0),
            "applications": application_trend.get(activity_date, 0),
            "interviews": interview_trend.get(activity_date, 0)
        }
        for activity_date in all_dates
    ]

    # --------------------------------------------------
    # 7. FINAL RESPONSE
    # --------------------------------------------------

    return {
        "date_range": {
            "start_date": start_date,
            "end_date": end_date
        },

        "overview": {
            "total_users": total_users,
            "total_candidates": total_candidates,
            "total_recruiters": total_recruiters,
            "total_admins": total_admins,
            "active_users": active_users,
            "inactive_users": inactive_users,
            "total_jobs": total_jobs,
            "total_applications": total_applications,
            "total_interviews": total_interviews,
            "total_login_sessions": total_login_sessions,
            "unexpired_sessions": unexpired_sessions
        },

        "user_distribution": user_distribution,

        "job_analytics": {
            "status_distribution": job_status_distribution,
            "employment_type_distribution": employment_type_distribution
        },

        "application_analytics": {
            "status_distribution": application_status_distribution
        },

        "interview_analytics": {
            "status_distribution": interview_status_distribution,
            "type_distribution": interview_type_distribution,
            "difficulty_distribution": interview_difficulty_distribution
        },

        "platform_trends": platform_trends
    }
