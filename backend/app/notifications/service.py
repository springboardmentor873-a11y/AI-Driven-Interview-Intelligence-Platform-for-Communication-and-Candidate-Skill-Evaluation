"""Notification creation helpers and safe integration with optional SMTP email."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.email import EmailSender
from app.notifications import repository

logger = logging.getLogger(__name__)


def _absolute_url(frontend_url: str | None, link_url: str | None) -> str | None:
    if not link_url:
        return None
    if link_url.startswith(("http://", "https://")):
        return link_url
    base = (frontend_url or "").rstrip("/")
    return f"{base}{link_url}" if base else link_url


async def emit_notification(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    kind: str,
    title: str,
    message: str,
    link_url: str | None = None,
    dedupe_key: str | None = None,
    metadata_json: dict[str, Any] | None = None,
    commit: bool = True,
    email_sender: EmailSender | None = None,
    to_email: str | None = None,
    frontend_url: str | None = None,
) -> bool:
    """Persist an in-app notification idempotently and send an email if SMTP is configured.

    Returns `True` if a new notification row was created.
    """
    _row, created = await repository.create_notification_idempotent(
        db,
        user_id=user_id,
        kind=kind,
        title=title,
        message=message,
        link_url=link_url,
        dedupe_key=dedupe_key,
        metadata_json=metadata_json,
    )
    if commit:
        await db.commit()

    if created and email_sender is not None and email_sender.is_configured and to_email:
        try:
            await email_sender.send_notification_email(
                to_email,
                subject=f"SmartHire AI — {title}",
                heading=title,
                body_lines=[message],
                action_url=_absolute_url(frontend_url, link_url),
                action_label="Open SmartHire AI",
            )
        except Exception as exc:
            logger.warning("Optional notification email failed: %s", type(exc).__name__)

    return created
