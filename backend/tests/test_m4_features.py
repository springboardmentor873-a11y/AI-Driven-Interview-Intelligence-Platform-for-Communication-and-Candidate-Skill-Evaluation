"""Milestone 4 tests: analytics filtering, goals, notification preferences, recruiter assignment,
admin monitoring, PDF/CSV exports, and cross-account isolation."""
from fastapi.testclient import TestClient
from conftest import make_user


def test_m4_goals_prefs_exports_and_recruiter_admin(client: TestClient):
    cand_h = make_user(client, "m4cand@example.com", "candidate")
    other_h = make_user(client, "m4other@example.com", "candidate")
    rec_h = make_user(client, "m4rec@example.com", "recruiter")
    adm_h = make_user(client, "m4adm@example.com", "admin")

    # 1. Candidate goals CRUD
    g = client.post("/api/goals", headers=cand_h, json={"title": "Score 80+ Technical", "target_category": "technical_relevance", "target_score": 80})
    assert g.status_code == 201
    gid = g.json()["id"]
    assert client.get("/api/goals", headers=cand_h).json()[0]["id"] == gid
    assert client.patch(f"/api/goals/{gid}", headers=cand_h, json={"completed": True}).json()["completed"] is True
    assert client.delete(f"/api/goals/{gid}", headers=other_h).status_code == 404
    assert client.delete(f"/api/goals/{gid}", headers=cand_h).status_code == 204

    # 2. Notification preferences
    put_p = client.put("/api/notifications/preferences", headers=cand_h, json={"email_reminders": False, "email_reports": True, "email_assignments": True, "practice_reminders": False, "timezone": "Asia/Kolkata"})
    assert put_p.status_code == 200
    assert client.get("/api/notifications/preferences", headers=cand_h).json()["email_reminders"] is False

    # 3. Create & complete two shared candidate interviews
    ids = []
    for dom in ("backend", "cloud"):
        iv = client.post("/api/interviews", headers=cand_h, json={"type": "technical", "domain": dom, "difficulty": "medium", "num_questions": 1}).json()
        iid = iv["id"]
        client.post(f"/api/interviews/{iid}/consent", headers=cand_h, json={"behavioral_analysis": False, "recording": False, "share_with_recruiters": True, "acknowledged_limitations": True})
        client.post(f"/api/interviews/{iid}/start", headers=cand_h)
        client.post(f"/api/interviews/{iid}/answer", headers=cand_h, json={"transcript": "PostgreSQL B-tree index and Redis cache lower latency with proper write trade-offs.", "duration_seconds": 15, "input_mode": "typed"})
        comp = client.post(f"/api/interviews/{iid}/complete", headers=cand_h)
        assert comp.status_code == 200
        ids.append(iid)

    # Filtered analytics + exports
    an = client.get("/api/analytics/me?domain=cloud", headers=cand_h).json()
    assert an["sessions"] == 1
    assert an["personal_best"] is not None
    assert client.get("/api/analytics/me/summary.pdf", headers=cand_h).content.startswith(b"%PDF-")
    assert "interview_id,date,type" in client.get("/api/analytics/me/export.csv", headers=cand_h).text

    # Candidate own-session compare & search
    assert len(client.get(f"/api/interviews/compare?interview_ids={ids[0]}&interview_ids={ids[1]}", headers=cand_h).json()["sessions"]) == 2
    assert len(client.get("/api/interviews?q=cloud", headers=cand_h).json()) == 1

    # 4. Recruiter profile, compare PDF/CSV, and interview assignment
    cands = client.get("/api/recruiter/candidates?q=m4cand", headers=rec_h).json()
    assert len(cands) == 1
    cid = cands[0]["id"]
    prof = client.get(f"/api/recruiter/candidates/{cid}", headers=rec_h)
    assert prof.status_code == 200 and len(prof.json()["shared_interviews"]) == 2
    cmp_res = client.get(f"/api/recruiter/compare?interview_ids={ids[0]}&interview_ids={ids[1]}", headers=rec_h).json()
    assert "confidence" not in cmp_res["ranking"][0]  # behavioral proxy excluded from recruiter comparison
    assert client.get(f"/api/recruiter/compare.pdf?interview_ids={ids[0]}&interview_ids={ids[1]}", headers=rec_h).content.startswith(b"%PDF-")
    assert "interview_id,candidate" in client.get("/api/recruiter/export.csv", headers=rec_h).text

    # Assign interview to candidate
    assign = client.post("/api/recruiter/assign", headers=rec_h, json={"candidate_id": cid, "type": "hr", "domain": "teamwork", "difficulty": "easy"})
    assert assign.status_code == 201
    notifs = client.get("/api/notifications", headers=cand_h).json()
    assert any(n["kind"] == "assignment" for n in notifs)

    # Cross-account isolation: unshared other candidate is hidden from recruiter
    other_id = client.get("/api/auth/me", headers=other_h).json()["id"]
    assert client.get(f"/api/recruiter/candidates/{other_id}", headers=rec_h).status_code == 404

    # 5. Admin monitoring & analytics
    adm_an = client.get("/api/admin/analytics", headers=adm_h).json()
    assert adm_an["db_ok"] is True and adm_an["total_evaluations"] >= 2
    assert client.get("/api/admin/interviews", headers=adm_h).status_code == 200
    assert client.get("/api/admin/errors", headers=adm_h).status_code == 200
