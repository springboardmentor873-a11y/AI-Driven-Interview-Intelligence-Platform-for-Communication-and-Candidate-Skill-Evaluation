"""End to end: interview > upload > transcription > features > scoring > report, plus recruiter and admin flows."""
from app.database import SessionLocal
from app.models import AuditLog, Job
from app.pipeline import jobs as jobq
from tests.helpers import STRONG, WEAK, answer, auth, make_pdf, make_webm, new_candidate


def drain():
    with SessionLocal() as db:
        jobq.drain_for_tests(db)


def one_question_interview(client, tok, category="technical", text=STRONG, audio=True, segments=2, mode="practice"):
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": category, "num_questions": 1,
                                                               "difficulty": "medium", "adaptive": False, "mode": mode}).json()
    sid, qid = s["id"], s["questions"][0]["id"]
    assert client.post(f"/api/interviews/{sid}/start", headers=auth(tok)).status_code == 403, "consent is required first"
    assert client.post(f"/api/interviews/{sid}/consent", headers=auth(tok), json={"accepted": True}).status_code == 200
    assert client.post(f"/api/interviews/{sid}/start", headers=auth(tok)).status_code == 200
    a = answer(client, tok, sid, qid, text, audio=make_webm(1.5) if audio else None, segments=segments)
    return sid, qid, a


def test_vertical_slice_candidate_to_recruiter(client, staff_tokens):
    tok = new_candidate(client, "Slice Candidate")
    sid, qid, a = one_question_interview(client, tok)
    assert a["job"]["status"] == "queued" and [s["name"] for s in a["job"]["stages"]] == ["assemble", "transcribe", "analyse", "score"]
    r = client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    assert r.status_code == 200 and r.json()["status"] == "processing"
    assert client.get(f"/api/interviews/{sid}/report", headers=auth(tok)).status_code == 409  # still processing
    drain()
    rep = client.get(f"/api/interviews/{sid}/report", headers=auth(tok)).json()
    q = rep["questions"][0]
    ans = q["answer"]
    # pipeline ran every stage and logged providers with latency
    stages = {e["stage"]: e for e in ans["provider_log"]}
    assert {"assemble", "transcribe", "vad", "prosody", "analyse", "score"} <= set(stages)
    assert stages["assemble"]["audio_seconds"] >= 2.9  # two recorder segments of 1.5 s were joined
    assert stages["transcribe"]["provider"] == "browser" and stages["vad"]["provider"] == "silero-vad"
    assert all("latency_ms" in e for e in ans["provider_log"])
    # measured and judged are separate, and judged scores cite transcript spans
    assert ans["measured"]["wpm"] and ans["measured"]["waveform"]
    params = {k: p for c in ans["scores"]["categories"].values() for k, p in c["parameters"].items()}
    assert params["speaking_pace"]["basis"] == "measured" and params["problem_solving"]["basis"] == "judged"
    for k, p in params.items():
        if p["score"] is not None:
            assert p["evidence"], f"{k} has no evidence"
    assert params["problem_solving"]["anchor"]
    # report-level totals follow the spec formula
    s = rep["scores"]
    w = rep["weights_used"]
    assert abs(sum(s[c] * w[c] for c in w) - s["overall"]) < 0.2 and s["rating"]
    for key in ("strengths", "weaknesses", "suggestions", "practice_recommendations", "learning_resources"):
        assert key in rep["feedback"]
    assert all(e.get("quote") is not None for pt in rep["feedback"]["strengths"] + rep["feedback"]["weaknesses"] for e in pt["evidence"])
    assert rep["recommendation"] is None, "candidates do not see the hiring recommendation"
    # replay assets
    assert client.get(f"/api/interviews/{sid}/answers/{ans['id']}/audio", headers=auth(tok)).headers["content-type"] == "audio/wav"
    vtt = client.get(f"/api/interviews/{sid}/answers/{ans['id']}/captions.vtt", headers=auth(tok)).text
    assert vtt.startswith("WEBVTT") and "-->" in vtt
    # recruiter sees the scored report; the view is audited
    rt = staff_tokens["recruiter"]
    rrep = client.get(f"/api/interviews/{sid}/report", headers=auth(rt)).json()
    assert rrep["recommendation"]["label"] and rrep["overall_status"] in ("ok", "partial")
    with SessionLocal() as db:
        assert db.query(AuditLog).filter(AuditLog.action == "report_view", AuditLog.target_id == sid).count() >= 1
    pdf = client.get(f"/api/interviews/{sid}/report.pdf", headers=auth(rt))
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_resumable_upload_reports_missing_chunks(client):
    tok = new_candidate(client)
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": "hr", "num_questions": 1}).json()
    sid, qid = s["id"], s["questions"][0]["id"]
    client.post(f"/api/interviews/{sid}/consent", headers=auth(tok), json={"accepted": True})
    aid = client.post(f"/api/interviews/{sid}/questions/{qid}/attempt", headers=auth(tok)).json()["answer_id"]
    data = make_webm(1.0)
    client.put(f"/api/interviews/{sid}/answers/{aid}/segments/0/chunks/0", headers=auth(tok), content=data[:4000])
    r = client.post(f"/api/interviews/{sid}/answers/{aid}/submit", headers=auth(tok),
                    json={"manifest": {"0": 2}, "browser_segments": [{"text": "hello", "t0": 0, "t1": 1}], "duration_sec": 2})
    assert r.status_code == 409 and r.json()["missing"] == [[0, 1]]
    # the reload case: GET shows the answer still recording so the client can resume
    assert client.get(f"/api/interviews/{sid}", headers=auth(tok)).json()["resume_answer"]["answer_id"] == aid
    client.put(f"/api/interviews/{sid}/answers/{aid}/segments/0/chunks/1", headers=auth(tok), content=data[4000:])
    r = client.post(f"/api/interviews/{sid}/answers/{aid}/submit", headers=auth(tok),
                    json={"manifest": {"0": 2}, "browser_segments": [{"text": "hello there", "t0": 0, "t1": 1}], "duration_sec": 2})
    assert r.status_code == 200
    # a non-media first chunk is refused
    aid2 = None
    s2 = client.post("/api/interviews", headers=auth(tok), json={"interview_type": "hr", "num_questions": 1}).json()
    client.post(f"/api/interviews/{s2['id']}/consent", headers=auth(tok), json={"accepted": True})
    aid2 = client.post(f"/api/interviews/{s2['id']}/questions/{s2['questions'][0]['id']}/attempt", headers=auth(tok)).json()["answer_id"]
    assert client.put(f"/api/interviews/{s2['id']}/answers/{aid2}/segments/0/chunks/0", headers=auth(tok), content=b"not audio").status_code == 400


