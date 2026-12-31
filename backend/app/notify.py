import logging, smtplib
from email.message import EmailMessage
from html import escape
from sqlalchemy.orm import Session
from .config import settings
from .models import Notification

log = logging.getLogger("smarthire.notify")


def _branded_html(subject: str, body: str) -> str:
    safe_sub = escape(subject)
    safe_body = escape(body).replace("\n", "<br/>")
    return f"""<!doctype html>
<html>
  <body style="margin:0;padding:24px;background:#020617;font-family:Inter,Arial,sans-serif;color:#e2e8f0;">
    <table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#0f172a;border:1px solid #1e293b;border-radius:12px;overflow:hidden;">
      <tr>
        <td style="padding:20px 24px;border-bottom:1px solid #1e293b;background:#090d1e;">
          <span style="font-size:18px;font-weight:700;color:#ffffff;letter-spacing:-0.02em;">SmartHire <span style="color:#22d3ee;">AI</span></span>
        </td>
      </tr>
      <tr>
        <td style="padding:24px;">
          <h2 style="margin:0 0 12px;font-size:16px;color:#f8fafc;">{safe_sub}</h2>
          <p style="margin:0;font-size:14px;line-height:1.6;color:#cbd5e1;">{safe_body}</p>
        </td>
      </tr>
      <tr>
        <td style="padding:14px 24px;border-top:1px solid #1e293b;font-size:11px;color:#64748b;">
          SmartHire AI &bull; Mock Interview &amp; Candidate Assessment Platform
        </td>
      </tr>
    </table>
  </body>
</html>"""


def notify(db: Session, user, kind: str, title: str, body: str = ""):
    from .fcm import send_push_to_user
    from .models import NotificationPreference
    db.add(Notification(user_id=user.id, kind=kind, title=title, body=body))
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    should_email = True
    if pref:
        if kind == "reminder" and not pref.email_reminders:
            should_email = False
        elif kind == "report_ready" and not pref.email_reports:
            should_email = False
        elif kind == "assignment" and not pref.email_assignments:
            should_email = False
        elif kind == "practice" and not pref.practice_reminders:
            should_email = False
    if should_email:
        send_email(user.email, title, body)
    send_push_to_user(db, user.id, kind, title)


def send_email(to: str, subject: str, body: str) -> bool:
    if not settings.smtp_host:
        log.info("SMTP not configured; email skipped (in-app notification still created)")
        return False
    try:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = settings.smtp_from, to, subject
        m.set_content(body)
        m.add_alternative(_branded_html(subject, body), subtype="html")
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as s:
            s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(m)
        return True
    except Exception as e:
        log.warning("email failed: %s", e)
        return False
