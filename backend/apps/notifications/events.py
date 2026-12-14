"""Things that happen in an interview and who should hear about them (Milestone 4, Day 6).

These are called from the interview views. A problem in here must never break an interview, so every function logs
and carries on if anything goes wrong. Each announcement has a dedupe key, so repeating a request (scoring twice, a
double click on Start) never tells anyone twice.
"""
import functools
import logging

from django.utils import timezone

from apps.scoring.models import Score

from .models import Kind
from .service import notify

logger = logging.getLogger(__name__)


def _safely(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Exception:  # noqa: BLE001 - a notification problem must not break the request
            logger.exception("Could not create notifications in %s", function.__name__)
            return None

    return wrapper


def display_name(user):
    return f"{user.first_name} {user.last_name}".strip() or user.email.split("@")[0]


def interview_label(session):
    return session.template.title if session.template_id and session.template else f"{session.get_interview_type_display()} interview"


def when(moment):
    """A time as people read it, in the server's time zone."""
    return timezone.localtime(moment).strftime("%a %d %b, %H:%M").replace(" 0", " ")


def _recruiter(session):
    """The recruiter who owns the template, if the interview was taken on one."""
    return session.template.created_by if session.template_id and session.template else None


@_safely
def session_scheduled(session):
    """A candidate planned an interview for later: tell the recruiter whose template it is."""
    owner = _recruiter(session)
    if not session.scheduled_at or owner is None:
        return
    notify(
        owner, Kind.CANDIDATE_SCHEDULED, f"{display_name(session.candidate)} scheduled {interview_label(session)}",
        f"Planned for {when(session.scheduled_at)}.", "/recruiter/analytics?tab=sessions", {"session_id": session.id}, f"scheduled:{session.id}",
    )


@_safely
def session_started(session):
    owner = _recruiter(session)
    if owner is None:
        return
    notify(
        owner, Kind.CANDIDATE_STARTED, f"{display_name(session.candidate)} started {interview_label(session)}",
        "You can follow it live on the Sessions tab.", "/recruiter/analytics?tab=sessions", {"session_id": session.id}, f"started:{session.id}",
    )


@_safely
def session_scored(session):
    """The scores are ready: tell the candidate, and the recruiter if it was on their template."""
    score = Score.objects.filter(session=session).first()
    if score is None or score.overall_score is None:
        return
    label = interview_label(session)
    points = f"{score.overall_score:.1f}".removesuffix(".0")
    rating = Score.Rating(score.rating).label if score.rating else ""
    summary = f"Overall score {points} out of 100" + (f" ({rating})" if rating else "") + "."
    notify(
        session.candidate, Kind.RESULTS_READY, "Your interview results are ready", f"{label}: {summary}",
        f"/interview/{session.id}", {"session_id": session.id}, f"results:{session.id}",
    )
    owner = _recruiter(session)
    if owner is not None:
        notify(
            owner, Kind.CANDIDATE_FINISHED, f"{display_name(session.candidate)} finished {label}", f"{summary} Open the report for skills and weak areas.",
            f"/recruiter/candidates/{session.candidate_id}", {"session_id": session.id, "candidate_id": session.candidate_id}, f"finished:{session.id}",
        )
