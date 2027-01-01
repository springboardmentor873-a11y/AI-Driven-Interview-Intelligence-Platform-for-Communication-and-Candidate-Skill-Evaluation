import logging

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.accounts.models import User
from .models import Interview, Notification


logger = logging.getLogger(__name__)


def _can_send_candidate_email(recipient, *, is_reminder=False):
    if getattr(recipient, "role", None) != User.Role.CANDIDATE:
        return False
    if not (getattr(settings, "EMAIL_HOST", "") and getattr(recipient, "email", "")):
        return False
    if is_reminder and not getattr(recipient, "email_reminders_enabled", True):
        return False
    backend = str(getattr(settings, "EMAIL_BACKEND", ""))
    if backend.endswith("smtp.EmailBackend") and not (
        getattr(settings, "EMAIL_HOST_USER", "") and getattr(settings, "EMAIL_HOST_PASSWORD", "")
    ):
        logger.debug("Skipping SMTP email: EMAIL_HOST_USER or EMAIL_HOST_PASSWORD not configured")
        return False
    try:
        validate_email(recipient.email)
    except ValidationError:
        logger.warning("Skipping email notification: invalid recipient email for user %s", recipient.pk)
        return False
    return True


def _deliver_notification_email(*, recipient, title, message, interview=None, is_reminder=False):
    if not _can_send_candidate_email(recipient, is_reminder=is_reminder):
        return False
    context = {
        "recipient_name": recipient.get_full_name() or recipient.username,
        "title": title,
        "message": message,
        "target_role": getattr(interview, "target_role", "") if interview is not None else "",
    }
    try:
        text_body = render_to_string("emails/notification.txt", context)
        html_body = render_to_string("emails/notification.html", context)
        send_mail(
            subject=f"[SmartHire AI] {title}",
            message=text_body,
            html_message=html_body,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@smarthire.local"),
            recipient_list=[recipient.email],
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception("Optional SMTP email notification failed for user %s", recipient.pk)
        return False


def _send_optional_email(*, recipient, title, message, interview=None, is_reminder=False):
    if not _can_send_candidate_email(recipient, is_reminder=is_reminder):
        return False
    try:
        from .tasks import send_notification_email_task

        send_notification_email_task.delay(
            recipient_id=recipient.pk,
            title=title,
            message=message,
            interview_id=interview.pk if interview is not None else None,
            is_reminder=is_reminder,
        )
        return True
    except Exception:
        logger.warning(
            "Async email dispatch unavailable for user %s; falling back to direct delivery",
            recipient.pk,
        )
        return _deliver_notification_email(
            recipient=recipient,
            title=title,
            message=message,
            interview=interview,
            is_reminder=is_reminder,
        )


def create_notification(
    *,
    recipient,
    title,
    message,
    category=Notification.Category.INTERVIEW,
    interview=None,
    deduplicate=False,
    dedup_key=None,
    is_reminder=False,
):
    """Create a notification for a user, with optional idempotent deduplication."""
    clean_title = str(title or "")[:160]
    prefix = (dedup_key or clean_title)[:80]

    with transaction.atomic():
        if deduplicate:
            if interview is not None:
                # Evaluate SELECT ... FOR UPDATE on the parent interview row so
                # concurrent workers serialize before checking/inserting.
                Interview.objects.select_for_update().filter(
                    pk=interview.pk
                ).values_list("pk", flat=True).first()
            existing = (
                Notification.objects.filter(
                    recipient=recipient,
                    interview=interview,
                    category=category,
                    title__startswith=prefix,
                )
                .order_by("-created_at")
                .first()
            )
            if existing is not None:
                existing._was_created = False
                return existing

        note = Notification.objects.create(
            recipient=recipient,
            interview=interview,
            title=clean_title,
            message=message,
            category=category,
        )
        note._was_created = True

    _send_optional_email(
        recipient=recipient,
        title=clean_title,
        message=message,
        interview=interview,
        is_reminder=is_reminder,
    )
    return note


def notify_interview_completed(interview):
    """Notify candidate and active recruiters when an interview is completed."""
    create_notification(
        recipient=interview.candidate,
        interview=interview,
        category=Notification.Category.INTERVIEW,
        title=f"Interview completed: {interview.target_role}",
        message=(
            "Your mock interview is complete. Your recording and assessment "
            "pipeline are processing automatically."
        ),
        deduplicate=True,
        dedup_key="Interview completed:",
    )

    recruiters = User.objects.filter(role=User.Role.RECRUITER, is_active=True)
    for recruiter in recruiters:
        create_notification(
            recipient=recruiter,
            interview=interview,
            category=Notification.Category.INTERVIEW,
            title=f"Candidate completed interview: {interview.candidate.username}",
            message=(
                f"{interview.candidate.username} completed a {interview.get_interview_type_display()} "
                f"interview for {interview.target_role}."
            ),
            deduplicate=True,
            dedup_key="Candidate completed interview:",
        )


def notify_assessment_ready(interview, assessment):
    """Notify candidate and active recruiters when assessment results are ready."""
    score_text = (
        f"Overall score: {assessment.overall_score} ({assessment.rating})."
        if assessment.overall_score is not None
        else "Partial assessment results are available (some metrics unavailable)."
    )

    create_notification(
        recipient=interview.candidate,
        interview=interview,
        category=Notification.Category.ASSESSMENT,
        title=f"Assessment results ready: {interview.target_role}",
        message=f"Your interview assessment is ready. {score_text}",
        deduplicate=True,
        dedup_key="Assessment results ready:",
    )

    recruiters = User.objects.filter(role=User.Role.RECRUITER, is_active=True)
    for recruiter in recruiters:
        create_notification(
            recipient=recruiter,
            interview=interview,
            category=Notification.Category.ASSESSMENT,
            title=f"Assessment completed: {interview.candidate.username}",
            message=(
                f"Assessment finalized for {interview.candidate.username} "
                f"({interview.target_role}). {score_text}"
            ),
            deduplicate=True,
            dedup_key="Assessment completed:",
        )


def notify_interview_scheduled(interview):
    """Notify candidate when an interview is scheduled."""
    if not interview.scheduled_at:
        return None
    scheduled_str = timezone.localtime(interview.scheduled_at).strftime("%Y-%m-%d %H:%M %Z")
    return create_notification(
        recipient=interview.candidate,
        interview=interview,
        category=Notification.Category.INTERVIEW,
        title=f"Interview scheduled: {interview.target_role}",
        message=(
            f"Your {interview.get_interview_type_display()} mock interview for "
            f"{interview.target_role} is confirmed for {scheduled_str}."
        ),
        deduplicate=True,
        dedup_key="Interview scheduled:",
    )


def notify_interview_rescheduled(interview):
    """Notify candidate when a scheduled interview date/time changes."""
    if not interview.scheduled_at:
        return None
    scheduled_str = timezone.localtime(interview.scheduled_at).strftime("%Y-%m-%d %H:%M %Z")
    return create_notification(
        recipient=interview.candidate,
        interview=interview,
        category=Notification.Category.INTERVIEW,
        title=f"Interview rescheduled ({scheduled_str}): {interview.target_role}",
        message=(
            f"Your {interview.get_interview_type_display()} mock interview for "
            f"{interview.target_role} has been updated to {scheduled_str}."
        ),
        deduplicate=True,
        dedup_key=f"Interview rescheduled ({scheduled_str}):",
    )


def notify_interview_cancelled(interview):
    """Notify candidate when an interview session is cancelled/abandoned."""
    return create_notification(
        recipient=interview.candidate,
        interview=interview,
        category=Notification.Category.INTERVIEW,
        title=f"Interview cancelled: {interview.target_role}",
        message=(
            f"Your {interview.get_interview_type_display()} mock interview for "
            f"{interview.target_role} has been cancelled."
        ),
        deduplicate=True,
        dedup_key="Interview cancelled:",
    )


def notify_admin_event(*, title, message, interview=None, deduplicate=False, dedup_key=None):
    """Notify all active platform administrators of an important platform event."""
    admins = User.objects.filter(role=User.Role.ADMIN, is_active=True)
    created = []
    for admin in admins:
        created.append(
            create_notification(
                recipient=admin,
                interview=interview,
                category=Notification.Category.ALERT,
                title=title,
                message=message,
                deduplicate=deduplicate,
                dedup_key=dedup_key,
            )
        )
    return created
