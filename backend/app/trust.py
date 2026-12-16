"""Trust layer: a tamper-evident audit log and signed reports.

Audit chain
    Every audit entry stores payload_hash = SHA-256(canonical payload) and
    entry_hash = SHA-256(prev_hash + payload_hash). Changing any field of any entry, deleting an entry or
    reordering entries breaks the chain from that point; verify_chain() names the first broken entry.
    Erasure replaces an entry's personal data with a tombstone but keeps payload_hash, so the chain stays
    valid and erasure rights (DPDP Act 2023, GDPR) keep working.

Signed reports
    A finalised report is reduced to a canonical payload (scores, rubric version, overrides; no names or
    transcript), hashed with SHA-256 and signed with Ed25519. The private key comes from SIGNING_PRIVATE_KEY,
    never the database. verify_session() recomputes the payload from the database, checks the digest and
    the signature, and names every field that changed since signing.

Limit: an attacker with full database access and the private key could rewrite everything. Keeping the key
outside the database means database access alone is not enough to forge a valid report signature.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import settings
from .models import AuditLog, InterviewSession, utcnow

log = logging.getLogger("smarthire.trust")
GENESIS = "0" * 64
TOMBSTONE = "[erased]"


def canonical(obj: Any) -> bytes:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8, floats rounded to 2 places."""
    def norm(v: Any) -> Any:
        if isinstance(v, float):
            return round(v, 2)
        if isinstance(v, dict):
            return {str(k): norm(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [norm(x) for x in v]
        if isinstance(v, datetime):
            # Same text whether the value comes from memory (aware) or the database (naive UTC).
            if v.tzinfo is not None:
                v = v.astimezone(UTC).replace(tzinfo=None)
            return v.replace(microsecond=0).isoformat()
        return v
    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256(b: bytes | str) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


# ---------------------------------------------------------------- audit chain

def _audit_payload(e: AuditLog) -> dict:
    return {"id": e.id, "user_id": e.user_id, "action": e.action, "detail": e.detail, "target_type": e.target_type,
            "target_id": e.target_id, "candidate_id": e.candidate_id, "created_at": e.created_at}


def _lock(db: Session) -> None:
    # One writer at a time extends the chain. PostgreSQL: transaction-scoped advisory lock.
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(724119)"))


def _last_hash(db: Session) -> str:
    row = (db.query(AuditLog.entry_hash).filter(AuditLog.entry_hash.isnot(None))
           .order_by(AuditLog.id.desc()).first())
    return str(row[0]) if row else GENESIS


def append_audit(db: Session, entry: AuditLog) -> None:
    """Add an entry and link it into the chain, in one transaction."""
    _lock(db)
    seal_unsealed(db, commit=False)
    if entry.created_at is None:
        entry.created_at = utcnow()
    db.add(entry)
    db.flush()  # assigns the id, which is part of the payload
    entry.payload_hash = sha256(canonical(_audit_payload(entry)))
    entry.prev_hash = _last_hash_before(db, entry.id)
    entry.entry_hash = sha256(entry.prev_hash + entry.payload_hash)
    db.commit()


def _last_hash_before(db: Session, entry_id: int) -> str:
    row = (db.query(AuditLog.entry_hash).filter(AuditLog.id < entry_id, AuditLog.entry_hash.isnot(None))
           .order_by(AuditLog.id.desc()).first())
    return str(row[0]) if row else GENESIS


def seal_unsealed(db: Session, commit: bool = True) -> int:
    """Link entries written before the chain existed (older databases), in id order."""
    rows = db.query(AuditLog).filter(AuditLog.entry_hash.is_(None)).order_by(AuditLog.id).all()
    if not rows:
        return 0
    prev = _last_hash_before(db, rows[0].id)
    for e in rows:
        e.payload_hash = e.payload_hash or sha256(canonical(_audit_payload(e)))
        e.prev_hash = prev
        e.entry_hash = sha256(prev + e.payload_hash)
        prev = e.entry_hash
    if commit:
        db.commit()
    return len(rows)


def verify_chain(db: Session) -> dict:
    """Recompute every hash. Returns ok, the number checked, and the first broken entry with the reason."""
    db.expire_all()  # always read what is stored now, never a cached copy
    prev = GENESIS
    checked = erased = 0
    for e in db.query(AuditLog).order_by(AuditLog.id).yield_per(500):
        checked += 1
        if e.entry_hash is None:
            return {"ok": False, "checked": checked, "erased": erased,
                    "first_broken": {"id": e.id, "action": e.action, "reason": "entry is not linked into the chain"}}
        if e.erased:
            erased += 1
        elif sha256(canonical(_audit_payload(e))) != e.payload_hash:
            return {"ok": False, "checked": checked, "erased": erased,
                    "first_broken": {"id": e.id, "action": e.action, "reason": "entry content changed after it was written"}}
        if e.prev_hash != prev:
            return {"ok": False, "checked": checked, "erased": erased,
                    "first_broken": {"id": e.id, "action": e.action, "reason": "link to the previous entry is broken (an entry was removed or reordered)"}}
        if sha256(prev + (e.payload_hash or "")) != e.entry_hash:
            return {"ok": False, "checked": checked, "erased": erased,
                    "first_broken": {"id": e.id, "action": e.action, "reason": "entry hash does not match"}}
        prev = e.entry_hash
    return {"ok": True, "checked": checked, "erased": erased, "first_broken": None, "head": prev}


def tombstone_user(db: Session, user_id: int) -> int:
    """Erasure: replace personal data in entries about this person, keeping each entry's hash."""
    seal_unsealed(db, commit=False)
    rows = db.query(AuditLog).filter((AuditLog.user_id == user_id) | (AuditLog.candidate_id == user_id)).all()
    for e in rows:
        e.detail = TOMBSTONE
        e.user_id = None if e.user_id == user_id else e.user_id
        e.candidate_id = None
        e.erased = True
    db.commit()
    return len(rows)


# ---------------------------------------------------------------- signing keys

_key: Ed25519PrivateKey | None = None


def _load_key() -> Ed25519PrivateKey:
    global _key
    if _key is not None:
        return _key
    raw = settings.signing_private_key.strip()
    if not raw:
        path = Path(settings.signing_key_file)
        if path.exists():
            raw = path.read_text().strip()
        else:
            raw = base64.b64encode(Ed25519PrivateKey.generate().private_bytes(
                serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())).decode()
            path.write_text(raw)
            os.chmod(path, 0o600)
            log.warning("No SIGNING_PRIVATE_KEY set: created a development key at %s. Set the variable in production.", path)
    _key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(raw))
    return _key


def public_key_b64() -> str:
    pub = _load_key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(pub).decode()


def key_id() -> str:
    return sha256(public_key_b64())[:16]


# ---------------------------------------------------------------- signed reports

def report_signing_payload(db: Session, s: InterviewSession) -> dict:
    """What a signature covers: every score a reader sees, the rubric version and override versions."""
    from .models import ScoreOverride
    from .pipeline import rubric
    from .pipeline.worker import report_items

    answers = []
    for it in report_items(db, s):
        cats = (it.get("scores") or {}).get("categories") or {}
        answers.append({
            "question": it.get("order"), "skipped": bool(it.get("skipped")),
            "overall": (it.get("scores") or {}).get("overall"),
            "parameters": {f"{c}.{k}": p.get("score") for c, cat in sorted(cats.items())
                           for k, p in sorted((cat.get("parameters") or {}).items())},
        })
    return {
        "v": 1, "session": s.id, "completed_at": s.completed_at, "overall": s.overall_score, "rating": s.rating,
        "categories": {c: getattr(s, f"{c}_score") for c in ("communication", "confidence", "technical", "professionalism")},
        "rubric": rubric.RUBRIC_VERSION,
        "overrides": sorted(f"{o.answer_id or 'session'}:{o.target}@{o.version}={round(o.new_value, 2)}"
                            for o in db.query(ScoreOverride).filter(ScoreOverride.session_id == s.id)),
        "answers": answers,
    }


def verification_code(s: InterviewSession) -> str | None:
    return f"SH{s.id}-{s.report_digest[:12]}" if s.report_digest else None


def sign_session(db: Session, s: InterviewSession) -> None:
    if not settings.feature_trust:
        return
    payload = report_signing_payload(db, s)
    digest = sha256(canonical(payload))
    s.signed_payload = json.loads(canonical(payload))
    s.report_digest = digest
    s.report_signature = base64.b64encode(_load_key().sign(bytes.fromhex(digest))).decode()
    s.signing_key_id = key_id()
    s.signed_at = utcnow()
    db.commit()


def _diff(old: Any, new: Any, path: str = "") -> list[str]:
    if isinstance(old, dict) and isinstance(new, dict):
        out: list[str] = []
        for k in sorted(set(old) | set(new)):
            out += _diff(old.get(k), new.get(k), f"{path}.{k}" if path else str(k))
        return out
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        out = []
        for i, (a, b) in enumerate(zip(old, new)):
            out += _diff(a, b, f"{path}[{i}]")
        return out
    return [] if old == new else [f"{path}: signed {json.dumps(old)}, now {json.dumps(new)}"]


def verify_session(db: Session, s: InterviewSession) -> dict:
    """Checks the stored signature and that the report in the database still matches what was signed."""
    db.refresh(s)
    checks: list[dict] = []
    if not s.report_digest or not s.report_signature or s.signed_payload is None:
        return {"status": "unsigned", "checks": [{"name": "Report signed", "ok": False, "detail": "This report has not been signed."}]}
    stored_ok = sha256(canonical(s.signed_payload)) == s.report_digest
    checks.append({"name": "Signed record intact", "ok": stored_ok,
                   "detail": "Stored payload hashes to the signed digest." if stored_ok else "The stored signed copy was altered."})
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64())).verify(
            base64.b64decode(s.report_signature), bytes.fromhex(s.report_digest))
        sig_ok = s.signing_key_id == key_id()
        sig_detail = f"Ed25519 signature valid for key {key_id()}." if sig_ok else "Signed with a different key."
    except Exception:
        sig_ok, sig_detail = False, "Signature does not match the digest."
    checks.append({"name": "Signature", "ok": sig_ok, "detail": sig_detail})
    current = json.loads(canonical(report_signing_payload(db, s)))
    changes = _diff(s.signed_payload, current)
    checks.append({"name": "Scores unchanged since signing", "ok": not changes,
                   "detail": "Every score matches the signed copy." if not changes else f"{len(changes)} value(s) changed."})
    ok = all(c["ok"] for c in checks)
    return {"status": "pass" if ok else "fail", "checks": checks, "changes": changes[:20], "digest": s.report_digest,
            "key_id": s.signing_key_id, "signed_at": s.signed_at.isoformat() if s.signed_at else None,
            "code": verification_code(s)}


if __name__ == "__main__":
    if sys.argv[1:] == ["keygen"]:
        k = Ed25519PrivateKey.generate()
        raw = base64.b64encode(k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                               serialization.NoEncryption())).decode()
        pub = base64.b64encode(k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
        print(f"SIGNING_PRIVATE_KEY={raw}\n# public key: {pub}\n# key id: {sha256(pub)[:16]}")
    else:
        print("usage: python -m app.trust keygen")
