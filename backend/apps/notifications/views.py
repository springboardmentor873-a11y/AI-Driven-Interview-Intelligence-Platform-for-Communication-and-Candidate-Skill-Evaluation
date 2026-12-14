from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.exceptions import NotFound, ParseError, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from . import emails
from .models import CATEGORY_FIELD, KIND_CATEGORY, PREFERENCE_DEFAULTS, Category, Notification, NotificationPreference

User = get_user_model()

DEFAULT_LIMIT = 20
MAX_LIMIT = 50

# The email choices each kind of person sees, with what each one means for them
GROUPS = [
    {"key": "reminders", "category": Category.REMINDERS, "label": "Reminders",
     "roles": {"candidate": "Interviews coming up, interviews waiting to be finished, and a nudge when you have not practised for a week."}},
    {"key": "results", "category": Category.RESULTS, "label": "Results",
     "roles": {"candidate": "When your interview results are ready.", "recruiter": "When a candidate finishes an interview on one of your templates."}},
    {"key": "activity", "category": Category.ACTIVITY, "label": "Candidate activity",
     "roles": {"recruiter": "When a candidate schedules or starts an interview on one of your templates."}},
    {"key": "system", "category": Category.SYSTEM, "label": "System alerts", "roles": {"admin": "When the AI service is failing."}},
]


def _row(notification):
    return {
        "id": notification.id, "kind": notification.kind, "kind_label": notification.get_kind_display(), "title": notification.title,
        "body": notification.body, "link": notification.link, "created_at": notification.created_at.isoformat(), "read": notification.read_at is not None,
    }


def _mine(request):
    return Notification.objects.filter(user=request.user)


def _number(request, name, default, low, high):
    raw = request.query_params.get(name)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value is None or not low <= value <= high:
        raise ValidationError({name: f"Use a whole number from {low} to {high}."})
    return value


def drop_waiting_emails(user, categories, reason):
    """Emails already waiting for a category the person has just switched off are not sent."""
    kinds = [kind for kind, category in KIND_CATEGORY.items() if category in categories]
    Notification.objects.filter(user=user, kind__in=kinds, email_status=Notification.EmailStatus.PENDING).update(
        email_status=Notification.EmailStatus.SKIPPED, email_error=reason,
    )


class NotificationListView(APIView):
    """The signed-in person's notifications, newest first. ?unread=1, ?limit= (1 to 50, default 20), ?offset="""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = _mine(request)
        unread = queryset.filter(read_at__isnull=True).count()
        if request.query_params.get("unread") in ("1", "true"):
            queryset = queryset.filter(read_at__isnull=True)
        limit, offset = _number(request, "limit", DEFAULT_LIMIT, 1, MAX_LIMIT), _number(request, "offset", 0, 0, 1_000_000)
        return Response({
            "count": queryset.count(), "unread_count": unread, "limit": limit, "offset": offset,
            "results": [_row(n) for n in queryset[offset:offset + limit]],
        })


class UnreadCountView(APIView):
    """Just the number for the bell. It is asked for every minute, so it is one small query."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"unread_count": _mine(request).filter(read_at__isnull=True).count()})


class NotificationDetailView(APIView):
    """DELETE removes one of your notifications. Anyone else's is a 404."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        deleted, _ = _mine(request).filter(pk=pk).delete()
        if not deleted:
            raise NotFound("Notification not found.")
        return Response(status=204)


class MarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = _mine(request).filter(pk=pk).first()
        if notification is None:
            raise NotFound("Notification not found.")
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response({"id": notification.id, "read": True})


class MarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = _mine(request).filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"updated": updated})


def _groups(user):
    preference = NotificationPreference.objects.filter(user=user).first()
    return [
        {
            "key": group["key"], "label": group["label"], "description": group["roles"][user.role],
            "enabled": getattr(preference, CATEGORY_FIELD[group["category"]]) if preference else PREFERENCE_DEFAULTS[CATEGORY_FIELD[group["category"]]],
        }
        for group in GROUPS if user.role in group["roles"]
    ]


class PreferencesView(APIView):
    """Which emails the person wants. GET the choices that apply to their role, PATCH {"reminders": false, ...} to change them."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"groups": _groups(request.user)})

    def patch(self, request):
        allowed = {group["key"]: group for group in GROUPS if request.user.role in group["roles"]}
        data = request.data if isinstance(request.data, dict) else {}
        unknown = [key for key in data if key not in allowed]
        if unknown or not data:
            raise ValidationError({"detail": f"Send one or more of: {', '.join(allowed)}."})
        if any(not isinstance(value, bool) for value in data.values()):
            raise ValidationError({"detail": "Each value must be true or false."})
        preference, _ = NotificationPreference.objects.get_or_create(user=request.user)
        switched_off = set()
        for key, value in data.items():
            category = allowed[key]["category"]
            setattr(preference, CATEGORY_FIELD[category], value)
            if not value:
                switched_off.add(category)
        preference.save()
        if switched_off:
            drop_waiting_emails(request.user, switched_off, "Switched off in the settings.")
        return Response({"groups": _groups(request.user)})


class UnsubscribeThrottle(AnonRateThrottle):
    scope = "unsubscribe"


class UnsubscribeView(APIView):
    """The "stop all emails" link in every email. No sign-in, because the link is signed. POST {"token": "..."} (or ?token=)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [UnsubscribeThrottle]

    def post(self, request):
        token = request.query_params.get("token") or (request.data.get("token") if hasattr(request.data, "get") else None) or ""
        user_id = emails.user_id_from_token(token)
        user = User.objects.filter(pk=user_id).first() if user_id else None
        if user is None:
            raise ParseError("This link is not valid or has expired.")
        NotificationPreference.objects.update_or_create(
            user=user, defaults={"email_reminders": False, "email_results": False, "email_activity": False, "email_system": False},
        )
        Notification.objects.filter(user=user, email_status=Notification.EmailStatus.PENDING).update(
            email_status=Notification.EmailStatus.SKIPPED, email_error="Unsubscribed.",
        )
        return Response({"ok": True})
