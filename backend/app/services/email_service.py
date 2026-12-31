import logging
import smtplib
from email.message import EmailMessage
from typing import Optional

from app.core.config import settings

logger = logging.getLogger("smarthire_ai.email")


class EmailNotificationService:
    """
    Server-side SMTP email notification helper.
    Uses only environment variables for credentials; never exposes them to frontend.
    Gracefully skips sending (returns False) if EMAIL_ENABLED is False or SMTP is unconfigured.
    """

    @staticmethod
    def is_configured() -> bool:
        return bool(
            settings.EMAIL_ENABLED
            and settings.SMTP_HOST
            and settings.SMTP_USER
            and settings.SMTP_PASSWORD
        )

    @classmethod
    def send_email(
        cls,
        to_email: Optional[str],
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
    ) -> bool:
        if not to_email:
            return False
        if not cls.is_configured():
            logger.debug(
                f"Email skipped (SMTP not enabled/configured) for {to_email}: {subject}"
            )
            return False

        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body_text)
        if body_html:
            msg.add_alternative(body_html, subtype="html")

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            logger.info(f"Sent email notification to {to_email}: {subject}")
            return True
        except Exception as exc:
            logger.warning(f"Failed to send email to {to_email}: {exc}")
            return False
