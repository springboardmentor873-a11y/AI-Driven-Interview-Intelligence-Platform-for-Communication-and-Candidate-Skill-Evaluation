"""Database repository for persistent notifications and interview reminders."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.notifications.models import InterviewReminder, Notification


async def create_notification_idempotent(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    kind: str,
    title: str,
    message: str,
    link_url: str | None = None,
    dedupe_key: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> tuple[Notification | None, bool]:
    """Insert a notification while strictly preventing duplicates when `dedupe_key` is set.

    Returns `(notification, created)` where `created=False` means an existing row matched
    `(user_id, dedupe_key)` and was left untouched.
    """
    now = utcnow()
    new_id = uuid.uuid4()
    values = {
        "id": new_id,
        "user_id": user_id,
        "kind": kind,
        "title": title,
        "message": message,
        "link_url": link_url,
        "dedupe_key": dedupe_key,
        "is_read": False,
        "read_at": None,
        "metadata_json": metadata_json,
        "created_at": now,
        "updated_at": now,
    }

    if dedupe_key is not None:
        stmt = (
            pg_insert(Notification)
            .values(**values)
            .on_conflict_do_nothing(constraint="uq_notifications_user_dedupe")
            .returning(Notification.id)
        )
        inserted_id = (await db.execute(stmt)).scalar_one_or_none()
        if inserted_id is None:
            existing = (
                await db.execute(
                    select(Notification).where(
                        Notification.user_id == user_id,
                        Notification.dedupe_key == dedupe_key,
                    )
                )
            ).scalar_one_or_none()
            return existing, False
        row = (
            await db.execute(select(Notification).where(Notification.id == inserted_id))
        ).scalar_one_or_none()
        return row, True

    row = Notification(**values)
    db.add(row)
    await db.flush()
    return row, True


async def list_notifications(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    unread_only: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> tuple[list[Notification], int, int]:
    base = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        base = base.where(Notification.is_read.is_(False))

    total_stmt = select(func.count()).select_from(base.subquery())
    total = int((await db.execute(total_stmt)).scalar_one() or 0)

    unread_stmt = select(func.count(Notification.id)).where(
        Notification.user_id == user_id, Notification.is_read.is_(False)
    )
    unread_count = int((await db.execute(unread_stmt)).scalar_one() or 0)

    items = list(
        (
            await db.execute(
                base.order_by(Notification.created_at.desc()).limit(limit).offset(offset)
            )
        ).scalars()
    )
    return items, total, unread_count


async def mark_notification_read(
    db: AsyncSession, notification_id: uuid.UUID, user_id: uuid.UUID
) -> Notification | None:
    stmt = select(Notification).where(
        Notification.id == notification_id, Notification.user_id == user_id
    )
    notif = (await db.execute(stmt)).scalar_one_or_none()
    if notif is None:
        return None
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = utcnow()
        await db.commit()
        await db.refresh(notif)
    return notif


async def mark_all_notifications_read(db: AsyncSession, user_id: uuid.UUID) -> int:
    now = utcnow()
    stmt = (
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=now, updated_at=now)
    )
    res = await db.execute(stmt)
    await db.commit()
    return int(res.rowcount or 0)


async def mark_by_dedupe_key_read(
    db: AsyncSession, user_id: uuid.UUID, dedupe_key: str
) -> None:
    now = utcnow()
    await db.execute(
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.dedupe_key == dedupe_key,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now, updated_at=now)
    )


# --------------------------------------------------------------------------- Reminders


async def create_reminder(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    job_role: str,
    category: str,
    difficulty: str,
    scheduled_for: datetime,
    timezone_name: str,
    notes: str | None = None,
) -> InterviewReminder:
    reminder = InterviewReminder(
        user_id=user_id,
        job_role=job_role,
        category=category,
        difficulty=difficulty,
        scheduled_for=scheduled_for,
        timezone_name=timezone_name,
        notes=notes,
        status="scheduled",
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    return reminder


async def list_reminders(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    status_filter: str | None = None,
    limit: int = 50,
) -> list[InterviewReminder]:
    stmt = select(InterviewReminder).where(InterviewReminder.user_id == user_id)
    if status_filter:
        stmt = stmt.where(InterviewReminder.status == status_filter)
    stmt = stmt.order_by(InterviewReminder.scheduled_for.asc()).limit(limit)
    return list((await db.execute(stmt)).scalars())


async def get_reminder(
    db: AsyncSession, reminder_id: uuid.UUID, user_id: uuid.UUID
) -> InterviewReminder | None:
    stmt = select(InterviewReminder).where(
        InterviewReminder.id == reminder_id, InterviewReminder.user_id == user_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def delete_reminder(
    db: AsyncSession, reminder_id: uuid.UUID, user_id: uuid.UUID
) -> bool:
    stmt = delete(InterviewReminder).where(
        InterviewReminder.id == reminder_id, InterviewReminder.user_id == user_id
    )
    res = await db.execute(stmt)
    await db.commit()
    return (res.rowcount or 0) > 0


async def fetch_due_reminders_for_update(
    db: AsyncSession, *, now: datetime, limit: int = 50
) -> list[InterviewReminder]:
    stmt = (
        select(InterviewReminder)
        .where(
            InterviewReminder.status == "scheduled",
            InterviewReminder.scheduled_for <= now,
        )
        .order_by(InterviewReminder.scheduled_for.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return list((await db.execute(stmt)).scalars())
