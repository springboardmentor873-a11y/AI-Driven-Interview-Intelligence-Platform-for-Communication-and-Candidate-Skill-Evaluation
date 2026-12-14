
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from app.database import get_db
from app.models import User, Job, Application
from app.dependencies import require_roles


router = APIRouter(
    prefix="/api/admin/recruiters",
    tags=["Admin - Recruiter Management"]
)


@router.get("/overview")
def get_recruiter_overview(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    results = (
        db.query(
            User.id.label("recruiter_id"),
            User.full_name,
            User.email,
            User.is_active,
            User.created_at,

            func.count(
                func.distinct(Job.id)
            ).label("total_jobs"),

            func.count(
                func.distinct(
                    case(
                        (Job.status == "active", Job.id),
                        else_=None
                    )
                )
            ).label("active_jobs"),

            func.count(
                func.distinct(Application.id)
            ).label("total_applications"),

            func.count(
                func.distinct(
                    case(
                        (Application.status == "pending", Application.id),
                        else_=None
                    )
                )
            ).label("pending_applications"),

            func.count(
                func.distinct(
                    case(
                        (Application.status == "accepted", Application.id),
                        else_=None
                    )
                )
            ).label("accepted_applications"),

            func.count(
                func.distinct(
                    case(
                        (Application.status == "rejected", Application.id),
                        else_=None
                    )
                )
            ).label("rejected_applications"),
        )
        .outerjoin(
            Job,
            Job.recruiter_id == User.id
        )
        .outerjoin(
            Application,
            Application.job_id == Job.id
        )
        .filter(
            User.role == "recruiter"
        )
        .group_by(
            User.id,
            User.full_name,
            User.email,
            User.is_active,
            User.created_at
        )
        .order_by(
            User.created_at.desc()
        )
        .all()
    )

    return [
        {
            "recruiter_id": row.recruiter_id,
            "full_name": row.full_name,
            "email": row.email,
            "is_active": row.is_active,
            "created_at": row.created_at,
            "total_jobs": row.total_jobs,
            "active_jobs": row.active_jobs,
            "total_applications": row.total_applications,
            "pending_applications": row.pending_applications,
            "accepted_applications": row.accepted_applications,
            "rejected_applications": row.rejected_applications,
        }
        for row in results
    ]