def test_followup_is_asked_once_and_logged(client):
    tok = new_candidate(client)
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": "behavioral", "num_questions": 2, "adaptive": True}).json()
    sid = s["id"]
    client.post(f"/api/interviews/{sid}/consent", headers=auth(tok), json={"accepted": True})
    first = s["questions"][0]["id"]
    r = answer(client, tok, sid, first, "We had a problem and the team fixed it eventually, it was fine.")
    assert r["followup_added"] and "only" in r["followup_reason"]
    fu = r["next_question"]
    assert fu["is_followup"] and fu["parent_id"] == first
    r2 = answer(client, tok, sid, fu["id"], "I fixed it.")
    assert not r2["followup_added"], "no follow-up on a follow-up"


def test_typed_answer_and_skipped_question(client):
    tok = new_candidate(client)
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": "hr", "num_questions": 2, "adaptive": False}).json()
    sid = s["id"]
    client.post(f"/api/interviews/{sid}/consent", headers=auth(tok), json={"accepted": True})
    answer(client, tok, sid, s["questions"][0]["id"], STRONG, typed=True)
    client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    drain()
    rep = client.get(f"/api/interviews/{sid}/report", headers=auth(tok)).json()
    a0 = rep["questions"][0]["answer"]
    assert a0["transcript_source"] == "typed"
    pace = a0["scores"]["categories"]["communication"]["parameters"]["speech_clarity"]
    assert pace["score"] is None, "typed answers are not scored on voice clarity"
    assert rep["questions"][1]["skipped"] is True


