from app.database import SessionLocal
from app.models import Resume

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 2048


def _upload(client, user, pdf):
    r = client.post("/api/resumes", headers=user["h"], files={"file": ("cv.pdf", pdf, "application/pdf")})
    assert r.status_code == 201
    return r.json()["id"]


def _set_text(resume_id, text):
    with SessionLocal() as db:
        r = db.get(Resume, resume_id)
        r.extracted_text = text
        db.commit()


def _create(client, user, **kw):
    body = {"interview_type": "technical", "difficulty": "medium", "domain": "general", "num_questions": 5}
    body.update(kw)
    return client.post("/api/interviews", headers=user["h"], json=body)


def test_options(client, candidate):
    d = client.get("/api/interviews/options", headers=candidate["h"]).json()
    assert d["types"] == ["hr", "technical", "behavioral", "aptitude"] and "web development" in d["domains"]


def test_analyze_resume_endpoint(client, candidate, pdf_bytes):
    rid = _upload(client, candidate, pdf_bytes)
    assert client.post(f"/api/resumes/{rid}/analyze", headers=candidate["h"]).status_code == 422  # blank pdf
    _set_text(rid, "SKILLS\nPython, FastAPI, Docker, PostgreSQL\nPROJECTS\nChat App\n")
    r = client.post(f"/api/resumes/{rid}/analyze", headers=candidate["h"])
    assert r.status_code == 200
    assert "FastAPI" in r.json()["parsed_data"]["all_skills"]
    # stored: listing returns it
    assert client.get("/api/resumes", headers=candidate["h"]).json()[0]["parsed_data"] is not None


def test_create_session_generates_ordered_questions(client, candidate):
    r = _create(client, candidate, num_questions=6)
    assert r.status_code == 201
    d = r.json()
    assert d["status"] == "scheduled" and len(d["questions"]) == 6
    assert [q["order_index"] for q in d["questions"]] == [1, 2, 3, 4, 5, 6]


def test_session_uses_primary_resume_and_auto_analyzes(client, candidate, pdf_bytes):
    rid = _upload(client, candidate, pdf_bytes)
    _set_text(rid, "SKILLS\nPython, Docker, AWS, Git\n")
    d = _create(client, candidate, difficulty="easy").json()
    assert d["resume_id"] == rid
    cats = {q["category"] for q in d["questions"]}
    assert cats & {"Python", "Docker", "AWS", "Git"}
    assert client.get("/api/resumes", headers=candidate["h"]).json()[0]["parsed_data"] is not None


def test_validation_and_roles(client, candidate, recruiter):
    assert _create(client, candidate, domain="underwater basket weaving").status_code == 422
    assert _create(client, candidate, num_questions=2).status_code == 422
    assert client.post("/api/interviews", headers=candidate["h"], json={}).status_code == 422
    assert _create(client, recruiter).status_code == 403
    assert client.post("/api/interviews", json={}).status_code == 401
    assert _create(client, candidate, resume_id=99999).status_code == 404


def test_templates_flow(client, candidate, recruiter):
    body = {"title": "Backend screening", "interview_type": "hr", "difficulty": "easy",
            "domain": "backend development", "num_questions": 4, "duration_minutes": 15}
    assert client.post("/api/templates", headers=candidate["h"], json=body).status_code == 403
    t = client.post("/api/templates", headers=recruiter["h"], json=body)
    assert t.status_code == 201 and t.json()["creator_name"] == "Test User"
    tid = t.json()["id"]
    assert tid in [x["id"] for x in client.get("/api/templates", headers=candidate["h"]).json()]
    d = client.post("/api/interviews", headers=candidate["h"], json={"template_id": tid}).json()
    assert d["interview_type"] == "hr" and d["difficulty"] == "easy" and len(d["questions"]) == 4
    assert client.delete(f"/api/templates/{tid}", headers=candidate["h"]).status_code == 403
    assert client.delete(f"/api/templates/{tid}", headers=recruiter["h"]).status_code == 204


def test_full_interview_lifecycle(client, candidate, candidate2, recruiter):
    d = _create(client, candidate, num_questions=3).json()
    sid, q = d["id"], d["questions"]
    ans = lambda i, body: client.put(f"/api/interviews/{sid}/questions/{q[i]['id']}/answer",
                                      headers=candidate["h"], json=body)
    # can't answer or finish before starting
    assert ans(0, {"duration_seconds": 10}).status_code == 409
    assert client.post(f"/api/interviews/{sid}/complete", headers=candidate["h"]).status_code == 409
    # start (only once)
    assert client.post(f"/api/interviews/{sid}/start", headers=candidate["h"]).json()["status"] == "in_progress"
    assert client.post(f"/api/interviews/{sid}/start", headers=candidate["h"]).status_code == 409
    # answers (upsert)
    assert ans(0, {"duration_seconds": 42.5}).status_code == 200
    assert ans(0, {"duration_seconds": 50, "transcript": "one two three four five"}).json()["words_per_minute"] > 0
    assert ans(1, {"duration_seconds": 30}).status_code == 200
    # recordings
    h = candidate["h"]
    bad = client.post(f"/api/interviews/{sid}/recordings", headers=h, files={"video": ("v.webm", b"not media", "video/webm")})
    assert bad.status_code == 400
    ok = client.post(f"/api/interviews/{sid}/recordings", headers=h,
                     files={"video": ("v.webm", WEBM, "video/webm"), "audio": ("a.webm", WEBM, "audio/webm")})
    assert ok.status_code == 200 and ok.json()["has_video"] and ok.json()["has_audio"]
    # complete
    done = client.post(f"/api/interviews/{sid}/complete", headers=h).json()
    assert done["status"] == "completed" and done["ended_at"]
    assert len(done["answers"]) == 2
    # access control
    for who, code in ((candidate, 200), (recruiter, 200), (candidate2, 404)):
        assert client.get(f"/api/interviews/{sid}", headers=who["h"]).status_code == code
        assert client.get(f"/api/interviews/{sid}/recording/video", headers=who["h"]).status_code == code
    assert client.get(f"/api/interviews/{sid}/recording/video", headers=h).content == WEBM
    assert client.post(f"/api/interviews/{sid}/start", headers=recruiter["h"]).status_code == 404  # owner only
    # listing
    mine = client.get("/api/interviews", headers=h).json()
    assert [s["id"] for s in mine] == [sid]
    assert client.get("/api/interviews", headers=candidate2["h"]).json() == []
    staff = client.get("/api/interviews", params={"candidate_id": candidate["id"]}, headers=recruiter["h"]).json()
    assert [s["id"] for s in staff] == [sid] and staff[0]["candidate_name"] == "Test User"
    # delete
    assert client.delete(f"/api/interviews/{sid}", headers=candidate2["h"]).status_code == 404
    assert client.delete(f"/api/interviews/{sid}", headers=h).status_code == 204
    assert client.get(f"/api/interviews/{sid}", headers=h).status_code == 404


def test_deleting_resume_keeps_sessions(client, candidate, pdf_bytes):
    rid = _upload(client, candidate, pdf_bytes)
    sid = _create(client, candidate).json()["id"]
    assert client.delete(f"/api/resumes/{rid}", headers=candidate["h"]).status_code == 204
    d = client.get(f"/api/interviews/{sid}", headers=candidate["h"]).json()
    assert d["resume_id"] is None and len(d["questions"]) == 5
