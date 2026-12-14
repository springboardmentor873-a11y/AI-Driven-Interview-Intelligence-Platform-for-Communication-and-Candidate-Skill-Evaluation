"""Turning a notification into an email (Milestone 4, Day 6).

Every piece of user text is escaped, the subject cannot contain line breaks, and each email carries a one-click
"stop all emails" link (also sent as the List-Unsubscribe header, which mail apps show as an Unsubscribe button).
"""
from django.conf import settings
from django.core import signing
from django.utils.html import escape

from .models import Kind

SALT = "smarthire.notifications.unsubscribe"
TOKEN_MAX_AGE = 365 * 24 * 3600  # an old email's link keeps working for a year

BUTTONS = {
    Kind.INTERVIEW_REMINDER: "Open my interview", Kind.INTERVIEW_WAITING: "Open my interview", Kind.RESULTS_READY: "See my results",
    Kind.PRACTICE_NUDGE: "Start practising", Kind.CANDIDATE_SCHEDULED: "See sessions", Kind.CANDIDATE_STARTED: "See sessions",
    Kind.CANDIDATE_FINISHED: "Open the report", Kind.AI_DEGRADED: "Open AI settings",
}


def app_url(path=""):
    return settings.FRONTEND_URL.rstrip("/") + path


def unsubscribe_token(user):
    return signing.dumps({"u": user.id}, salt=SALT)


def user_id_from_token(token):
    """The user id in a valid, unexpired token, or None."""
    try:
        return int(signing.loads(token, salt=SALT, max_age=TOKEN_MAX_AGE)["u"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None


def one_line(text, limit=150):
    """Text with no line breaks (an email subject must not have any), cut to a length."""
    return " ".join(str(text).split())[:limit]


def render(notification):
    """`(subject, plain text, html, headers)` for one notification."""
    user = notification.user
    token = unsubscribe_token(user)
    subject = "SmartHire: " + one_line(notification.title)
    link = app_url(notification.link) if notification.link else app_url("/dashboard")
    button = BUTTONS.get(notification.kind, "Open SmartHire")
    settings_url = app_url("/notifications/settings")
    stop_url = app_url(f"/unsubscribe?token={token}")

    text = f"{notification.title}\n\n{notification.body}\n\n{button}: {link}\n\n--\nChange which emails you get: {settings_url}\nStop all emails: {stop_url}\n"
    body_html = escape(notification.body).replace("\n", "<br>")
    html = f"""<!doctype html>
<html><body style="margin:0;background:#f4f2fb;font-family:Arial,Helvetica,sans-serif;color:#1f2430">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:12px">
<tr><td style="padding:20px 28px;border-bottom:1px solid #eeeaf8"><strong style="color:#6d28d9;font-size:18px">SmartHire</strong></td></tr>
<tr><td style="padding:28px">
<h1 style="font-size:20px;line-height:1.3;margin:0 0 12px">{escape(notification.title)}</h1>
<p style="font-size:15px;line-height:1.6;margin:0 0 24px;color:#374151">{body_html}</p>
<a href="{escape(link)}" style="display:inline-block;background:#6d28d9;color:#ffffff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:8px">{escape(button)}</a>
</td></tr>
<tr><td style="padding:16px 28px;border-top:1px solid #eeeaf8;font-size:12px;line-height:1.6;color:#6b7280">
You get this email because of your SmartHire notification settings.<br>
<a href="{escape(settings_url)}" style="color:#6d28d9">Change which emails you get</a> &middot; <a href="{escape(stop_url)}" style="color:#6d28d9">Stop all emails</a>
</td></tr></table></td></tr></table></body></html>"""
    headers = {
        "List-Unsubscribe": f"<{settings.PUBLIC_API_URL.rstrip('/')}/api/notifications/unsubscribe/?token={token}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }
    return subject, text, html, headers