def test_overrides_decisions_share_review_and_audit(client, staff_tokens):
    tok = new_candidate(client, "Override Candidate")
    sid, qid, a = one_question_interview(client, tok, audio=False, mode="assessment")
    client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    drain()
    rt = staff_tokens["recruiter"]
    rep = client.get(f"/api/interviews/{sid}/report", headers=auth(rt)).json()
    before = rep["scores"]["overall"]
    aid = rep["questions"][0]["answer"]["id"]
    # candidates cannot override; recruiters must give a reason
    assert client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(tok),
                       json={"target": "category.communication", "new_value": 10, "reason_code": "other"}).status_code == 403
    assert client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(rt),
                       json={"target": "category.communication", "new_value": 10, "reason_code": "nope"}).status_code == 400
    r = client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(rt),
                    json={"target": "category.communication", "new_value": 10, "reason_code": "evidence_misread", "note": "test"})
    assert r.status_code == 200 and r.json()["version"] == 1 and r.json()["overall"] != before
    r = client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(rt),
                    json={"answer_id": aid, "target": "technical.domain_knowledge", "new_value": 90, "reason_code": "missing_context"})
    assert r.status_code == 200
    r = client.post(f"/api/recruiter/interviews/{sid}/overrides", headers=auth(rt),
                    json={"answer_id": aid, "target": "technical.domain_knowledge", "new_value": 80, "reason_code": "missing_context"})
    assert r.json()["version"] == 2
    rep2 = client.get(f"/api/interviews/{sid}/report", headers=auth(rt)).json()
    p = rep2["questions"][0]["answer"]["scores"]["categories"]["technical"]["parameters"]["domain_knowledge"]
    assert p["status"] == "overridden" and p["score"] == 80 and p["override"]["version"] == 2
    assert len(rep2["overrides"]) == 3 and rep2["category_overrides"]["communication"]["human"] == 10
    # a human decides; reject needs confirmation and a reason
    assert client.post(f"/api/recruiter/interviews/{sid}/decision", headers=auth(rt), json={"decision": "reject"}).status_code == 400
    assert client.post(f"/api/recruiter/interviews/{sid}/decision", headers=auth(rt),
                       json={"decision": "reject", "confirm": True, "note": "Did not meet the bar on design depth."}).status_code == 200
    # signed share link, read-only, with PDF
    link = client.post(f"/api/interviews/{sid}/share", headers=auth(rt), json={"days": 3}).json()
    shared = client.get(f"/api/share/{link['token']}").json()
    assert shared["shared"] and shared["overrides"] == [] and shared["decisions"] == [] and "email" not in shared["candidate"]
    assert client.get(f"/api/share/{link['token']}/report.pdf").content[:4] == b"%PDF"
    client.delete(f"/api/interviews/{sid}/share/{link['id']}", headers=auth(rt))
    assert client.get(f"/api/share/{link['token']}").status_code == 404
    assert client.get("/api/share/not-a-real-token").status_code == 404
    # audit trail lists views and changes
    cid = rep["candidate"]["id"]
    trail = client.get(f"/api/recruiter/candidates/{cid}/audit", headers=auth(rt)).json()
    actions = {t["action"] for t in trail}
    assert {"report_view", "score_override", "decision", "share_link_create", "share_link_view", "recording_consent"} <= actions


def test_integrity_signals_are_informational(client, staff_tokens):
    tok = new_candidate(client)
    sid, qid, a = one_question_interview(client, tok, audio=False)
    client.post(f"/api/interviews/{sid}/integrity", headers=auth(tok), json={"type": "tab_hidden", "question_id": qid})
    client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    drain()
    cand = client.get(f"/api/interviews/{sid}/report", headers=auth(tok)).json()
    rec = client.get(f"/api/interviews/{sid}/report", headers=auth(staff_tokens["recruiter"])).json()
    assert cand["integrity"] == [] and rec["integrity"][0]["type"] == "tab_hidden"
    tok2 = new_candidate(client)
    sid2, _, _ = one_question_interview(client, tok2, audio=False)
    client.post(f"/api/interviews/{sid2}/complete", headers=auth(tok2))
    drain()
    other = client.get(f"/api/interviews/{sid2}/report", headers=auth(tok2)).json()
    assert other["scores"] == cand["scores"], "the same answer scores the same with or without integrity events"


def test_retry_and_diff_in_practice_mode(client):
    tok = new_candidate(client)
    sid, qid, a = one_question_interview(client, tok, text=WEAK + " " + WEAK + " " + WEAK, audio=False)
    client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    drain()
    aid = a["answer_id"]
    r = client.post(f"/api/interviews/{sid}/answers/{aid}/retry", headers=auth(tok))
    assert r.status_code == 200 and r.json()["attempt_no"] == 2
    answer(client, tok, sid, qid, STRONG)
    client.post(f"/api/interviews/{sid}/complete", headers=auth(tok))
    drain()
    d = client.get(f"/api/interviews/{sid}/answers/{aid}/diff", headers=auth(tok)).json()
    assert d["before"]["attempt_no"] == 1 and d["after"]["attempt_no"] == 2
    assert d["after"]["overall"] > d["before"]["overall"]
    assert d["after"]["metrics"]["filler_rate"] < d["before"]["metrics"]["filler_rate"]


