"""The checks that run on a timer (Milestone 4, Day 6): reminders, nudges and the AI health alert.

`run_due()` is safe to run as often as you like. Every notification it makes has a dedupe key, so running it every
minute (or twice in a row) announces each thing once.
"""
from collections import Counter
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Exists, Max, OuterRef, Q
from django.utils import timezone

from apps.interviews.models import InterviewSession
from apps.system.models import AICall

from .events import interview_label, when
from .models import Kind, Notification
from .service import notify

User = get_user_model()

BATCH = 200                      # at most this many of each kind per run, so one run is always short
FIRST_REMINDER = timedelta(hours=24)
LAST_REMINDER = timedelta(hours=1)
MIN_LEAD_FOR_FIRST = timedelta(hours=25)     # no "tomorrow" reminder for something booked this afternoon
MIN_LEAD_FOR_LAST = timedelta(minutes=70)    # and no "in an hour" reminder for something booked 20 minutes ahead
MISSED_AFTER = timedelta(hours=2)
FORGET_AFTER = timedelta(days=7)             # nothing is announced about interviews older than this
UNFINISHED_AFTER = timedelta(hours=3)
NOT_STARTED_AFTER = timedelta(hours=24)
NUDGE_AFTER = timedelta(days=7)              # no interview for a week
NUDGE_GIVE_UP = timedelta(days=90)           # after three months of quiet, stop asking
NUDGE_EVERY = timedelta(days=14)
AI_WINDOW = timedelta(hours=1)
AI_MIN_CALLS = 5
AI_ALERT_BELOW = 50                          # percent of calls that worked
READ_KEEP = timedelta(days=90)
ALL_KEEP = timedelta(days=180)


def _scheduled_reminders(now):
    made = 0
    sessions = (
        InterviewSession.objects.filter(
            status=InterviewSession.Status.SCHEDULED, scheduled_at__isnull=False, scheduled_at__lte=now + FIRST_REMINDER, scheduled_at__gte=now - FORGET_AFTER,
        ).select_related("candidate", "template")[:BATCH]
    )
    for session in sessions:
        lead = session.scheduled_at - session.created_at
        remaining = session.scheduled_at - now
        label = interview_label(session)
        if timedelta(hours=1) < remaining <= FIRST_REMINDER and lead >= MIN_LEAD_FOR_FIRST and remaining > timedelta(hours=2):
            made += bool(notify(session.candidate, Kind.INTERVIEW_REMINDER, "Your interview is coming up", f"{label} is planned for {when(session.scheduled_at)}. Open it when you are ready.",
                                f"/interview/{session.id}", {"session_id": session.id}, f"reminder-first:{session.id}"))
        if timedelta(0) < remaining <= LAST_REMINDER and lead >= MIN_LEAD_FOR_LAST:
            made += bool(notify(session.candidate, Kind.INTERVIEW_REMINDER, "Your interview starts soon", f"{label} is planned for {when(session.scheduled_at)}. Find a quiet place and open it.",
                                f"/interview/{session.id}", {"session_id": session.id}, f"reminder-last:{session.id}"))
        if remaining <= -MISSED_AFTER:
            made += bool(notify(session.candidate, Kind.INTERVIEW_WAITING, "You missed your scheduled interview", f"{label} was planned for {when(session.scheduled_at)}. You can still start it now.",
                                f"/interview/{session.id}", {"session_id": session.id}, f"missed:{session.id}"))
    return made


def _waiting(now):
    made = 0
    unfinished = InterviewSession.objects.filter(
        status=InterviewSession.Status.IN_PROGRESS, started_at__lte=now - UNFINISHED_AFTER, started_at__gte=now - FORGET_AFTER,
    ).select_related("candidate", "template")[:BATCH]
    for session in unfinished:
        made += bool(notify(session.candidate, Kind.INTERVIEW_WAITING, "Pick up where you left off", f"{interview_label(session)} is still open. Finish it to get your results.",
                            f"/interview/{session.id}", {"session_id": session.id}, f"unfinished:{session.id}"))
    not_started = InterviewSession.objects.filter(
        status=InterviewSession.Status.SCHEDULED, scheduled_at__isnull=True, created_at__lte=now - NOT_STARTED_AFTER, created_at__gte=now - FORGET_AFTER,
    ).select_related("candidate", "template")[:BATCH]
    for session in not_started:
        made += bool(notify(session.candidate, Kind.INTERVIEW_WAITING, "Your interview is waiting for you", f"{interview_label(session)} is ready whenever you are.",
                            f"/interview/{session.id}", {"session_id": session.id}, f"ready:{session.id}"))
    return made


def _practice_nudges(now):
    """Candidates who have practised before, have nothing open, and have been quiet for a week. Once every two weeks at most."""
    recently_nudged = Notification.objects.filter(user=OuterRef("pk"), kind=Kind.PRACTICE_NUDGE, created_at__gte=now - NUDGE_EVERY)
    candidates = (
        User.objects.filter(role=User.Role.CANDIDATE, is_active=True)
        .annotate(
            last_done=Max("interview_sessions__ended_at", filter=Q(interview_sessions__status=InterviewSession.Status.COMPLETED)),
            open_now=Count("interview_sessions", filter=Q(interview_sessions__status__in=[InterviewSession.Status.SCHEDULED, InterviewSession.Status.IN_PROGRESS])),
        )
        .filter(last_done__lte=now - NUDGE_AFTER, last_done__gte=now - NUDGE_GIVE_UP, open_now=0)
        .exclude(Exists(recently_nudged))[:BATCH]
    )
    made = 0
    for user in candidates:
        days = (now - user.last_done).days
        made += bool(notify(user, Kind.PRACTICE_NUDGE, "Keep your practice going", f"It has been {days} days since your last interview. A short one keeps your skills sharp.",
                            "/interview", {}, f"nudge:{now:%G-W%V}"))
    return made


def _ai_health(now):
    """Tell the admins when most AI calls in the last hour failed (once every 6 hours)."""
    window = AICall.objects.filter(created_at__gte=now - AI_WINDOW).aggregate(calls=Count("id"), worked=Count("id", filter=Q(ok=True)))
    if window["calls"] < AI_MIN_CALLS or 100 * window["worked"] / window["calls"] >= AI_ALERT_BELOW:
        return 0
    failed = window["calls"] - window["worked"]
    made = 0
    for admin in User.objects.filter(role=User.Role.ADMIN, is_active=True):
        made += bool(notify(
            admin, Kind.AI_DEGRADED, "The AI service is failing", f"{failed} of {window['calls']} AI calls failed in the last hour. Interviews are using the built-in fallbacks until it recovers.",
            "/admin/analytics?tab=ai", {"calls": window["calls"], "failed": failed}, f"ai-degraded:{now:%Y%m%d}-{now.hour // 6}",
        ))
    return made


def _cleanup(now):
    old_read = Notification.objects.filter(read_at__lt=now - READ_KEEP).delete()[0]
    very_old = Notification.objects.filter(created_at__lt=now - ALL_KEEP).delete()[0]
    return old_read + very_old


def run_due(now=None):
    """Make every notification that is due. Returns how many of each kind of thing were made."""
    now = now or timezone.now()
    made = Counter()
    for name, step in (("reminders", _scheduled_reminders), ("waiting", _waiting), ("nudges", _practice_nudges), ("ai_alerts", _ai_health), ("cleaned_up", _cleanup)):
        made[name] = step(now)
    return dict(made)
