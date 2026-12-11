"""Opt-in SMTP delivery. Run separately: python -m app.email_worker."""
import asyncio
from datetime import datetime, timezone
from email.message import EmailMessage
import logging
import smtplib
import ssl
import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

class EmailSettings(BaseSettings):
    email_delivery_enabled: bool = False
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_username: str = ''
    smtp_password: str = ''
    smtp_from: str = ''
    smtp_implicit_tls: bool = False
    public_app_url: str = 'http://localhost:5173'
    supabase_url: str = ''
    supabase_service_role_key: str = ''
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

def send_email(settings, recipient, title):
    message = EmailMessage()
    message['Subject'] = 'SmartHire AI practice update'
    message['From'] = settings.smtp_from
    message['To'] = recipient
    message.set_content(f'{title}\n\nOpen your workspace: {settings.public_app_url.rstrip("/")}/notifications\n\nManage email preferences in Settings. Your interview answers are not included in email.')
    context = ssl.create_default_context()
    if settings.smtp_implicit_tls:
        connection = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=context)
    else:
        connection = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
    with connection as smtp:
        if not settings.smtp_implicit_tls:
            smtp.ehlo(); smtp.starttls(context=context); smtp.ehlo()
        if settings.smtp_username: smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)

async def deliver_batch(settings, client, sender=send_email):
    if not settings.email_delivery_enabled: return 0
    if not all((settings.smtp_host, settings.smtp_from, settings.supabase_url, settings.supabase_service_role_key)):
        raise ValueError('Email delivery requires SMTP and Supabase server configuration.')
    headers={'apikey':settings.supabase_service_role_key, 'Authorization':f'Bearer {settings.supabase_service_role_key}'}
    base=settings.supabase_url.rstrip('/')+'/rest/v1'
    response=await client.post(base+'/rpc/claim_reminder_emails', headers=headers, json={})
    response.raise_for_status()
    delivered=0
    for item in response.json():
        try:
            await asyncio.to_thread(sender, settings, item['recipient'], item['title'])
            saved=await client.patch(base+'/notifications', headers=headers, params={'id':f'eq.{item["id"]}', 'delivery_lease':f'eq.{item["lease"]}'}, json={'emailed_at':datetime.now(timezone.utc).isoformat(), 'delivery_lease':None})
            saved.raise_for_status()
            delivered+=1
        except Exception:
            # Never log recipients, SMTP credentials, provider bodies or API keys.
            logging.warning('A reminder delivery failed; it remains eligible for a bounded retry.')
    return delivered

async def main():
    settings=EmailSettings()
    if not settings.email_delivery_enabled:
        print('Email delivery is disabled. Configure SMTP and explicitly enable it to start.')
        return
    async with httpx.AsyncClient(timeout=30) as client:
        while True:
            try:
                count=await deliver_batch(settings,client)
                if count: logging.warning('Delivered %s reminder emails.',count)
            except Exception:
                logging.error('Email batch unavailable. Check configuration, migrations and connectivity.')
            await asyncio.sleep(60)

if __name__=='__main__': asyncio.run(main())
