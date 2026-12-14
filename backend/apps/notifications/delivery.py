"""Sending the emails that notifications are waiting to send (Milestone 4, Day 6).

`deliver_pending()` is the outbox runner. It sends what is waiting, records the result on each notification, retries
failures with a growing pause (2, 4, 8... minutes, up to an hour) and gives up after 5 tries. A person never gets more
than NOTIFY_DAILY_EMAIL_CAP emails in 24 hours, and an email still waiting after 2 days is dropped, since it is out of date.
"""
import logging
import smtplib
import socket
from collections import Counter
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db.models import Count, Q
from django.utils import timezone

from . import emails
from .models import Notification

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
MAX_AGE = timedelta(hours=48)
RECENT_FAILURES = 10
# When the mail server itself cannot be used, trying more messages in the same run only makes the same mistake again
SERVER_PROBLEMS = {"auth", "connection", "timeout"}


def classify_error(exc):
    """A short reason an email could not be sent."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "auth"
    if isinstance(exc, (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused)):
        return "refused"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, ConnectionError, socket.gaierror)):
        return "connection"
    return "other"


def describe(exc):
    """What went wrong, short, for the log. It never holds the password, only the server's own wording."""
    return f"{type(exc).__name__}: {' '.join(str(exc).split())[:150]}"[:200]


def build_message(notification, connection=None):
    subject, text, html, headers = emails.render(notification)
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [notification.user.email], headers=headers, connection=connection)
    message.attach_alternative(html, "text/html")
    return message


def _skip(notification, reason):
    notification.email_status = Notification.EmailStatus.SKIPPED
    notification.email_error = reason
    notification.save(update_fields=["email_status", "email_error"])


def deliver_pending(now=None, limit=50):
    """Send waiting emails. Returns how many were `sent`, `failed` for good, `retrying`, `skipped` or `waiting` for a retry."""
    now = now or timezone.now()
    result = Counter()
    waiting = (
        Notification.objects.filter(email_status=Notification.EmailStatus.PENDING).select_related("user").order_by("created_at", "id")[: limit * 3]
    )
    connection = None
    handled = 0
    try:
        for notification in waiting:
            if handled >= limit:
                break
            user = notification.user
            if not user.is_active or not user.email:
                _skip(notification, "The account is switched off or has no email address.")
                result["skipped"] += 1
                continue
            if now - notification.created_at > MAX_AGE:
                _skip(notification, "Too old to send.")
                result["skipped"] += 1
                continue
            pause = timedelta(minutes=min(2 ** notification.email_attempts, 60))
            if notification.email_last_try_at and now < notification.email_last_try_at + pause:
                result["waiting"] += 1
                continue
            sent_today = Notification.objects.filter(user=user, email_status=Notification.EmailStatus.SENT, email_sent_at__gte=now - timedelta(hours=24)).count()
            if sent_today >= settings.NOTIFY_DAILY_EMAIL_CAP:
                _skip(notification, "Daily email limit reached.")
                result["skipped"] += 1
                continue

            handled += 1
            connection = connection or get_connection()
            try:
                build_message(notification, connection).send()
            except Exception as exc:  # noqa: BLE001 - one bad send must not stop the others
                kind = classify_error(exc)
                notification.email_attempts += 1
                notification.email_last_try_at = now
                notification.email_error = describe(exc)
                gave_up = notification.email_attempts >= MAX_ATTEMPTS
                if gave_up:
                    notification.email_status = Notification.EmailStatus.FAILED
                notification.save(update_fields=["email_attempts", "email_last_try_at", "email_error", "email_status"])
                result["failed" if gave_up else "retrying"] += 1
                logger.warning("Email for notification %s failed (%s): %s", notification.id, kind, notification.email_error)
                if kind in SERVER_PROBLEMS:
                    break
            else:
                notification.email_status = Notification.EmailStatus.SENT
                notification.email_sent_at = now
                notification.email_error = ""
                notification.save(update_fields=["email_status", "email_sent_at", "email_error"])
                result["sent"] += 1
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:  # noqa: BLE001
                pass
    return dict(result)


def mask_email(address):
    """a***@gmail.com"""
    name, _, domain = (address or "").partition("@")
    return f"{name[:1]}***@{domain}" if domain else ""


def backend_kind():
    backend = settings.EMAIL_BACKEND
    return "smtp" if backend.endswith("smtp.EmailBackend") else "console" if backend.endswith("console.EmailBackend") else "other"


def overview(now=None):
    """What the admin's email page shows: how mail is set up, how it is going, and the latest problems."""
    now = now or timezone.now()
    day = now - timedelta(hours=24)
    counts = Notification.objects.aggregate(
        pending=Count("id", filter=Q(email_status=Notification.EmailStatus.PENDING)),
        retrying=Count("id", filter=Q(email_status=Notification.EmailStatus.PENDING, email_attempts__gt=0)),
        sent=Count("id", filter=Q(email_status=Notification.EmailStatus.SENT, email_sent_at__gte=day)),
        failed=Count("id", filter=Q(email_status=Notification.EmailStatus.FAILED, email_last_try_at__gte=day)),
    )
    problems = Notification.objects.filter(email_attempts__gt=0).exclude(email_error="").select_related("user").order_by("-email_last_try_at")[:RECENT_FAILURES]
    kind = backend_kind()
    return {
        "backend": kind,
        "configured": kind == "smtp",
        "host": settings.EMAIL_HOST if kind == "smtp" else "",
        "port": settings.EMAIL_PORT if kind == "smtp" else None,
        "uses_tls": bool(settings.EMAIL_USE_TLS) if kind == "smtp" else None,
        "account": mask_email(settings.EMAIL_HOST_USER),
        "from_address": settings.DEFAULT_FROM_EMAIL,
        "app_url": settings.FRONTEND_URL,
        "daily_limit_per_person": settings.NOTIFY_DAILY_EMAIL_CAP,
        "stats": {"waiting": counts["pending"], "retrying": counts["retrying"], "sent_last_24_hours": counts["sent"], "failed_last_24_hours": counts["failed"]},
        "recent_problems": [
            {"at": n.email_last_try_at.isoformat() if n.email_last_try_at else None, "kind": n.kind, "to": mask_email(n.user.email), "attempts": n.email_attempts,
             "status": n.email_status, "error": n.email_error}
            for n in problems
        ],
    }


def send_test_email(user):
    """One real email to the admin's own address, to check the mail settings. Never raises."""
    kind = backend_kind()
    try:
        message = EmailMultiAlternatives(
            "SmartHire: test email", "This is a test email from SmartHire. If you can read it, sending email works.",
            settings.DEFAULT_FROM_EMAIL, [user.email], connection=get_connection(timeout=settings.EMAIL_TIMEOUT) if kind == "smtp" else get_connection(),
        )
        message.attach_alternative("<p>This is a test email from <strong>SmartHire</strong>. If you can read it, sending email works.</p>", "text/html")
        message.send()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": kind, "error_kind": classify_error(exc), "message": describe(exc)}
    return {"ok": True, "backend": kind, "to": mask_email(user.email)}
