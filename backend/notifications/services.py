import logging
from django.conf import settings
from django.core.mail import send_mail
from .models import Notification

logger = logging.getLogger(__name__)


def notify_user(user, title, message, category='system', link='', send_email=True):
    """
    Creates an in-app Notification and optionally dispatches an email via Django's configured EMAIL_BACKEND.
    """
    email_sent = False
    if send_email and getattr(user, 'email', None):
        try:
            send_mail(
                subject=f"[SmartHire AI] {title}",
                message=message,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@smarthire.ai'),
                recipient_list=[user.email],
                fail_silently=True,
            )
            email_sent = True
        except Exception as e:
            logger.warning(f"Email notification dispatch warning for {user.email}: {e}")

    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        category=category,
        link=link,
        email_dispatched=email_sent,
    )
