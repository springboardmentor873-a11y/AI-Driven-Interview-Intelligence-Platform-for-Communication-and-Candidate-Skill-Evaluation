from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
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
    recruiters = (
        db.query(User)
        .filter(User.role == "recruiter")
        .order_by(User.created_at.desc())
        .all()
    )

    return [
        {
            "recruiter_id": recruiter.id,
            "full_name": recruiter.full_name,
            "email": recruiter.email,
            "is_active": recruiter.is_active,
            "created_at": recruiter.created_at,
        }
        for recruiter in recruiters
    ]
