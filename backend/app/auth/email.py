"""Outbound email delivery protocol, Brevo HTTPS sender, SMTP sender, and safe fallback."""

from __future__ import annotations

import asyncio
import html
import logging
import smtplib
from collections.abc import Sequence
from email.message import EmailMessage
from email.utils import formataddr
from typing import TYPE_CHECKING, Protocol

import httpx

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


class EmailSender(Protocol):
    is_configured: bool

    async def send_password_reset(self, to_email: str, reset_url: str) -> bool: ...

    async def send_notification_email(
        self,
        to_email: str,
        *,
        subject: str,
        heading: str,
        body_lines: Sequence[str],
        action_url: str | None = None,
        action_label: str | None = None,
    ) -> bool: ...


def _is_valid_email_addr(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned) or cleaned.count("@") != 1:
        return False
    local, domain = cleaned.split("@", 1)
    return bool(
        local and "." in domain and not domain.startswith(".") and not domain.endswith(".")
    )


def _render_email_content(
    *,
    heading: str,
    body_lines: Sequence[str],
    action_url: str | None = None,
    action_label: str | None = None,
) -> tuple[str, str]:
    """Render shared plain-text and HTML email bodies cleanly."""
    plain_parts = [heading, "", *body_lines]
    if action_url:
        plain_parts.extend(["", f"{action_label or 'Open link'}: {action_url}"])
    plain_parts.extend(["", "— SmartHire AI"])
    plain_text = "\n".join(plain_parts)

    escaped_heading = html.escape(heading)
    escaped_paragraphs = "".join(
        "<p style='margin:0 0 12px 0;color:#334155;font-size:14px;line-height:1.6;'>"
        f"{html.escape(line)}</p>"
        for line in body_lines
    )
    cta_html = ""
    if action_url:
        safe_url = html.escape(action_url, quote=True)
        safe_lbl = html.escape(action_label or "Open SmartHire AI")
        cta_html = (
            "<p style='margin:20px 0 8px 0;'>"
            f"<a href='{safe_url}' style='display:inline-block;padding:10px 18px;"
            "background:#4f46e5;color:#ffffff;text-decoration:none;border-radius:8px;"
            f"font-weight:600;font-size:14px;'>{safe_lbl}</a></p>"
        )

    html_body = (
        "<!doctype html><html>"
        "<body style='font-family:Arial,sans-serif;background:#f8fafc;padding:24px;'>"
        "<div style='max-width:560px;margin:0 auto;background:#ffffff;"
        "border:1px solid #e2e8f0;border-radius:12px;padding:24px;'>"
        "<div style='font-size:12px;font-weight:700;letter-spacing:0.06em;"
        "color:#4f46e5;margin-bottom:8px;'>SMARTHIRE AI</div>"
        f"<h2 style='margin:0 0 16px 0;color:#0f172a;font-size:18px;'>{escaped_heading}</h2>"
        f"{escaped_paragraphs}{cta_html}"
        "<hr style='border:none;border-top:1px solid #e2e8f0;margin:20px 0;' />"
        "<p style='margin:0;color:#64748b;font-size:12px;'>"
        "This is an automated notification from SmartHire AI.</p>"
        "</div></body></html>"
    )
    return plain_text, html_body


class UnconfiguredEmailSender:
    """Default sender when outbound email delivery is not configured.

    Never claims an email was sent and never logs sensitive links or tokens.
    """

    is_configured: bool = False

    async def send_password_reset(self, to_email: str, reset_url: str) -> bool:
        logger.warning("Password reset requested but outbound email delivery is not configured.")
        return False

    async def send_notification_email(
        self,
        to_email: str,
        *,
        subject: str,
        heading: str,
        body_lines: Sequence[str],
        action_url: str | None = None,
        action_label: str | None = None,
    ) -> bool:
        logger.info("Notification email skipped (email unconfigured) subject=%s", subject)
        return False