def test_failed_stage_can_be_retried(client, monkeypatch):
    from app.pipeline import worker

    tok = new_candidate(client)
    calls = {"n": 0}
    real = worker.process_answer_stage

    def flaky(db, job, stage):
        if stage == "analyse" and calls["n"] < 5:
            calls["n"] += 1
            raise RuntimeError("simulated failure")
        return real(db, job, stage)

    monkeypatch.setattr(worker, "process_answer_stage", flaky)
    sid, qid, a = one_question_interview(client, tok, audio=False)
    drain()
    jid = a["job"]["id"]
    job = client.get(f"/api/jobs/{jid}", headers=auth(tok)).json()
    assert job["status"] == "failed" and "simulated failure" in job["error"]
    assert [s["status"] for s in job["stages"]][:3] == ["done", "done", "failed"]
    r = client.post(f"/api/jobs/{jid}/retry", headers=auth(tok))
    assert r.status_code == 200
    drain()
    job = client.get(f"/api/jobs/{jid}", headers=auth(tok)).json()
    assert job["status"] == "done"
    events = client.get(f"/api/jobs/{jid}/events", headers=auth(tok)).text
    assert "event: end" in events and '"status": "done"' in events


def test_recruiter_tools(client, staff_tokens):
    rt = staff_tokens["recruiter"]
    rub = client.get("/api/rubric", headers=auth(rt)).json()
    assert len(rub["competencies"]) == 6 and all(len(c["anchors"]) == 5 for c in rub["competencies"])
    bank = client.post("/api/recruiter/question-banks", headers=auth(rt), json={
        "title": "Data Engineer", "jd_text": "We need a data engineer with Python, SQL, Spark and AWS experience who shows "
                                            "leadership and stakeholder management and can build reliable pipelines."}).json()
    assert bank["status"] == "draft" and bank["questions"] and bank["competencies"]
    qs = bank["questions"][:2]
    qs[0]["text"] = "Edited: how would you make a nightly pipeline idempotent?"
    edited = client.put(f"/api/recruiter/question-banks/{bank['id']}", headers=auth(rt), json={"questions": qs}).json()
    assert len(edited["questions"]) == 2 and edited["questions"][0]["text"].startswith("Edited")
    approved = client.post(f"/api/recruiter/question-banks/{bank['id']}/approve", headers=auth(rt)).json()
    assert approved["status"] == "approved" and approved["template_id"]
    tpls = client.get("/api/recruiter/templates", headers=auth(rt)).json()
    assert any(t["id"] == approved["template_id"] and t["num_questions"] == 2 for t in tpls)
    cal = client.get("/api/recruiter/calibration", headers=auth(rt)).json()
    assert "candidates" in cal and "questions" in cal
    assert isinstance(client.get("/api/recruiter/review", headers=auth(rt)).json(), list)


def test_resume_and_admin_flows(client, staff_tokens):
    tok = new_candidate(client)
    r = client.post("/api/resumes", headers=auth(tok), files={"file": ("cv.pdf", make_pdf(), "application/pdf")})
    res = r.json()
    flat = sum(res["skills"].values(), [])
    assert "python" in flat and res["experience_years"] >= 3 and res["education"][0]["institution"]
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": "mixed", "num_questions": 5, "resume_id": res["id"]}).json()
    assert any("resume mentions" in q["text"].lower() for q in s["questions"])
    at = staff_tokens["admin"]
    st = client.get("/api/admin/ai-status", headers=auth(at)).json()
    assert st["llm"]["active"] == "rules" and "flags" in st
    assert client.get("/api/admin/stats", headers=auth(at)).status_code == 200
    assert client.get("/api/admin/users", headers=auth(staff_tokens["recruiter"])).status_code == 403
    cfg = client.get("/api/auth/config").json()
    assert cfg["providers"]["demo_mode"] is True and cfg["flags"]["replay"] is True
    with SessionLocal() as db:
        assert db.query(Job).count() > 0
