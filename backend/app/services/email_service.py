
import httpx
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from app.core.config import settings


mail_config = ConnectionConfig(
    MAIL_USERNAME=settings.MAIL_USERNAME,
    MAIL_PASSWORD=settings.MAIL_PASSWORD,
    MAIL_FROM=settings.MAIL_FROM,
    MAIL_PORT=settings.MAIL_PORT,
    MAIL_SERVER=settings.MAIL_SERVER,
    MAIL_STARTTLS=settings.MAIL_STARTTLS,
    MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True
)


async def send_otp_email(email: str, otp: str):
    subject = "SmartHire AI - Email Verification"

    body = f"""
Hello!

Welcome to SmartHire AI.

Your email verification OTP is: {otp}

This OTP is valid for 5 minutes.

If you did not request this, please ignore this email.

Regards,
SmartHire AI Team
"""

    # Use Resend when its API key is configured
    if settings.RESEND_API_KEY:
        if not settings.RESEND_FROM_EMAIL:
            raise ValueError("RESEND_FROM_EMAIL is not configured")

        payload = {
            "from": settings.RESEND_FROM_EMAIL,
            "to": [email],
            "subject": subject,
            "text": body,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

        response.raise_for_status()
        return

    # Local development fallback: Gmail SMTP
    message = MessageSchema(
        subject=subject,
        recipients=[email],
        body=body,
        subtype=MessageType.plain
    )

    fast_mail = FastMail(mail_config)
    await fast_mail.send_message(message)

async def send_notification_email(
    email: str,
    subject: str,
    body: str,
):
    if settings.RESEND_API_KEY:
        if not settings.RESEND_FROM_EMAIL:
            raise ValueError("RESEND_FROM_EMAIL is not configured")

        payload = {
            "from": settings.RESEND_FROM_EMAIL,
            "to": [email],
            "subject": subject,
            "text": body,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

        response.raise_for_status()
        return

    message = MessageSchema(
        subject=subject,
        recipients=[email],
        body=body,
        subtype=MessageType.plain,
    )

    fast_mail = FastMail(mail_config)
    await fast_mail.send_message(message)

