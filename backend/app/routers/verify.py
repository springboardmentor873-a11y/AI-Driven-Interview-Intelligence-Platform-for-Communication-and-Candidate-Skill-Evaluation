"""Public report verification. Anyone with a verification code or a SmartHire PDF can check that the report
is signed by this deployment and unchanged since signing. Returns no names, transcripts or personal data."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import InterviewSession
from ..trust import key_id, public_key_b64, verify_session

router = APIRouter(prefix="/api/verify", tags=["verify"])
CODE = re.compile(r"SH(\d{1,10})-([0-9a-f]{12})")


def _guard() -> None:
    if not settings.feature_trust:
        raise HTTPException(404, "Verification is turned off on this deployment")


def _check(db: Session, code: str) -> dict:
    m = CODE.fullmatch(code.strip())
    if not m:
        raise HTTPException(400, "That is not a SmartHire verification code. It looks like SH12-3f9a0c1b2d4e.")
    s = db.get(InterviewSession, int(m.group(1)))
    if s is None or not s.report_digest:
        return {"status": "fail", "code": code, "checks": [{"name": "Report found", "ok": False,
                "detail": "No signed report has this code. It may have been erased at the candidate's request."}]}
    result = verify_session(db, s)
    prefix_ok = s.report_digest.startswith(m.group(2))
    result["checks"].insert(0, {"name": "Code matches the signed report", "ok": prefix_ok,
                                "detail": "The code's digest prefix matches." if prefix_ok else "The report was re-signed after this code was issued (for example after a recruiter override)."})
    if not prefix_ok:
        result["status"] = "fail"
    return result


@router.get("/key")
def signing_key():
    _guard()
    return {"algorithm": "Ed25519", "public_key": public_key_b64(), "key_id": key_id()}


@router.get("/{code}")
def verify_code(code: str, db: Session = Depends(get_db)):
    _guard()
    return _check(db, code)


@router.post("/file")
async def verify_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Reads the verification code embedded in a SmartHire PDF and checks it."""
    _guard()
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024 or not data.startswith(b"%PDF"):
        raise HTTPException(400, "Upload the PDF exactly as it was downloaded from SmartHire.")
    from io import BytesIO

    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(data))
        meta: dict = dict(reader.metadata or {})
        text = " ".join([str(meta.get("/Subject") or "")] + [(p.extract_text() or "") for p in reader.pages[:3]])
    except Exception:
        raise HTTPException(400, "This PDF could not be read.") from None
    m = CODE.search(text)
    if not m:
        raise HTTPException(400, "No verification code was found in this PDF. Reports downloaded before signing was enabled have none.")
    return _check(db, m.group(0))
