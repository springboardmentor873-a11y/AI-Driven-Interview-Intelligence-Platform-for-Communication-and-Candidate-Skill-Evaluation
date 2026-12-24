"""SQL-aggregated repository and analytics engine for authorized recruiters."""

import uuid
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.candidate.models import InterviewSession, Resume
from app.candidate.scoring_engine import PILLAR_WEIGHTS
from app.users.models import Role, RoleName, User, UserStatus, user_roles


def _candidate_user_ids_subquery():
    candidate_role_id = (
        select(Role.id).where(Role.name == RoleName.CANDIDATE.value).scalar_subquery()
    )
    return select(user_roles.c.user_id).where(user_roles.c.role_id == candidate_role_id)


def _evaluated_expr():
    return and_(
        InterviewSession.status == "completed",
        InterviewSession.evaluation_status == "completed",
        InterviewSession.score.is_not(None),
    )


async def list_candidates(
    db: AsyncSession,
    *,
    q: str | None = None,
    status: UserStatus | None = None,
    min_score: int | None = None,
    has_completed_interview: bool | None = None,
    category: str | None = None,
    difficulty: str | None = None,
    sort_by: str = "recent",
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict], int]:
    """Discover candidates with SQL-level aggregation and server-side filtering."""
    candidate_user_ids = _candidate_user_ids_subquery()

    resume_agg = (
        select(
            Resume.user_id.label("user_id"),
            func.count(Resume.id).label("resume_count"),
        )
        .group_by(Resume.user_id)
        .subquery()
    )

    iv_filters = []
    if category:
        cat_norm = category.strip()
        if cat_norm.lower() in {"behavioral", "behavioural"}:
            iv_filters.append(
                func.lower(InterviewSession.category).in_(["behavioral", "behavioural"])
            )
        else:
            iv_filters.append(func.lower(InterviewSession.category) == cat_norm.lower())
    if difficulty:
        iv_filters.append(func.lower(InterviewSession.difficulty) == difficulty.strip().lower())

    eval_ok = _evaluated_expr()
    iv_agg = (
        select(
            InterviewSession.user_id.label("user_id"),
            func.count(InterviewSession.id).label("interview_count"),
            func.sum(case((InterviewSession.status == "completed", 1), else_=0)).label(
                "completed_interview_count"
            ),
            func.sum(case((eval_ok, 1), else_=0)).label("evaluated_interview_count"),
            func.avg(case((eval_ok, InterviewSession.score), else_=None)).label("avg_score"),
            func.max(case((eval_ok, InterviewSession.score), else_=None)).label("best_score"),
        )
        .where(*iv_filters)
        .group_by(InterviewSession.user_id)
        .subquery()
    )

    resume_cnt_col = func.coalesce(resume_agg.c.resume_count, 0)
    iv_cnt_col = func.coalesce(iv_agg.c.interview_count, 0)
    completed_cnt_col = func.coalesce(iv_agg.c.completed_interview_count, 0)
    evaluated_cnt_col = func.coalesce(iv_agg.c.evaluated_interview_count, 0)
    avg_score_col = iv_agg.c.avg_score
    best_score_col = iv_agg.c.best_score

    conditions = [User.id.in_(candidate_user_ids)]
    if q:
        escaped = q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(
            (User.email.like(f"%{escaped}%", escape="\\"))
            | (User.full_name.ilike(f"%{escaped}%"))
        )
    if status is not None:
        conditions.append(User.status == status.value)
    if has_completed_interview is True:
        conditions.append(completed_cnt_col > 0)
    elif has_completed_interview is False:
        conditions.append(completed_cnt_col == 0)
    if min_score is not None:
        conditions.append(avg_score_col.is_not(None))
        conditions.append(avg_score_col >= float(min_score))
    if category or difficulty:
        conditions.append(iv_cnt_col > 0)

    count_stmt = (
        select(func.count(User.id))
        .select_from(User)
        .outerjoin(resume_agg, resume_agg.c.user_id == User.id)
        .outerjoin(iv_agg, iv_agg.c.user_id == User.id)
        .where(*conditions)
    )
    total = int((await db.execute(count_stmt)).scalar_one() or 0)

    if sort_by == "score_desc":
        order_clauses = [avg_score_col.desc().nulls_last(), User.created_at.desc()]
    elif sort_by == "score_asc":
        order_clauses = [avg_score_col.asc().nulls_last(), User.created_at.desc()]
    elif sort_by == "interviews_desc":
        order_clauses = [completed_cnt_col.desc(), iv_cnt_col.desc(), User.created_at.desc()]
    else:
        order_clauses = [User.created_at.desc(), User.id]

    stmt = (
        select(
            User.id,
            User.email,
            User.full_name,
            User.status,
            User.created_at,
            resume_cnt_col.label("resume_count"),
            iv_cnt_col.label("interview_count"),
            completed_cnt_col.label("completed_interview_count"),
            evaluated_cnt_col.label("evaluated_interview_count"),
            avg_score_col.label("average_score"),
            best_score_col.label("best_score"),
        )
        .select_from(User)
        .outerjoin(resume_agg, resume_agg.c.user_id == User.id)
        .outerjoin(iv_agg, iv_agg.c.user_id == User.id)
        .where(*conditions)
        .order_by(*order_clauses)
        .limit(limit)
        .offset(offset)
    )

    rows = (await db.execute(stmt)).all()
    items = [
        {
            "id": row.id,
            "email": row.email,
            "full_name": row.full_name,
            "status": row.status,
            "created_at": row.created_at,
            "resume_count": int(row.resume_count or 0),
            "interview_count": int(row.interview_count or 0),
            "completed_interview_count": int(row.completed_interview_count or 0),
            "evaluated_interview_count": int(row.evaluated_interview_count or 0),
            "average_score": (
                round(float(row.average_score), 1) if row.average_score is not None else None
            ),
            "best_score": int(row.best_score) if row.best_score is not None else None,
        }
        for row in rows
    ]
    return items, total


