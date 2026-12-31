"""Firebase Cloud Messaging (FCM) Web Push adapter.

- Reads Firebase Web config and server credentials strictly from environment variables.
- Never exposes server credentials to clients.
- Deduplicates pushes and cleans up unregistered/expired device tokens.
- Never includes sensitive interview transcripts or numeric scores in push payloads.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from .cache import cache_get, cache_set
from .config import settings
from .models import DeviceToken, NotificationPreference

log = logging.getLogger("smarthire.fcm")

_firebase_app = None
_firebase_init_attempted = False
_DEDUP_LOCAL: dict[str, float] = {}

SAFE_PUSH_SUMMARIES = {
    "reminder": ("Upcoming Interview Reminder", "You have an upcoming scheduled interview on SmartHire AI."),
    "report_ready": ("Evaluation Report Ready", "Your interview evaluation report is ready to view in Results."),
    "assignment": ("New Interview Assigned", "A recruiter has assigned a new interview session for you."),
    "practice": ("Practice Reminder", "Your personalized practice session is ready when you are."),
}


def fcm_public_config() -> dict:
    """Public Firebase Web SDK config (safe for frontend; no server secrets)."""
    enabled = bool(
        settings.firebase_api_key
        and settings.firebase_project_id
        and settings.firebase_messaging_sender_id
        and settings.firebase_app_id
        and settings.firebase_vapid_key
    )
    return {
        "enabled": enabled,
        "server_ready": _ensure_firebase() is not None,
        "config": {
            "apiKey": settings.firebase_api_key,
            "authDomain": settings.firebase_auth_domain,
            "projectId": settings.firebase_project_id,
            "storageBucket": settings.firebase_storage_bucket,
            "messagingSenderId": settings.firebase_messaging_sender_id,
            "appId": settings.firebase_app_id,
        } if enabled else None,
        "vapidKey": settings.firebase_vapid_key if enabled else "",
    }


def _ensure_firebase():
    global _firebase_app, _firebase_init_attempted
    if _firebase_app is not None:
        return _firebase_app
    if _firebase_init_attempted:
        return None
    _firebase_init_attempted = True

    cred_path = (settings.firebase_credentials_path or "").strip()
    cred_json = (settings.firebase_credentials_json or "").strip()
    use_adc = bool(settings.firebase_use_adc or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"))

    if not cred_path and not cred_json and not (use_adc and settings.firebase_project_id):
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials

        if firebase_admin._apps:
            _firebase_app = firebase_admin.get_app()
            return _firebase_app

        opts = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
            _firebase_app = firebase_admin.initialize_app(cred, opts)
        elif cred_path:
            if not os.path.exists(cred_path):
                log.warning("FIREBASE_CREDENTIALS_PATH does not exist: %s", cred_path)
                return None
            cred = credentials.Certificate(cred_path)
            _firebase_app = firebase_admin.initialize_app(cred, opts)
        else:
            # Keyless Application Default Credentials (ADC) for local dev when org policy blocks SA keys
            cred = credentials.ApplicationDefault()
            _firebase_app = firebase_admin.initialize_app(cred, opts)
        return _firebase_app
    except Exception as e:
        log.warning("Firebase Admin initialization failed: %s", e)
        return None


def _is_duplicate_push(user_id: int, kind: str, title: str) -> bool:
    import time
    digest = hashlib.sha256(f"{user_id}:{kind}:{title}".encode("utf-8")).hexdigest()[:24]
    key = f"fcm:dedup:{digest}"
    if cache_get(key):
        return True
    now_ts = time.monotonic()
    if _DEDUP_LOCAL.get(key, 0.0) > now_ts:
        return True
    _DEDUP_LOCAL[key] = now_ts + 120.0
    cache_set(key, {"sent": True}, ttl_seconds=120)
    return False


def send_push_to_user(db: Session, user_id: int, kind: str, title: str) -> dict:
    """Send a non-sensitive push notification to active registered devices for user_id."""
    pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
    if pref and not pref.push_enabled:
        return {"sent": 0, "skipped": "push_disabled"}

    tokens = db.scalars(
        select(DeviceToken).where(DeviceToken.user_id == user_id, DeviceToken.is_active.is_(True))
    ).all()
    if not tokens:
        return {"sent": 0, "skipped": "no_device_tokens"}

    if _is_duplicate_push(user_id, kind, title):
        return {"sent": 0, "skipped": "deduplicated"}

    app = _ensure_firebase()
    if app is None:
        return {"sent": 0, "skipped": "firebase_not_configured"}

    safe_title, safe_body = SAFE_PUSH_SUMMARIES.get(kind, (title[:80], "Open SmartHire AI to view your update."))

    try:
        from firebase_admin import messaging

        sent = 0
        for dt in tokens:
            msg = messaging.Message(
                notification=messaging.Notification(title=safe_title, body=safe_body),
                data={"kind": kind, "url": "/results" if kind == "report_ready" else "/"},
                token=dt.token,
            )
            try:
                messaging.send(msg)
                sent += 1
            except Exception as send_err:
                err_name = type(send_err).__name__
                if "Unregistered" in err_name or "InvalidArgument" in err_name:
                    dt.is_active = False
                log.warning("FCM send failed for device_id=%s (%s): %s", dt.id, err_name, send_err)
        db.flush()
        return {"sent": sent, "skipped": None}
    except Exception as e:
        log.warning("FCM dispatch failed: %s", e)
        return {"sent": 0, "skipped": "dispatch_error"}


def cleanup_stale_device_tokens(db: Session, days: int = 90) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    res = db.execute(
        delete(DeviceToken).where((DeviceToken.is_active.is_(False)) | (DeviceToken.last_seen_at < cutoff))
    )
    return res.rowcount or 0