class _BaseEmailSender:
    """Shared password reset and notification email formatting across configured providers."""

    is_configured: bool = True

    async def _deliver_rendered(
        self,
        *,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> bool:
        raise NotImplementedError

    async def send_password_reset(self, to_email: str, reset_url: str) -> bool:
        text_content, html_content = _render_email_content(
            heading="Password reset request",
            body_lines=[
                "We received a request to reset the password for your SmartHire AI account.",
                (
                    "Use the button below to choose a new password. "
                    "This link expires shortly and can only be used once."
                ),
                "If you did not request a password reset, you can safely ignore this message.",
            ],
            action_url=reset_url,
            action_label="Reset Password",
        )
        return await self._deliver_rendered(
            to_email=to_email,
            subject="Reset your SmartHire AI password",
            text_content=text_content,
            html_content=html_content,
        )

    async def send_notification_email(
        self,
        to_email: str,
        *,
        subject: str,
        heading: str,
        body_lines: Sequence[str],
        action_url: str | None = None,
        action_label: str | None = None,
    ) -> bool:
        text_content, html_content = _render_email_content(
            heading=heading,
            body_lines=body_lines,
            action_url=action_url,
            action_label=action_label,
        )
        return await self._deliver_rendered(
            to_email=to_email,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
        )


class BrevoEmailSender(_BaseEmailSender):
    """Non-blocking HTTPS transactional email sender using Brevo API v3."""

    def __init__(self, settings: Settings) -> None:
        self._api_key = settings.brevo_api_key.get_secret_value().strip()
        self._from_email = settings.brevo_from_email.strip()
        self._from_name = settings.brevo_from_name.strip() or "SmartHire AI"
        self._timeout_seconds = float(settings.brevo_timeout_seconds)
        self.is_configured = bool(
            self._api_key
            and "REPLACE_WITH" not in self._api_key
            and "your-brevo" not in self._api_key.lower()
            and _is_valid_email_addr(self._from_email)
        )

    def __repr__(self) -> str:
        return (
            f"BrevoEmailSender(from_email={self._from_email!r}, "
            f"is_configured={self.is_configured})"
        )

    async def _deliver_rendered(
        self,
        *,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> bool:
        if not self.is_configured:
            logger.warning("Brevo email delivery skipped because configuration is incomplete.")
            return False

        payload = {
            "sender": {
                "name": self._from_name,
                "email": self._from_email,
            },
            "to": [{"email": to_email}],
            "subject": subject,
            "htmlContent": html_content,
            "textContent": text_content,
        }
        headers = {
            "api-key": self._api_key,
            "accept": "application/json",
            "content-type": "application/json",
        }
        timeout = httpx.Timeout(self._timeout_seconds, connect=min(5.0, self._timeout_seconds))
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(BREVO_API_URL, headers=headers, json=payload)
            if 200 <= response.status_code < 300:
                return True
            logger.error("Brevo email delivery failed with status=%s", response.status_code)
            return False
        except httpx.TimeoutException:
            logger.error("Brevo email delivery timed out after %.1fs", self._timeout_seconds)
            return False
        except Exception as exc:
            logger.error("Brevo email delivery failed: %s", type(exc).__name__)
            return False


class SmtpEmailSender(_BaseEmailSender):
    """Genuine SMTP email delivery using TLS or SSL without leaking credentials in logs."""

    def __init__(self, settings: Settings) -> None:
        self._host = settings.smtp_host.strip()
        self._port = settings.smtp_port
        self._username = settings.smtp_username.strip()
        self._password = settings.smtp_password.get_secret_value()
        self._from_email = settings.smtp_from_email.strip()
        self._from_name = settings.smtp_from_name.strip() or "SmartHire AI"
        self._use_tls = settings.smtp_use_tls
        self._use_ssl = settings.smtp_use_ssl
        self.is_configured = bool(self._host and self._from_email)

    def _build_message(
        self,
        *,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr((self._from_name, self._from_email))
        msg["To"] = to_email
        msg.set_content(text_content)
        msg.add_alternative(html_content, subtype="html")
        return msg

    def _send_sync(self, msg: EmailMessage) -> None:
        if self._use_ssl:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=15) as server:
                if self._username:
                    server.login(self._username, self._password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(self._host, self._port, timeout=15) as server:
                if self._use_tls:
                    server.starttls()
                if self._username:
                    server.login(self._username, self._password)
                server.send_message(msg)

    async def _deliver_rendered(
        self,
        *,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> bool:
        if not self.is_configured:
            logger.warning("SMTP email delivery skipped because configuration is incomplete.")
            return False
        msg = self._build_message(
            to_email=to_email,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
        )
        try:
            await asyncio.to_thread(self._send_sync, msg)
            return True
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", type(exc).__name__)
            return False


def create_email_sender(settings: Settings) -> EmailSender:
    """Instantiate the configured transactional email provider (Brevo, SMTP, or fallback)."""
    provider = settings.resolved_email_provider
    if provider == "brevo":
        return BrevoEmailSender(settings)
    if provider == "smtp":
        return SmtpEmailSender(settings)
    return UnconfiguredEmailSender()