async def get_candidate_detail(db: AsyncSession, candidate_id: uuid.UUID) -> dict | None:
    """Return authorized candidate profile; non-candidate accounts (e.g. pure admin) return None."""
    candidate_user_ids = _candidate_user_ids_subquery()
    stmt = (
        select(User)
        .where(User.id == candidate_id, User.id.in_(candidate_user_ids))
        .options(selectinload(User.roles))
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        return None

    resumes = list(
        (
            await db.execute(
                select(Resume)
                .where(Resume.user_id == candidate_id)
                .order_by(Resume.created_at.desc())
            )
        ).scalars()
    )
    interviews = list(
        (
            await db.execute(
                select(InterviewSession)
                .where(InterviewSession.user_id == candidate_id)
                .order_by(InterviewSession.created_at.desc())
            )
        ).scalars()
    )

    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "status": user.status,
        "created_at": user.created_at,
        "roles": [r.name for r in user.roles],
        "resumes": resumes,
        "interviews": interviews,
    }


async def get_recruiter_stats(db: AsyncSession) -> dict:
    candidate_user_ids = _candidate_user_ids_subquery()

    user_counts_stmt = select(
        func.count(User.id).label("total"),
        func.sum(case((User.status == UserStatus.ACTIVE.value, 1), else_=0)).label("active"),
    ).where(User.id.in_(candidate_user_ids))
    user_row = (await db.execute(user_counts_stmt)).one()

    eval_ok = _evaluated_expr()
    iv_stmt = select(
        func.count(InterviewSession.id).label("total_interviews"),
        func.sum(case((InterviewSession.status == "completed", 1), else_=0)).label("completed"),
        func.sum(case((eval_ok, 1), else_=0)).label("evaluated"),
        func.avg(case((eval_ok, InterviewSession.score), else_=None)).label("avg_score"),
    ).where(InterviewSession.user_id.in_(candidate_user_ids))
    iv_row = (await db.execute(iv_stmt)).one()

    avg_score = round(float(iv_row.avg_score), 1) if iv_row.avg_score is not None else None
    return {
        "total_candidates": int(user_row.total or 0),
        "active_candidates": int(user_row.active or 0),
        "total_interviews": int(iv_row.total_interviews or 0),
        "completed_interviews": int(iv_row.completed or 0),
        "evaluated_interviews": int(iv_row.evaluated or 0),
        "average_candidate_score": avg_score,
    }


