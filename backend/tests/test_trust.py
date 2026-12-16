"""Acceptance tests for the trust layer (Part C) and the receipts flag (Part B)."""
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.models import AuditLog, InterviewSession, User
from app.services.notify import audit
from app.trust import verify_chain, verify_session
from tests.helpers import auth, new_candidate
from tests.test_modules import _completed_interview


def _report(client, tok, sid):
    return client.get(f"/api/interviews/{sid}/report", headers=auth(tok)).json()


def test_audit_chain_names_the_first_tampered_entry_and_survives_erasure(client, staff_tokens):
    with SessionLocal() as db:
        audit(db, None, "test_marker_a", "first")
        audit(db, None, "test_marker_b", "second")
        assert verify_chain(db)["ok"]
        b = db.query(AuditLog).filter(AuditLog.action == "test_marker_b").one()
        db.execute(text("UPDATE audit_logs SET detail = 'edited' WHERE id = :i"), {"i": b.id})
        db.commit()
        res = verify_chain(db)
        assert not res["ok"] and res["first_broken"]["id"] == b.id and "content changed" in res["first_broken"]["reason"]
        db.execute(text("UPDATE audit_logs SET detail = 'second' WHERE id = :i"), {"i": b.id})
        db.commit()
        assert verify_chain(db)["ok"]
    # admin endpoint
    r = client.post("/api/admin/verify-records", headers=auth(staff_tokens["admin"]))
    assert r.status_code == 200 and r.json()["ok"]
    # erasing a candidate tombstones their entries and keeps the chain valid
    tok = new_candidate(client, "Erase Me")
    sid = _completed_interview(client, tok)
    me = client.get("/api/auth/me", headers=auth(tok)).json()
    client.get(f"/api/interviews/{sid}/report", headers=auth(staff_tokens["recruiter"]))  # audited view
    assert client.request("DELETE", "/api/auth/me", headers=auth(tok), json={"password": "Secret123"}).status_code == 200
    with SessionLocal() as db:
        assert db.query(AuditLog).filter((AuditLog.user_id == me["id"]) | (AuditLog.candidate_id == me["id"])).count() == 0
        assert db.query(AuditLog).filter(AuditLog.erased.is_(True)).count() > 0
        assert verify_chain(db)["ok"]


def test_signed_report_detects_and_names_changes(client, staff_tokens):
    tok = new_candidate(client, "Signed Person")
    sid = _completed_interview(client, tok)
    v = _report(client, tok, sid)["verification"]
    assert v["status"] == "pass" and v["code"].startswith(f"SH{sid}-")
    pub = client.get(f"/api/verify/{v['code']}").json()
    assert pub["status"] == "pass" and "Signed Person" not in str(pub)  # no personal data on the public page
    # change a stored score directly in the database
    with SessionLocal() as db:
        db.execute(text("UPDATE interview_sessions SET overall_score = overall_score + 7 WHERE id = :i"), {"i": sid})
        db.commit()
        res = verify_session(db, db.get(InterviewSession, sid))
    assert res["status"] == "fail" and any(c.startswith("overall:") for c in res["changes"])
    assert client.get(f"/api/verify/{v['code']}").json()["status"] == "fail"
    # tamper with the signed copy itself
    with SessionLocal() as db:
        s = db.get(InterviewSession, sid)
        s.signed_payload = {**s.signed_payload, "rating": "Excellent"}
        db.commit()
        res = verify_session(db, s)
    assert any(c["name"] == "Signed record intact" and not c["ok"] for c in res["checks"])


def test_override_re_signs_and_pdf_carries_the_code(client, staff_tokens):
    tok = new_candidate(client, "Override Person")
    sid = _completed_interview(client, tok)
    rt = staff_tokens["recruiter"]
    before = _report(client, rt, sid)["verification"]
    q = _report(client, rt, sid)["questions"][0]
    r = client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(rt), json={
        "answer_id": q["answer"]["id"], "target": "technical.domain_knowledge", "new_value": 61, "reason_code": "missing_context",
        "note": "Explained the cache design clearly in the follow-up"})
    assert r.status_code == 200, r.text
    after = _report(client, rt, sid)["verification"]
    assert after["status"] == "pass" and after["code"] != before["code"]
    assert client.get(f"/api/verify/{before['code']}").json()["status"] == "fail"  # old code names the re-sign
    pdf = client.get(f"/api/interviews/{sid}/report.pdf", headers=auth(tok)).content
    res = client.post("/api/verify/file", files={"file": ("r.pdf", pdf, "application/pdf")}).json()
    assert res["status"] == "pass" and res["code"] == after["code"]


def test_flags_off_restore_previous_behaviour(client, monkeypatch):
    monkeypatch.setattr(settings, "feature_trust", False)
    tok = new_candidate(client, "Flags Off")
    sid = _completed_interview(client, tok)
    assert _report(client, tok, sid)["verification"] is None
    assert client.get("/api/verify/key").status_code == 404
    with SessionLocal() as db:
        assert db.get(InterviewSession, sid).report_digest is None
    monkeypatch.setattr(settings, "feature_receipts", False)
    from app.pipeline.judge import combine_runs
    runs = [{"technical_accuracy": {"level": None, "evidence": [], "reason": "quotes not found", "claimed_level": 5,
                                    "unmatched_quotes": ["x"]}}] * 2
    merged, _ = combine_runs(runs, ["technical_accuracy"])
    assert merged["technical_accuracy"]["status"] == "insufficient"


def test_erased_candidate_code_reports_not_found(client):
    tok = new_candidate(client, "Gone Soon")
    sid = _completed_interview(client, tok)
    code = _report(client, tok, sid)["verification"]["code"]
    client.request("DELETE", "/api/auth/me", headers=auth(tok), json={"password": "Secret123"})
    res = client.get(f"/api/verify/{code}").json()
    assert res["status"] == "fail" and "erased" in res["checks"][0]["detail"]
    with SessionLocal() as db:
        assert db.query(User).filter(User.name == "Gone Soon").count() == 0
