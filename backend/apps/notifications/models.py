from django.conf import settings
from django.db import models
from django.db.models import Q


class Kind(models.TextChoices):
    # for candidates
    INTERVIEW_REMINDER = "interview_reminder", "Interview coming up"
    INTERVIEW_WAITING = "interview_waiting", "Interview waiting"
    RESULTS_READY = "results_ready", "Results ready"
    PRACTICE_NUDGE = "practice_nudge", "Practice reminder"
    # for recruiters, about candidates on their templates
    CANDIDATE_SCHEDULED = "candidate_scheduled", "Interview scheduled"
    CANDIDATE_STARTED = "candidate_started", "Interview started"
    CANDIDATE_FINISHED = "candidate_finished", "Interview finished"
    # for admins
    AI_DEGRADED = "ai_degraded", "AI service problem"


class Category(models.TextChoices):
    """Emails are switched on or off per category, not per kind."""

    REMINDERS = "reminders", "Reminders"
    RESULTS = "results", "Results"
    ACTIVITY = "activity", "Candidate activity"
    SYSTEM = "system", "System alerts"


KIND_CATEGORY = {
    Kind.INTERVIEW_REMINDER: Category.REMINDERS, Kind.INTERVIEW_WAITING: Category.REMINDERS, Kind.PRACTICE_NUDGE: Category.REMINDERS,
    Kind.RESULTS_READY: Category.RESULTS, Kind.CANDIDATE_FINISHED: Category.RESULTS,
    Kind.CANDIDATE_SCHEDULED: Category.ACTIVITY, Kind.CANDIDATE_STARTED: Category.ACTIVITY,
    Kind.AI_DEGRADED: Category.SYSTEM,
}
CATEGORY_FIELD = {
    Category.REMINDERS: "email_reminders", Category.RESULTS: "email_results",
    Category.ACTIVITY: "email_activity", Category.SYSTEM: "email_system",
}
# What a person gets before they change anything. Activity (a note for every start) is the noisy one, so it is off.
PREFERENCE_DEFAULTS = {"email_reminders": True, "email_results": True, "email_activity": False, "email_system": True}


class NotificationPreference(models.Model):
    """Which kinds of email a person wants. In-app notifications are always shown; this only controls email."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences")
    email_reminders = models.BooleanField(default=PREFERENCE_DEFAULTS["email_reminders"])
    email_results = models.BooleanField(default=PREFERENCE_DEFAULTS["email_results"])
    email_activity = models.BooleanField(default=PREFERENCE_DEFAULTS["email_activity"])
    email_system = models.BooleanField(default=PREFERENCE_DEFAULTS["email_system"])
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences of {self.user}"


class Notification(models.Model):
    """One message for one person, shown in the app and (when wanted) sent by email.

    Email works like an outbox: a notification that should be emailed starts as `pending`, and the scheduled task
    (`manage.py notifications_tick`) sends it and records the result, so a slow or failing mail server never slows or
    breaks the request that caused the notification.
    """

    class EmailStatus(models.TextChoices):
        NONE = "none", "No email"
        PENDING = "pending", "Waiting to be sent"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Not sent"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30, choices=Kind.choices)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=200, blank=True)  # a path inside the app, like /interview/12
    data = models.JSONField(default=dict, blank=True)
    # Stops the same thing being announced twice, for example "results:12". Empty means no check.
    dedupe_key = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    email_status = models.CharField(max_length=10, choices=EmailStatus.choices, default=EmailStatus.NONE)
    email_attempts = models.PositiveSmallIntegerField(default=0)
    email_last_try_at = models.DateTimeField(null=True, blank=True)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    email_error = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "dedupe_key"], condition=~Q(dedupe_key=""), name="unique_notification_per_dedupe_key"),
        ]
        indexes = [
            models.Index(fields=["user", "read_at"], name="notif_user_read_idx"),
            models.Index(fields=["email_status", "created_at"], name="notif_email_outbox_idx"),
        ]

    def __str__(self):
        return f"{self.kind} for {self.user}"