async def get_recruiter_analytics(
    db: AsyncSession,
    *,
    category: str | None = None,
    difficulty: str | None = None,
    min_score: int | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Aggregate comparable candidate assessment results using PostgreSQL records."""
    candidate_user_ids = _candidate_user_ids_subquery()
    base_stats = await get_recruiter_stats(db)

    candidates_with_resumes = int(
        (
            await db.execute(
                select(func.count(func.distinct(Resume.user_id))).where(
                    Resume.user_id.in_(candidate_user_ids)
                )
            )
        ).scalar_one()
        or 0
    )
    candidates_with_completed = int(
        (
            await db.execute(
                select(func.count(func.distinct(InterviewSession.user_id))).where(
                    InterviewSession.user_id.in_(candidate_user_ids),
                    InterviewSession.status == "completed",
                )
            )
        ).scalar_one()
        or 0
    )

    iv_filters = [InterviewSession.user_id.in_(candidate_user_ids)]
    if category:
        cat_norm = category.strip()
        if cat_norm.lower() in {"behavioral", "behavioural"}:
            iv_filters.append(
                func.lower(InterviewSession.category).in_(["behavioral", "behavioural"])
            )
        else:
            iv_filters.append(func.lower(InterviewSession.category) == cat_norm.lower())
    if difficulty:
        iv_filters.append(func.lower(InterviewSession.difficulty) == difficulty.strip().lower())

    sessions_stmt = (
        select(
            InterviewSession,
            User.full_name,
            User.email,
        )
        .join(User, User.id == InterviewSession.user_id)
        .where(*iv_filters)
        .order_by(InterviewSession.created_at.desc())
    )
    rows = (await db.execute(sessions_stmt)).all()

    pillar_values: dict[str, list[int]] = {k: [] for k in PILLAR_WEIGHTS}
    complete_assessments = 0
    partial_assessments = 0
    evaluated_scores: list[int] = []
    cat_buckets: dict[str, dict[str, Any]] = {}
    diff_buckets: dict[str, dict[str, Any]] = {}
    per_candidate: dict[uuid.UUID, dict[str, Any]] = {}

    for sess, full_name, email in rows:
        cat_name = (
            "Behavioral"
            if (sess.category or "").strip().lower() == "behavioural"
            else (sess.category or "Technical")
        )
        cb = cat_buckets.setdefault(cat_name, {"sessions": 0, "completed": 0, "scores": []})
        cb["sessions"] += 1
        db_diff = sess.difficulty or "Intermediate"
        dbkt = diff_buckets.setdefault(db_diff, {"sessions": 0, "completed": 0, "scores": []})
        dbkt["sessions"] += 1

        if sess.status == "completed":
            cb["completed"] += 1
            dbkt["completed"] += 1

        if not (
            sess.status == "completed"
            and sess.evaluation_status == "completed"
            and sess.score is not None
        ):
            continue

        score_val = int(sess.score)
        evaluated_scores.append(score_val)
        cb["scores"].append(score_val)
        dbkt["scores"].append(score_val)

        ev = sess.evaluation if isinstance(sess.evaluation, dict) else {}
        pillars = ev.get("pillar_scores") if isinstance(ev.get("pillar_scores"), dict) else {}
        breakdown = (
            ev.get("scoring_breakdown") if isinstance(ev.get("scoring_breakdown"), dict) else {}
        )

        resolved = {
            "communication": pillars.get("communication", ev.get("communication_and_clarity")),
            "confidence": pillars.get("confidence"),
            "technical_relevance": pillars.get(
                "technical_relevance", ev.get("technical_proficiency")
            ),
            "professionalism": pillars.get("professionalism", ev.get("relevance_and_depth")),
        }

        is_complete = breakdown.get("is_complete_assessment")
        if is_complete is None:
            is_complete = all(resolved[k] is not None for k in PILLAR_WEIGHTS)
        if is_complete:
            complete_assessments += 1
        else:
            partial_assessments += 1

        cand_entry = per_candidate.setdefault(
            sess.user_id,
            {
                "candidate_id": sess.user_id,
                "full_name": full_name,
                "email": email,
                "scores": [],
                "communication": [],
                "technical_relevance": [],
                "professionalism": [],
                "confidence": [],
                "complete_assessments": 0,
                "partial_assessments": 0,
                "latest_evaluated_at": (sess.evaluated_at or sess.submitted_at or sess.created_at),
            },
        )
        cand_entry["scores"].append(score_val)
        if is_complete:
            cand_entry["complete_assessments"] += 1
        else:
            cand_entry["partial_assessments"] += 1

        for p_key in PILLAR_WEIGHTS:
            val = resolved.get(p_key)
            if val is not None:
                iv_p = int(round(float(val)))
                pillar_values[p_key].append(iv_p)
                cand_entry[p_key].append(iv_p)

    def _avg_or_none(vals: list[int]) -> float | None:
        return round(sum(vals) / len(vals), 1) if vals else None

    labels = {
        "communication": "Communication",
        "confidence": "Confidence (Optional Presentation)",
        "technical_relevance": "Technical Relevance",
        "professionalism": "Professionalism",
    }
    competency_benchmarks = [
        {
            "key": k,
            "label": labels[k],
            "nominal_weight": w,
            "average_score": _avg_or_none(pillar_values[k]),
            "evaluated_sessions": len(pillar_values[k]),
            "status": "available" if pillar_values[k] else "unavailable",
        }
        for k, w in PILLAR_WEIGHTS.items()
    ]

    candidate_comparisons = []
    for entry in per_candidate.values():
        avg_s = _avg_or_none(entry["scores"])
        if min_score is not None and (avg_s is None or avg_s < min_score):
            continue
        candidate_comparisons.append(
            {
                "candidate_id": entry["candidate_id"],
                "full_name": entry["full_name"],
                "email": entry["email"],
                "evaluated_interviews": len(entry["scores"]),
                "average_score": avg_s,
                "best_score": max(entry["scores"]),
                "communication_avg": _avg_or_none(entry["communication"]),
                "technical_relevance_avg": _avg_or_none(entry["technical_relevance"]),
                "professionalism_avg": _avg_or_none(entry["professionalism"]),
                "confidence_avg": _avg_or_none(entry["confidence"]),
                "complete_assessments": entry["complete_assessments"],
                "partial_assessments": entry["partial_assessments"],
                "latest_evaluated_at": entry["latest_evaluated_at"].isoformat(),
            }
        )

    candidate_comparisons.sort(
        key=lambda item: (
            -(item["average_score"] or 0.0),
            -(item["technical_relevance_avg"] or 0.0),
            item["full_name"].lower(),
        )
    )

    def _serialize_groups(buckets: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "name": name,
                "total_sessions": b["sessions"],
                "completed_sessions": b["completed"],
                "evaluated_sessions": len(b["scores"]),
                "average_score": _avg_or_none(b["scores"]),
            }
            for name, b in sorted(buckets.items(), key=lambda kv: (-kv[1]["sessions"], kv[0]))
        ]

    return {
        "summary": {
            **base_stats,
            "candidates_with_resumes": candidates_with_resumes,
            "candidates_with_completed_interviews": candidates_with_completed,
            "filtered_evaluated_interviews": len(evaluated_scores),
            "highest_candidate_score": max(evaluated_scores) if evaluated_scores else None,
            "complete_assessments_count": complete_assessments,
            "partial_assessments_count": partial_assessments,
        },
        "pillar_weights": dict(PILLAR_WEIGHTS),
        "competency_benchmarks": competency_benchmarks,
        "category_breakdown": _serialize_groups(cat_buckets),
        "difficulty_breakdown": _serialize_groups(diff_buckets),
        "candidate_comparisons": candidate_comparisons[:limit],
        "privacy_notice": (
            "Candidate comparison scores evaluate technical relevance, structured communication, "
            "and response professionalism. Raw audio/video recordings are never stored, and "
            "optional camera presentation metrics never generate hiring or rejection decisions."
        ),
    }
