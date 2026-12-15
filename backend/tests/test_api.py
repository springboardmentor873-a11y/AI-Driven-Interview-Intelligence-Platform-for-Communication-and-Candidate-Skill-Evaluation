import io
import fitz
from conftest import login, make_user

ANS = "I would add an index on the filtered columns, run explain to check the query plan and measure performance before and after the change. " * 2
SIG = {"eye_contact_ratio": 0.8, "engagement": 0.7, "attention": 0.9, "hesitation_latency_seconds": 2.0}


def run_interview(client, h, consent_beh=True):
    iv = client.post("/api/interviews", json={"type": "technical", "domain": "databases", "difficulty": "medium", "num_questions": 2}, headers=h).json()
    iid = iv["id"]
    assert client.post(f"/api/interviews/{iid}/start", headers=h).status_code == 403  # consent required
    c = client.post(f"/api/interviews/{iid}/consent", json={"recording": True, "behavioral_analysis": consent_beh, "share_with_recruiters": True, "acknowledged_limitations": True}, headers=h)
    assert c.status_code == 200
    assert client.post(f"/api/interviews/{iid}/start", headers=h).status_code == 200
    for _ in range(2):
        r = client.post(f"/api/interviews/{iid}/answer", json={"transcript": ANS, "duration_seconds": 20, "signals": SIG}, headers=h)
        assert r.status_code == 200, r.text
    return iid, client.post(f"/api/interviews/{iid}/complete", headers=h).json()


def test_register_login_logout(client):
    assert client.post("/api/auth/register", json={"email": "a@b.com", "password": "password123"}).status_code == 201
    assert client.post("/api/auth/register", json={"email": "a@b.com", "password": "password123"}).status_code == 409
    assert client.post("/api/auth/register", json={"email": "x@b.com", "password": "short"}).status_code == 422
    h = login(client, "a@b.com")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "candidate"
    client.post("/api/auth/logout", headers=h)
    assert client.get("/api/auth/me", headers=h).status_code == 401  # session revoked


def test_bad_password_and_no_token(client):
    make_user(client)
    assert client.post("/api/auth/login", data={"username": "c@example.com", "password": "wrong-pass"}).status_code == 401
    assert client.get("/api/analytics/me").status_code == 401


def test_rbac(client):
    hc, hr, ha = make_user(client), make_user(client, "r@e.com", "recruiter"), make_user(client, "a@e.com", "admin")
    assert client.get("/api/admin/users", headers=hc).status_code == 403
    assert client.get("/api/admin/users", headers=hr).status_code == 403
    assert client.get("/api/admin/users", headers=ha).status_code == 200
    assert client.get("/api/recruiter/candidates", headers=hc).status_code == 403
    assert client.post("/api/interviews", json={}, headers=hr).status_code == 403
    assert client.get("/api/analytics/me", headers=hr).status_code == 403


def test_resume_upload_and_parsing(client):
    h = make_user(client)
    doc = fitz.open(); pg = doc.new_page()
    pg.insert_text((50, 72), "Jane Doe 4 years experience. Skills: Python, Django, PostgreSQL, Docker. B.Tech in Computer Science. 2019 - 2023 Acme Corp")
    pdf = doc.tobytes()
    r = client.post("/api/resumes", files={"file": ("r.pdf", io.BytesIO(pdf), "application/pdf")}, headers=h)
    assert r.status_code == 201, r.text
    p = r.json()["parsed"]
    assert "python" in p["skills"] and p["summary_source"] == "rule-based" and p["education"]
    assert client.post("/api/resumes", files={"file": ("r.txt", io.BytesIO(b"hello"), "text/plain")}, headers=h).status_code == 415


