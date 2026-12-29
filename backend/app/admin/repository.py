import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, and_, case, delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.candidate.models import InterviewSession, Resume
from app.core.clock import utcnow
from app.users.models import Role, RoleName, User, UserStatus, user_roles

# Arbitrary constant identifying the advisory lock that serialises every change able to remove
# an admin (revoking the admin role, suspending an admin).
ADMIN_CHANGE_LOCK_KEY = 0x534D4852


async def lock_admin_changes(db: AsyncSession) -> None:
    """Take a transaction-scoped PostgreSQL advisory lock; released on commit/rollback."""
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADMIN_CHANGE_LOCK_KEY})


def _role_user_ids(role_name: str) -> Select:
    return (
        select(user_roles.c.user_id)
        .join(Role, Role.id == user_roles.c.role_id)
        .where(Role.name == role_name)
    )


def _admin_user_ids() -> Select:
    return _role_user_ids(RoleName.ADMIN.value)


def _recruiter_user_ids() -> Select:
    return _role_user_ids(RoleName.RECRUITER.value)


async def get_user(
    db: AsyncSession, user_id: uuid.UUID, *, for_update: bool = False, reload: bool = False
) -> User | None:
    """Load a user together with their current roles. `for_update` locks the user row."""
    stmt = select(User).where(User.id == user_id).options(selectinload(User.roles))
    if for_update:
        stmt = stmt.with_for_update()
    if reload:  # bypass anything already cached in this session
        stmt = stmt.execution_options(populate_existing=True)
    return (await db.execute(stmt)).scalar_one_or_none()


async def search_users(
    db: AsyncSession,
    *,
    q: str | None,
    role: RoleName | None,
    status: UserStatus | None,
    pending_recruiter: bool | None = None,
    sort_by: str = "recent",
    limit: int,
    offset: int,
) -> tuple[list[User], int]:
    conditions = []
    if q:
        # Match email or full_name; escape LIKE wildcards so "%" and "_" match literally.
        cleaned_q = q.strip().lower()
        escaped = cleaned_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(
            or_(
                User.email.like(f"%{escaped}%", escape="\\"),
                func.lower(User.full_name).like(f"%{escaped}%", escape="\\"),
            )
        )
    if status is not None:
        conditions.append(User.status == status.value)
    if role is not None:
        conditions.append(User.id.in_(_role_user_ids(role.value)))
    if pending_recruiter is True:
        conditions.append(User.recruiter_approval_requested.is_(True))
        conditions.append(User.id.notin_(_recruiter_user_ids()))
    elif pending_recruiter is False:
        conditions.append(User.recruiter_approval_requested.is_(False))

    total = (
        await db.execute(select(func.count()).select_from(User).where(*conditions))
    ).scalar_one()

    if sort_by == "oldest":
        order_clauses = (User.created_at.asc(), User.id)
    elif sort_by == "name_asc":
        order_clauses = (func.lower(User.full_name).asc(), User.created_at.desc(), User.id)
    elif sort_by == "email_asc":
        order_clauses = (User.email.asc(), User.id)
    else:
        order_clauses = (User.created_at.desc(), User.id)

    stmt = (
        select(User)
        .where(*conditions)
        .options(selectinload(User.roles))
        .order_by(*order_clauses)
        .limit(limit)
        .offset(offset)
    )
    return list((await db.execute(stmt)).scalars()), total


async def count_other_active_admins(db: AsyncSession, exclude_user_id: uuid.UUID) -> int:
    stmt = (
        select(func.count())
        .select_from(User)
        .where(
            User.status == UserStatus.ACTIVE.value,
            User.id != exclude_user_id,
            User.id.in_(_admin_user_ids()),
        )
    )
    return (await db.execute(stmt)).scalar_one()


async def add_user_role(
    db: AsyncSession, user_id: uuid.UUID, role_id: uuid.UUID, assigned_by: uuid.UUID
) -> None:
    await db.execute(
        user_roles.insert().values(user_id=user_id, role_id=role_id, assigned_by=assigned_by)
    )


