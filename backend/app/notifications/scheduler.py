"""Lightweight in-process reminder scheduler with row-locked PostgreSQL execution."""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from urllib.parse import quote
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.email import EmailSender
from app.core.clock import utcnow
from app.notifications import repository
from app.users import repository as users_repo

logger = logging.getLogger(__name__)


async def process_due_reminders_once(
    db: AsyncSession,
    *,
    email_sender: EmailSender | None = None,
    frontend_url: str | None = None,
    user_id_filter: str | None = None,
) -> int:
    """Promote scheduled reminders whose time has arrived into persistent notifications.

    Uses `FOR UPDATE SKIP LOCKED` so concurrent requests or worker ticks never emit
    duplicate notifications for the same reminder.
    """
    now = utcnow()
    due_items = await repository.fetch_due_reminders_for_update(db, now=now)
    if not due_items:
        return 0

    processed = 0
    for reminder in due_items:
        if user_id_filter and str(reminder.user_id) != str(user_id_filter):
            continue
        try:
            tz = ZoneInfo(reminder.timezone_name)
        except Exception:
            tz = ZoneInfo("UTC")

        local_dt = reminder.scheduled_for.astimezone(tz)
        formatted_local = local_dt.strftime("%b %d, %Y at %I:%M %p %Z")
        link_url = (
            "/app/interview"
            f"?role={quote(reminder.job_role)}"
            f"&category={quote(reminder.category)}"
            f"&difficulty={quote(reminder.difficulty)}"
        )
        note_clean = reminder.notes.strip() if reminder.notes else ""
        note_suffix = f" Note: {note_clean}" if note_clean else ""

        delay_seconds = max(0.0, (now - reminder.scheduled_for).total_seconds())
        overdue_note = (
            " (delivered after service wake-up)" if delay_seconds > 120 else ""
        )

        _, created = await repository.create_notification_idempotent(
            db,
            user_id=reminder.user_id,
            kind="interview_reminder",
            title=f"Practice Reminder: {reminder.job_role}",
            message=(
                f"Your {reminder.difficulty} {reminder.category} practice session "
                f"for {reminder.job_role} was scheduled for {formatted_local}"
                f"{overdue_note}.{note_suffix}"
            ),
            link_url=link_url,
            dedupe_key=f"reminder_due:{reminder.id}",
            metadata_json={
                "reminder_id": str(reminder.id),
                "job_role": reminder.job_role,
                "category": reminder.category,
                "difficulty": reminder.difficulty,
            },
        )
        reminder.status = "notified"
        reminder.notified_at = now
        processed += 1

        if created and email_sender is not None and email_sender.is_configured:
            user = await users_repo.get_by_id(db, reminder.user_id)
            if user is not None:
                base = (frontend_url or "").rstrip("/")
                action_url = f"{base}{link_url}" if base else link_url
                sent = await email_sender.send_notification_email(
                    user.email,
                    subject=f"SmartHire AI Reminder — {reminder.job_role} Practice",
                    heading=f"Time to practice: {reminder.job_role}",
                    body_lines=[
                        (
                            f"Your {reminder.difficulty} {reminder.category} "
                            f"mock interview reminder ({formatted_local}) is due."
                        ),
                        *([f"Focus notes: {note_clean}"] if note_clean else []),
                    ],
                    action_url=action_url,
                    action_label="Launch Interview Room",
                )
                if sent:
                    reminder.email_sent_at = utcnow()

    await db.commit()
    return processed


async def run_reminder_scheduler_loop(
    app: object,
    interval_seconds: int = 30,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Periodic asyncio loop running inside FastAPI lifespan."""
    from app.core.config import get_settings

    while not (stop_event and stop_event.is_set()):
        try:
            settings = get_settings()
            session_factory = getattr(app.state, "session_factory", None)
            email_sender = getattr(app.state, "email_sender", None)
            if session_factory is not None:
                async with session_factory() as db:
                    await process_due_reminders_once(
                        db,
                        email_sender=email_sender,
                        frontend_url=settings.frontend_url,
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Reminder scheduler tick skipped: %s", type(exc).__name__)

        if stop_event is not None:
            with suppress(TimeoutError):
                await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        else:
            await asyncio.sleep(interval_seconds)
