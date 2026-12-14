"""Creating notifications. Everything that wants to tell someone something goes through `notify()`."""
import logging

from django.db import IntegrityError, transaction

from .models import CATEGORY_FIELD, KIND_CATEGORY, PREFERENCE_DEFAULTS, Notification, NotificationPreference

logger = logging.getLogger(__name__)


def wants_email(user, kind):
    """Whether this person has email switched on for this kind of notification."""
    field = CATEGORY_FIELD[KIND_CATEGORY[kind]]
    preference = NotificationPreference.objects.filter(user=user).first()
    return getattr(preference, field) if preference else PREFERENCE_DEFAULTS[field]


def notify(user, kind, title, body="", link="", data=None, dedupe_key=""):
    """Tell one person something. Returns the notification, or None when it was a repeat (same dedupe key) or the
    person's account is switched off."""
    if user is None or not user.is_active:
        return None
    email = Notification.EmailStatus.PENDING if user.email and wants_email(user, kind) else Notification.EmailStatus.NONE
    try:
        with transaction.atomic():
            return Notification.objects.create(
                user=user, kind=kind, title=title[:200], body=body[:1000], link=link[:200], data=data or {},
                dedupe_key=dedupe_key[:120], email_status=email,
            )
    except IntegrityError:  # the same announcement already exists
        return None
