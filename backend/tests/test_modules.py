"""Module coverage for spec sections 4.1 to 4.9 not exercised by the end-to-end slice."""
from app.database import SessionLocal
from app.pipeline import jobs as jobq
from app.services import resume_parser as rp
from app.services.question_gen import generate_questions
from tests.helpers import RESUME_LINES, STRONG, VISION, answer, auth, make_pdf, new_candidate

RESUME = "\n".join(RESUME_LINES)


def test_resume_parser_extracts_skills_experience_education_and_summary():
    skills = rp.detect_skills(RESUME)
    flat = {s.lower() for group in skills.values() for s in group}
    assert {"python", "react", "fastapi", "aws", "docker", "postgresql"} <= flat          # R2, R4
    entries, years = rp.parse_experience(RESUME)
    assert years >= 3 and any("Acme" in (e.get("company") or e.get("title") or "") + str(e) for e in entries)  # R3
    edu = rp.parse_education(RESUME)
    assert edu and edu[0]["year"] == "2021" and "National Institute of Technology" in str(edu[0])  # R5
    summary = rp.build_summary(rp.guess_name(RESUME), years, skills, edu)
    assert "Priya Sharma" in summary and str(int(years)) in summary                        # R6


def test_resume_upload_rejects_non_pdf_and_parses_pdf(client):
    tok = new_candidate(client, "Resume Owner")
    bad = client.post("/api/resumes", headers=auth(tok), files={"file": ("cv.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code in (400, 415, 422)                                               # R1 signature check
    ok = client.post("/api/resumes", headers=auth(tok), files={"file": ("cv.pdf", make_pdf(), "application/pdf")})
    assert ok.status_code == 200, ok.text
    assert ok.json()["experience_years"] >= 3


def test_question_generation_by_type_difficulty_and_resume():
    class R:  # minimal resume shape used by the generator
        skills = {"backend": ["FastAPI"], "cloud": ["AWS"]}
        primary_domain = "system_design"
        experience_years = 3
        candidate_name = "Priya"
        technologies = ["fastapi", "aws"]
    for kind in ("hr", "technical", "behavioral", "aptitude"):
        qs, _ = generate_questions(kind, "general", "easy", 3, None)
        assert len(qs) == 3 and all(q["category"] == kind for q in qs)                       # G2
        assert all(q.get("difficulty") in ("easy", "medium", "hard") for q in qs)             # G3
    mixed, _ = generate_questions("technical", "system_design", "medium", 4, R())
    assert any(q.get("personalized") for q in mixed)                 # G4 resume-personalised


def test_logout_all_revokes_existing_tokens(client):
    tok = new_candidate(client, "Session Owner")
    assert client.get("/api/auth/me", headers=auth(tok)).status_code == 200
    assert client.post("/api/auth/logout-all", headers=auth(tok)).status_code == 200      # A3
    assert client.get("/api/auth/me", headers=auth(tok)).status_code == 401


def _completed_interview(client, tok, kind="technical"):
    s = client.post("/api/interviews", headers=auth(tok), json={"interview_type": kind, "domain": "general",
                    "difficulty": "medium", "num_questions": 2, "adaptive": False}).json()
    sid = s["id"]
    assert client.post(f"/api/interviews/{sid}/consent", headers=auth(tok), json={"accepted": True}).status_code == 200
    assert client.post(f"/api/interviews/{sid}/start", headers=auth(tok)).status_code == 200
    for q in s["questions"]:
        answer(client, tok, sid, q["id"], STRONG, vision=VISION)
    assert client.post(f"/api/interviews/{sid}/complete", headers=auth(tok)).status_code == 200
    with SessionLocal() as db:
        jobq.drain_for_tests(db)
    return sid


def test_candidate_analytics_history_notifications_and_recruiter_views(client, staff_tokens):
    tok = new_candidate(client, "Analytics Person")
    sid = _completed_interview(client, tok)
    _completed_interview(client, new_candidate(client, "Second Person"), kind="behavioral")
    a = client.get("/api/analytics/me", headers=auth(tok)).json()                          # D1, D2, D3, D5
    assert a["total_sessions"] >= 1
    assert a["skill_wise"] and a["averages"]["communication"] is not None
    assert a["trend"] and a["trend"][-1]["session_id"] == sid
    assert "weak_area_prediction" in a
    notes = client.get("/api/notifications", headers=auth(tok)).json()                      # N2, N5
    assert any("report" in (n.get("title", "") + n.get("body", "")).lower() for n in (notes.get("items") if isinstance(notes, dict) else notes))
    assert client.get(f"/api/interviews/{sid}/report.pdf", headers=auth(tok)).content[:4] == b"%PDF"  # N4
    rt = staff_tokens["recruiter"]
    cands = client.get("/api/recruiter/candidates", headers=auth(rt)).json()                # D6, A7
    rows = cands.get("items", cands) if isinstance(cands, dict) else cands
    me = next(c for c in rows if c["name"] == "Analytics Person")
    assert client.get(f"/api/recruiter/candidates/{me['id']}", headers=auth(rt)).status_code == 200
    other = next(c for c in rows if c["id"] != me["id"])
    cmp = client.get(f"/api/recruiter/compare?ids={me['id']},{other['id']}", headers=auth(rt))
    body = cmp.json()
    assert cmp.status_code == 200 and len(body if isinstance(body, list) else body["candidates"]) == 2
    assert client.get("/api/recruiter/sessions", headers=auth(rt)).status_code == 200      # A7 monitor sessions
    assert client.get("/api/recruiter/live", headers=auth(rt)).status_code == 200          # N3 session alerts
