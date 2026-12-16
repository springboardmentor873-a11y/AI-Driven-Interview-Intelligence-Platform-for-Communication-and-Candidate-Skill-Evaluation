"""Live session monitor backed by the database, so it works with several workers or instances."""
from datetime import timedelta

from sqlalchemy.orm import Session

from .models import LiveHeartbeat, utcnow

TTL_SEC = 30


def heartbeat(db: Session, session_id: int, data: dict) -> None:
    row = db.get(LiveHeartbeat, session_id)
    if row:
        row.data, row.updated_at = data, utcnow()
    else:
        db.add(LiveHeartbeat(session_id=session_id, data=data, updated_at=utcnow()))
    db.commit()


def end(db: Session, session_id: int) -> None:
    db.query(LiveHeartbeat).filter(LiveHeartbeat.session_id == session_id).delete()
    db.commit()


def active(db: Session) -> list[dict]:
    now = utcnow()
    cutoff = now - timedelta(seconds=TTL_SEC)
    db.query(LiveHeartbeat).filter(LiveHeartbeat.updated_at < cutoff - timedelta(minutes=10)).delete()
    db.commit()
    rows = db.query(LiveHeartbeat).filter(LiveHeartbeat.updated_at >= cutoff).all()
    return [{**r.data, "session_id": r.session_id, "seconds_ago": round((now - r.updated_at).total_seconds(), 1)} for r in rows]
