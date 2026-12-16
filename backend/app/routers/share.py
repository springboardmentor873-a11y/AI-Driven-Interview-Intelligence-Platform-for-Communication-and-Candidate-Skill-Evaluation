"""Signed, expiring, read-only report links."""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import InterviewSession, ShareLink, User, utcnow
from ..security import get_current_user
from ..services.notify import audit
from ..services.reports import build_pdf
from .interviews import _get_session, report_payload, share_links_for

router = APIRouter(prefix="/api", tags=["share"])


class ShareIn(BaseModel):
    days: int = Field(7, ge=1, le=90)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _enabled() -> None:
    if not settings.feature_share_links:
        raise HTTPException(404, "Share links are turned off")


@router.post("/interviews/{sid}/share")
def create_share(sid: int, body: ShareIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _enabled()
    s = _get_session(db, sid, user, allow_staff=True)
    if s.report_status != "ready":
        raise HTTPException(409, "Share the report once it is ready.")
    days = min(body.days, settings.share_link_max_days)
    token = secrets.token_urlsafe(32)
    link = ShareLink(session_id=s.id, token_hash=_hash(token), expires_at=utcnow() + timedelta(days=days), created_by=user.id)
    db.add(link)
    db.commit()
    audit(db, user.id, "share_link_create", f"session {s.id} for {days} days", "session", s.id, s.user_id)
    return {"id": link.id, "url": f"{settings.app_url.rstrip('/')}/share/{token}", "token": token,
            "expires_at": link.expires_at.isoformat()}


@router.get("/interviews/{sid}/share")
def list_shares(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _enabled()
    s = _get_session(db, sid, user, allow_staff=True)
    return share_links_for(db, s)


@router.delete("/interviews/{sid}/share/{lid}")
def revoke_share(sid: int, lid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, sid, user, allow_staff=True)
    link = db.get(ShareLink, lid)
    if not link or link.session_id != s.id:
        raise HTTPException(404, "Link not found")
    link.revoked = True
    db.commit()
    audit(db, user.id, "share_link_revoke", f"link {lid}", "session", s.id, s.user_id)
    return {"ok": True}


def _resolve(db: Session, token: str) -> InterviewSession:
    link = db.query(ShareLink).filter(ShareLink.token_hash == _hash(token)).first()
    if not link or link.revoked:
        raise HTTPException(404, "This link is not valid. Ask the sender for a new one.")
    if link.expires_at < utcnow():
        raise HTTPException(410, "This link has expired. Ask the sender for a new one.")
    s = db.get(InterviewSession, link.session_id)
    if not s or s.report_status != "ready":
        raise HTTPException(404, "This report is no longer available.")
    link.views += 1
    db.commit()
    audit(db, None, "share_link_view", f"link {link.id}", "session", s.id, s.user_id)
    return s


@router.get("/share/{token}")
def shared_report(token: str, db: Session = Depends(get_db)):
    _enabled()
    return report_payload(db, _resolve(db, token), shared=True)


@router.get("/share/{token}/report.pdf")
def shared_pdf(token: str, db: Session = Depends(get_db)):
    _enabled()
    s = _resolve(db, token)
    return Response(build_pdf(report_payload(db, s, shared=True)), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="smarthire_report_{s.id}.pdf"'})
