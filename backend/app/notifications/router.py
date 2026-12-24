"""API endpoints for persistent in-app notifications and scheduled interview reminders."""

import uuid
from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_auth_context
from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.notifications import repository, scheduler
from app.notifications.schemas import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationRead,
    ReminderCreateRequest,
    ReminderRead,
    ReminderUpdateRequest,
)

router = APIRouter(tags=["notifications"])

DB = Annotated[AsyncSession, Depends(get_session)]
Auth = Annotated[AuthContext, Depends(get_auth_context)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.get(
    "/notifications",
    response_model=NotificationListResponse,
    summary="List authenticated user's persistent notifications",
)
async def list_notifications(
    request: Request,
    auth: Auth,
    db: DB,
    settings: AppSettings,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> NotificationListResponse:
    # Promote any due reminders cleanly on read so candidates see timely alerts immediately
    email_sender = getattr(request.app.state, "email_sender", None)
    await scheduler.process_due_reminders_once(
        db, email_sender=email_sender, frontend_url=settings.frontend_url
    )

    items, total, unread_count = await repository.list_notifications(
        db, auth.user.id, unread_only=unread_only, limit=limit, offset=offset
    )
    return NotificationListResponse(
        items=[NotificationRead.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
        email_delivery_configured=bool(email_sender and email_sender.is_configured),
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    auth: Auth,
    db: DB,
) -> NotificationRead:
    notif = await repository.mark_notification_read(db, notification_id, auth.user.id)
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found"
        )
    return NotificationRead.model_validate(notif)


@router.post(
    "/notifications/read-all",
    response_model=MarkAllReadResponse,
    summary="Mark all unread notifications as read for current user",
)
async def mark_all_read(auth: Auth, db: DB) -> MarkAllReadResponse:
    count = await repository.mark_all_notifications_read(db, auth.user.id)
    return MarkAllReadResponse(marked_count=count)


# --------------------------------------------------------------------------- Reminders


@router.get(
    "/reminders",
    response_model=list[ReminderRead],
    summary="List scheduled interview practice reminders",
)
async def list_reminders(
    request: Request,
    auth: Auth,
    db: DB,
    settings: AppSettings,
    status_filter: Annotated[str | None, Query(alias="status", max_length=30)] = None,
) -> list[ReminderRead]:
    email_sender = getattr(request.app.state, "email_sender", None)
    await scheduler.process_due_reminders_once(
        db, email_sender=email_sender, frontend_url=settings.frontend_url
    )
    items = await repository.list_reminders(db, auth.user.id, status_filter=status_filter)
    return [ReminderRead.model_validate(item) for item in items]


@router.post(
    "/reminders",
    response_model=ReminderRead,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule an upcoming interview practice reminder",
)
async def create_reminder(
    body: ReminderCreateRequest,
    auth: Auth,
    db: DB,
) -> ReminderRead:
    scheduled_utc = body.scheduled_for.astimezone(UTC)
    if scheduled_utc <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Reminder date and time must be in the future.",
        )

    reminder = await repository.create_reminder(
        db,
        user_id=auth.user.id,
        job_role=body.job_role.strip(),
        category=body.category,
        difficulty=body.difficulty,
        scheduled_for=scheduled_utc,
        timezone_name=body.timezone_name,
        notes=body.notes.strip() if body.notes else None,
    )
    return ReminderRead.model_validate(reminder)


@router.patch(
    "/reminders/{reminder_id}",
    response_model=ReminderRead,
    summary="Edit a scheduled interview reminder",
)
async def update_reminder(
    reminder_id: uuid.UUID,
    body: ReminderUpdateRequest,
    auth: Auth,
    db: DB,
) -> ReminderRead:
    reminder = await repository.get_reminder(db, reminder_id, auth.user.id)
    if reminder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found"
        )

    if body.job_role is not None:
        reminder.job_role = body.job_role.strip()
    if body.category is not None:
        reminder.category = body.category
    if body.difficulty is not None:
        reminder.difficulty = body.difficulty
    if body.timezone_name is not None:
        reminder.timezone_name = body.timezone_name
    if body.notes is not None:
        reminder.notes = body.notes.strip() or None
    if body.scheduled_for is not None:
        scheduled_utc = body.scheduled_for.astimezone(UTC)
        if scheduled_utc <= utcnow():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Updated reminder date and time must be in the future.",
            )
        reminder.scheduled_for = scheduled_utc
        reminder.status = "scheduled"
        reminder.notified_at = None

    reminder.updated_at = utcnow()
    await db.commit()
    await db.refresh(reminder)
    return ReminderRead.model_validate(reminder)


@router.post(
    "/reminders/{reminder_id}/cancel",
    response_model=ReminderRead,
    summary="Cancel a scheduled interview reminder",
)
async def cancel_reminder(
    reminder_id: uuid.UUID,
    auth: Auth,
    db: DB,
) -> ReminderRead:
    reminder = await repository.get_reminder(db, reminder_id, auth.user.id)
    if reminder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found"
        )
    if reminder.status != "cancelled":
        reminder.status = "cancelled"
        reminder.updated_at = utcnow()
        await db.commit()
        await db.refresh(reminder)
    return ReminderRead.model_validate(reminder)


@router.delete(
    "/reminders/{reminder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an interview reminder",
)
async def delete_reminder(
    reminder_id: uuid.UUID,
    auth: Auth,
    db: DB,
) -> None:
    deleted = await repository.delete_reminder(db, reminder_id, auth.user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found"
        )
