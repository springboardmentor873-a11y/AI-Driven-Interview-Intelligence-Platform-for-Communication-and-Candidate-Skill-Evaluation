
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import User
from app.schemas import UserResponse, AdminUserStatusUpdate
from app.dependencies import require_roles


router = APIRouter(
    prefix="/api/admin/users",
    tags=["Admin - User Management"]
)


# Get all users
@router.get("/", response_model=list[UserResponse])
def get_all_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return users


# Get user statistics
@router.get("/stats")
def get_user_stats(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    total_users = db.query(User).count()

    total_candidates = db.query(User).filter(
        User.role == "candidate"
    ).count()

    total_recruiters = db.query(User).filter(
        User.role == "recruiter"
    ).count()

    active_users = db.query(User).filter(
        User.is_active.is_(True)
    ).count()

    inactive_users = db.query(User).filter(
        User.is_active.is_(False)
    ).count()

    return {
        "total_users": total_users,
        "total_candidates": total_candidates,
        "total_recruiters": total_recruiters,
        "active_users": active_users,
        "inactive_users": inactive_users
    }


# Search and filter users
@router.get("/search", response_model=list[UserResponse])
def search_users(
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    query = db.query(User)

    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            (User.full_name.ilike(search_term)) |
            (User.email.ilike(search_term))
        )

    if role:
        if role not in ["candidate", "recruiter", "admin"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid role"
            )

        query = query.filter(User.role == role)

    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    return query.order_by(User.created_at.desc()).all()


# Activate or deactivate a user
@router.patch("/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: int,
    data: AdminUserStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own account status"
        )

    user.is_active = data.is_active

    db.commit()
    db.refresh(user)

    return user


# Get a specific user's details
@router.get("/{user_id}", response_model=UserResponse)
def get_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin"))
):
    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return user