async def remove_user_role(db: AsyncSession, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
    await db.execute(
        delete(user_roles).where(user_roles.c.user_id == user_id, user_roles.c.role_id == role_id)
    )


async def delete_user(db: AsyncSession, user_id: uuid.UUID) -> bool:
    """Permanently delete a user row. Cascades to dependent records via foreign key constraints."""
    result = await db.execute(delete(User).where(User.id == user_id))
    return (result.rowcount or 0) > 0


async def get_platform_stats(db: AsyncSession) -> dict:
    now = utcnow()
    seven_days_ago = now - timedelta(days=7)

    user_row = (
        await db.execute(
            select(
                func.count(User.id).label("total"),
                func.sum(case((User.status == UserStatus.ACTIVE.value, 1), else_=0)).label(
                    "active"
                ),
                func.sum(case((User.created_at >= seven_days_ago, 1), else_=0)).label("recent_7d"),
            )
        )
    ).one()
    total_users = int(user_row.total or 0)
    active_users = int(user_row.active or 0)
    suspended_users = total_users - active_users
    recent_signups = int(user_row.recent_7d or 0)

    pending_recruiters = int(
        (
            await db.execute(
                select(func.count(User.id)).where(
                    User.recruiter_approval_requested.is_(True),
                    User.id.notin_(_recruiter_user_ids()),
                )
            )
        ).scalar_one()
        or 0
    )

    eval_ok = and_(
        InterviewSession.status == "completed",
        InterviewSession.evaluation_status == "completed",
        InterviewSession.score.is_not(None),
    )
    iv_row = (
        await db.execute(
            select(
                func.count(InterviewSession.id).label("total"),
                func.sum(case((InterviewSession.status == "completed", 1), else_=0)).label(
                    "completed"
                ),
                func.sum(case((eval_ok, 1), else_=0)).label("evaluated"),
                func.avg(case((eval_ok, InterviewSession.score), else_=None)).label("avg_score"),
            )
        )
    ).one()

    total_resumes = int(
        (await db.execute(select(func.count()).select_from(Resume))).scalar_one() or 0
    )

    role_counts_rows = (
        await db.execute(
            select(Role.name, func.count(user_roles.c.user_id))
            .select_from(Role)
            .outerjoin(user_roles, Role.id == user_roles.c.role_id)
            .group_by(Role.name)
        )
    ).all()
    role_counts = {name: int(cnt or 0) for name, cnt in role_counts_rows}

    avg_score = round(float(iv_row.avg_score), 1) if iv_row.avg_score is not None else None

    return {
        "total_users": total_users,
        "candidates_count": role_counts.get(RoleName.CANDIDATE.value, 0),
        "recruiters_count": role_counts.get(RoleName.RECRUITER.value, 0),
        "admins_count": role_counts.get(RoleName.ADMIN.value, 0),
        "active_users": active_users,
        "suspended_users": suspended_users,
        "recent_signups_count": recent_signups,
        "total_interviews": int(iv_row.total or 0),
        "completed_interviews": int(iv_row.completed or 0),
        "evaluated_interviews": int(iv_row.evaluated or 0),
        "average_platform_score": avg_score,
        "total_resumes": total_resumes,
        "pending_recruiter_requests": pending_recruiters,
    }


async def get_admin_analytics(db: AsyncSession, *, days: int = 14) -> dict[str, Any]:
    """Build SQL-aggregated platform analytics and daily activity trends for admins."""
    now = utcnow()
    thirty_days_ago = now - timedelta(days=30)
    window_start = (now - timedelta(days=days - 1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    base = await get_platform_stats(db)
    recent_signups_30d = int(
        (
            await db.execute(
                select(func.count(User.id)).where(User.created_at >= thirty_days_ago)
            )
        ).scalar_one()
        or 0
    )

    # Resume status counts
    resume_rows = (
        await db.execute(select(Resume.status, func.count(Resume.id)).group_by(Resume.status))
    ).all()
    parsed_resumes = sum(int(cnt) for st, cnt in resume_rows if st == "parsed")
    total_resumes = sum(int(cnt) for _st, cnt in resume_rows)
    failed_resumes = sum(int(cnt) for st, cnt in resume_rows if st != "parsed")

    # Interview completeness & failed evaluations
    iv_all_rows = (
        await db.execute(
            select(
                InterviewSession.status,
                InterviewSession.evaluation_status,
                InterviewSession.score,
                InterviewSession.evaluation,
            )
        )
    ).all()
    in_progress = sum(1 for st, _es, _sc, _ev in iv_all_rows if st == "in_progress")
    failed_evals = sum(1 for _st, es, _sc, _ev in iv_all_rows if es == "failed")
    unassessed_completed = sum(
        1
        for st, es, sc, _ev in iv_all_rows
        if st == "completed" and (es != "completed" or sc is None)
    )
    complete_assessments = 0
    partial_assessments = 0
    for st, es, sc, ev in iv_all_rows:
        if st == "completed" and es == "completed" and sc is not None and isinstance(ev, dict):
            bd = ev.get("scoring_breakdown")
            if isinstance(bd, dict) and bd.get("is_complete_assessment") is True:
                complete_assessments += 1
            else:
                partial_assessments += 1

    # SQL GROUP BY category & difficulty
    eval_ok = and_(
        InterviewSession.status == "completed",
        InterviewSession.evaluation_status == "completed",
        InterviewSession.score.is_not(None),
    )

    async def _grouped_iv(col) -> list[dict[str, Any]]:
        stmt = select(
            col.label("name"),
            func.count(InterviewSession.id).label("total_sessions"),
            func.sum(case((InterviewSession.status == "completed", 1), else_=0)).label(
                "completed_sessions"
            ),
            func.sum(case((eval_ok, 1), else_=0)).label("evaluated_sessions"),
            func.avg(case((eval_ok, InterviewSession.score), else_=None)).label("avg_score"),
        ).group_by(col)
        rows = (await db.execute(stmt)).all()
        return [
            {
                "name": (
                    "Behavioral"
                    if (r.name or "").strip().lower() == "behavioural"
                    else (r.name or "Unknown")
                ),
                "total_sessions": int(r.total_sessions or 0),
                "completed_sessions": int(r.completed_sessions or 0),
                "evaluated_sessions": int(r.evaluated_sessions or 0),
                "average_score": (
                    round(float(r.avg_score), 1) if r.avg_score is not None else None
                ),
            }
            for r in rows
        ]

    # Daily platform activity trends via PostgreSQL date_trunc
    user_day = func.date_trunc("day", User.created_at).label("day")
    signup_rows = (
        await db.execute(
            select(user_day, func.count(User.id))
            .where(User.created_at >= window_start)
            .group_by(user_day)
        )
    ).all()
    signups_by_day = {r[0].date().isoformat(): int(r[1]) for r in signup_rows if r[0] is not None}

    res_day = func.date_trunc("day", Resume.created_at).label("day")
    resume_day_rows = (
        await db.execute(
            select(res_day, func.count(Resume.id))
            .where(Resume.created_at >= window_start)
            .group_by(res_day)
        )
    ).all()
    resumes_by_day = {
        r[0].date().isoformat(): int(r[1]) for r in resume_day_rows if r[0] is not None
    }

    iv_start_day = func.date_trunc("day", InterviewSession.created_at).label("day")
    iv_start_rows = (
        await db.execute(
            select(iv_start_day, func.count(InterviewSession.id))
            .where(InterviewSession.created_at >= window_start)
            .group_by(iv_start_day)
        )
    ).all()
    started_by_day = {
        r[0].date().isoformat(): int(r[1]) for r in iv_start_rows if r[0] is not None
    }

    iv_sub_day = func.date_trunc("day", InterviewSession.submitted_at).label("day")
    iv_comp_rows = (
        await db.execute(
            select(iv_sub_day, func.count(InterviewSession.id))
            .where(
                InterviewSession.status == "completed",
                InterviewSession.submitted_at.is_not(None),
                InterviewSession.submitted_at >= window_start,
            )
            .group_by(iv_sub_day)
        )
    ).all()
    completed_by_day = {
        r[0].date().isoformat(): int(r[1]) for r in iv_comp_rows if r[0] is not None
    }

    activity_trends = []
    for offset in range(days):
        d = (window_start + timedelta(days=offset)).date().isoformat()
        activity_trends.append(
            {
                "date": d,
                "signups": signups_by_day.get(d, 0),
                "resumes_uploaded": resumes_by_day.get(d, 0),
                "interviews_started": started_by_day.get(d, 0),
                "interviews_completed": completed_by_day.get(d, 0),
            }
        )

    pending_rows = list(
        (
            await db.execute(
                select(User)
                .where(
                    User.recruiter_approval_requested.is_(True),
                    User.id.notin_(_recruiter_user_ids()),
                )
                .order_by(User.recruiter_requested_at.desc().nulls_last(), User.created_at.desc())
            )
        ).scalars()
    )

    return {
        "window_days": days,
        "user_metrics": {
            "total_users": base["total_users"],
            "candidates_count": base["candidates_count"],
            "recruiters_count": base["recruiters_count"],
            "admins_count": base["admins_count"],
            "active_users": base["active_users"],
            "suspended_users": base["suspended_users"],
            "pending_recruiter_requests": base["pending_recruiter_requests"],
            "recent_signups_7d": base["recent_signups_count"],
            "recent_signups_30d": recent_signups_30d,
        },
        "interview_metrics": {
            "total_interviews": base["total_interviews"],
            "completed_interviews": base["completed_interviews"],
            "in_progress_interviews": in_progress,
            "evaluated_interviews": base["evaluated_interviews"],
            "failed_evaluations": failed_evals,
            "unassessed_completed_interviews": unassessed_completed,
            "average_platform_score": base["average_platform_score"],
            "complete_assessments_count": complete_assessments,
            "partial_assessments_count": partial_assessments,
        },
        "resume_metrics": {
            "total_resumes": total_resumes,
            "parsed_resumes": parsed_resumes,
            "failed_or_ocr_resumes": failed_resumes,
        },
        "category_distribution": await _grouped_iv(InterviewSession.category),
        "difficulty_distribution": await _grouped_iv(InterviewSession.difficulty),
        "activity_trends": activity_trends,
        "pending_recruiters": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "status": u.status,
                "created_at": u.created_at.isoformat(),
                "recruiter_requested_at": (
                    u.recruiter_requested_at.isoformat() if u.recruiter_requested_at else None
                ),
            }
            for u in pending_rows
        ],
    }