def test_full_flow_scores_use_pdf_formula(client):
    h = make_user(client)
    iid, ev = run_interview(client, h)
    e = ev["evaluation"]
    assert ev["status"] == "completed" and e["overall"] is not None
    w = {"communication": .30, "confidence": .25, "technical_relevance": .30, "professionalism": .15}
    sc = {k: v["score"] for k, v in e["categories"].items()}
    avail = {k: v for k, v in sc.items() if v is not None}
    expected = round(sum(avail[k] * w[k] for k in avail) / sum(w[k] for k in avail), 1)
    assert e["overall"] == expected
    assert e["feedback"]["parameter_coverage"] < 1  # LLM off -> judgement params unmeasured; reported, not faked
    assert e["feedback"]["llm_available"] is False
    assert "technical_accuracy" in e["feedback"]["not_measured"] or e["categories"]["technical_relevance"]["missing"]
    assert e["feedback"]["limitations"]
    pdf = client.get(f"/api/interviews/{iid}/report.pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    notes = client.get("/api/notifications", headers=h).json()
    assert any(n["kind"] == "report_ready" for n in notes)


def test_behavioral_signals_dropped_without_consent(client):
    h = make_user(client)
    iid, ev = run_interview(client, h, consent_beh=False)
    cats = ev["evaluation"]["categories"]["confidence"]["params"]
    assert cats["eye_contact_consistency"] is None and cats["facial_engagement"] is None


def test_recording_needs_consent_and_delete_purges(client):
    import os
    from app.routers.interviews import media_path
    h = make_user(client)
    iv = client.post("/api/interviews", json={"num_questions": 1}, headers=h).json()
    f = {"file": ("a.webm", io.BytesIO(b"data"), "video/webm")}
    assert client.post(f"/api/interviews/{iv['id']}/recording?kind=audio", files=f, headers=h).status_code == 403
    client.post(f"/api/interviews/{iv['id']}/consent", json={"recording": True, "acknowledged_limitations": True}, headers=h)
    f = {"file": ("a.webm", io.BytesIO(b"data"), "video/webm")}
    assert client.post(f"/api/interviews/{iv['id']}/recording?kind=audio", files=f, headers=h).status_code == 201
    assert os.path.exists(media_path(iv["id"]))
    assert client.delete(f"/api/interviews/{iv['id']}", headers=h).status_code == 204
    assert not os.path.exists(media_path(iv["id"]))


def test_consent_requires_acknowledgement(client):
    h = make_user(client)
    iv = client.post("/api/interviews", json={}, headers=h).json()
    assert client.post(f"/api/interviews/{iv['id']}/consent", json={"recording": True, "acknowledged_limitations": False}, headers=h).status_code == 422


def test_isolation_between_candidates(client):
    h1, h2 = make_user(client), make_user(client, "other@e.com")
    iid, _ = run_interview(client, h1)
    assert client.get(f"/api/interviews/{iid}", headers=h2).status_code == 404
    assert client.get(f"/api/interviews/{iid}/report.pdf", headers=h2).status_code == 404


def test_recruiter_sees_only_shared_and_can_compare(client):
    h1, h2, hr = make_user(client), make_user(client, "c2@e.com"), make_user(client, "r@e.com", "recruiter")
    a, _ = run_interview(client, h1); b, _ = run_interview(client, h2)
    assert len(client.get("/api/recruiter/candidates", headers=hr).json()) == 2
    r = client.get(f"/api/recruiter/compare?interview_ids={a}&interview_ids={b}", headers=hr)
    assert r.status_code == 200 and [x["rank"] for x in r.json()["ranking"]] == [1, 2]
    assert client.get(f"/api/interviews/{a}/report.pdf", headers=hr).status_code == 200


def test_analytics_and_weak_prediction(client):
    h = make_user(client)
    for _ in range(3): run_interview(client, h)
    a = client.get("/api/analytics/me", headers=h).json()
    assert a["sessions"] == 3 and len(a["trend"]) == 3 and a["skill_averages"]


def test_template_and_account_deletion(client):
    hr, hc = make_user(client, "r@e.com", "recruiter"), make_user(client)
    t = client.post("/api/templates", json={"name": "Backend", "type": "technical", "domain": "python", "num_questions": 2}, headers=hr)
    assert t.status_code == 201
    iv = client.post("/api/interviews", json={"template_id": t.json()["id"]}, headers=hc).json()
    assert iv["num_questions"] <= 2
    assert client.delete("/api/auth/me", headers=hc).status_code == 204
    assert client.post("/api/auth/login", data={"username": "c@example.com", "password": "password123"}).status_code == 401


def test_providers_health_and_rubric_endpoint(client):
    h = make_user(client)
    assert client.get("/api/interviews/health/providers", headers=h).json()["text_fallback"] is True
    assert client.get("/api/rubric").json()["weights_percent"]["communication"] == 30


def test_security_headers_and_long_password_no_truncation(client):
    resp = client.get("/api/health")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "strict-origin" in resp.headers.get("Referrer-Policy", "")

    pw_a = "A" * 75 + "111"
    pw_b = "A" * 75 + "222"
    assert client.post("/api/auth/register", json={"email": "long@e.com", "password": pw_a}).status_code == 201
    assert client.post("/api/auth/login", data={"username": "long@e.com", "password": pw_a}).status_code == 200
    assert client.post("/api/auth/login", data={"username": "long@e.com", "password": pw_b}).status_code == 401


def test_email_verification_and_password_reset(client):
    from datetime import datetime, timedelta, timezone
    import secrets
    from app.db import SessionLocal
    from app import models, security

    reg = client.post("/api/auth/register", json={"email": "verify@e.com", "password": "Password123!"})
    assert reg.status_code == 201 and reg.json()["email_verified"] is False

    with SessionLocal() as db:
        u = db.query(models.User).filter_by(email="verify@e.com").first()
        raw_v = secrets.token_urlsafe(32)
        db.add(models.EmailVerificationToken(user_id=u.id, token_hash=security.hash_token(raw_v), expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        raw_r = secrets.token_urlsafe(32)
        db.add(models.PasswordResetToken(user_id=u.id, token_hash=security.hash_token(raw_r), expires_at=datetime.now(timezone.utc) + timedelta(minutes=30)))
        db.commit()

    v_res = client.post("/api/auth/verify-email", json={"token": raw_v})
    assert v_res.status_code == 200 and v_res.json()["user"]["email_verified"] is True
    assert client.post("/api/auth/verify-email", json={"token": raw_v}).status_code == 400

    assert client.post("/api/auth/reset-password", json={"token": raw_r, "new_password": "NewPassword456!"}).status_code == 200
    assert client.post("/api/auth/login", data={"username": "verify@e.com", "password": "NewPassword456!"}).status_code == 200


def test_refresh_rotation_and_bruteforce_lockout(client):
    make_user(client, "lock@e.com")
    l = client.post("/api/auth/login", data={"username": "lock@e.com", "password": "password123"})
    rt1 = l.json()["refresh_token"]
    rf = client.post("/api/auth/refresh", json={"refresh_token": rt1})
    assert rf.status_code == 200 and rf.json()["refresh_token"] != rt1
    assert client.post("/api/auth/refresh", json={"refresh_token": rt1}).status_code == 401

    for _ in range(5):
        assert client.post("/api/auth/login", data={"username": "lock@e.com", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "lock@e.com", "password": "password123"}).status_code == 429


def test_oauth_providers_status(client):
    r = client.get("/api/auth/oauth/providers")
    assert r.status_code == 200 and set(r.json().keys()) == {"google", "github"}


def test_interview_pause_resume_and_extract_json(client):
    from app import providers
    assert providers.extract_json('```json\n[{"text": "Q1", "keywords": ["a"]}]\n```')[0]["text"] == "Q1"

    h = make_user(client)
    iv = client.post("/api/interviews", json={"type": "technical", "domain": "python", "num_questions": 2}, headers=h).json()
    iid = iv["id"]
    client.post(f"/api/interviews/{iid}/consent", json={"acknowledged_limitations": True}, headers=h)
    st = client.post(f"/api/interviews/{iid}/start", headers=h)
    assert st.status_code == 200 and st.json()["question_source"]

    p = client.post(f"/api/interviews/{iid}/pause", headers=h)
    assert p.status_code == 200 and p.json()["status"] == "paused"
    assert client.post(f"/api/interviews/{iid}/answer", json={"transcript": "test", "duration_seconds": 5}, headers=h).status_code == 409

    res = client.post(f"/api/interviews/{iid}/resume", headers=h)
    assert res.status_code == 200 and res.json()["status"] == "in_progress"
    assert client.post(f"/api/interviews/{iid}/answer", json={"transcript": "Python FastAPI PostgreSQL indexing", "duration_seconds": 15, "input_mode": "typed"}, headers=h).status_code == 200
    comp = client.post(f"/api/interviews/{iid}/complete", headers=h)
    assert comp.status_code == 200
    ev = comp.json()["evaluation"]
    assert ev["complete"] is False  # partial parameter coverage must never be marked complete
    assert ev["categories"]["communication"]["params"]["speaking_pace"] is None
    assert client.post(f"/api/interviews/{iid}/analyze-frame", files={"file": ("f.jpg", b"123", "image/jpeg")}, headers=h).status_code == 409
