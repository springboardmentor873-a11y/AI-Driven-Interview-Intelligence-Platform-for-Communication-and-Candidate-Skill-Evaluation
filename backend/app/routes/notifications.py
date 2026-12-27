from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.models.notification import Notification
from app.schemas.notification import (
    NotificationResponse,
    NotificationListResponse,
    NotificationMarkReadResponse,
)
from app.services.notification_service import NotificationService
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListResponse, summary="List User Notifications")
def list_notifications(
    unread_only: bool = Query(False, description="Return only unread notifications"),
    limit: int = Query(30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists in-app notifications belonging exclusively to the authenticated user."""
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )
    total = db.query(Notification).filter(Notification.user_id == current_user.id).count()

    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))

    items = query.order_by(Notification.created_at.desc()).limit(limit).all()
    return NotificationListResponse(
        unread_count=unread_count,
        total=total,
        items=[NotificationResponse.model_validate(i) for i in items],
    )


@router.patch("/{notification_id}/read", response_model=NotificationMarkReadResponse, summary="Mark Notification Read")
def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = db.query(Notification).filter(Notification.id == notification_id).first()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if note.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another user's notification.")

    if not note.is_read:
        note.is_read = True
        note.read_at = datetime.now(timezone.utc)
        db.commit()

    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )
    return NotificationMarkReadResponse(updated=True, notification_id=note.id, unread_count=unread_count)


@router.post("/mark-all-read", response_model=NotificationMarkReadResponse, summary="Mark All Notifications Read")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read.is_(False),
    ).update({"is_read": True, "read_at": now}, synchronize_session=False)
    db.commit()
    return NotificationMarkReadResponse(updated=True, notification_id=None, unread_count=0)


@router.post("/reminders/sync", summary="Sync Upcoming Interview Reminders")
def sync_interview_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    created = NotificationService.sync_upcoming_reminders(db, current_user.id)
    return {"created_reminders": created}


@router.delete("/{notification_id}", summary="Delete Notification")
def delete_notification(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = db.query(Notification).filter(Notification.id == notification_id).first()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if note.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to delete another user's notification.")

    db.delete(note)
    db.commit()
    return {"deleted": True, "notification_id": notification_id}
