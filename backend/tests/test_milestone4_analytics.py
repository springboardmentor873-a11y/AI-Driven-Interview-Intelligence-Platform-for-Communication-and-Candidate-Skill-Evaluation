"""PostgreSQL-backed tests for Milestone 4 Part 1 analytics & pending recruiter requests."""

from datetime import timedelta

from app.candidate.models import InterviewSession, Resume
from app.core.clock import utcnow
from tests.auth.helpers import (
    PASSWORD,
    bearer,
    create_user,
    login_ok,
    set_status_sql,
    user_with_token,
)


async def test_candidate_analytics_excludes_unevaluated_and_handles_missing_confidence(
    client, session
):
    cand, token = await user_with_token(client, session, ("candidate",), "m4_cand1@example.com")
    other, _ = await user_with_token(client, session, ("candidate",), "m4_cand_other@example.com")

    now = utcnow()
    # 1. Evaluated partial written-only session (confidence unavailable, 75% weight coverage)
    s1 = InterviewSession(
        user_id=cand.id,
        job_role="Backend Engineer",
        category="Technical",
        difficulty="Intermediate",
        question_count=2,
        duration_seconds=120,
        status="completed",
        score=76,
        evaluation_status="completed",
        submitted_at=now - timedelta(days=2),
        evaluated_at=now - timedelta(days=2),
        questions=[
            {"question_order": 1, "question_text": "Q1", "related_skill_or_topic": "PostgreSQL"},
            {"question_order": 2, "question_text": "Q2", "related_skill_or_topic": "FastAPI"},
        ],
        responses=[
            {"question_order": 1, "answer": "Use composite indexes and EXPLAIN ANALYZE."},
            {"question_order": 2, "answer": "Use async drivers and dependency injection."},
        ],
        evaluation={
            "overall_score": 76,
            "pillar_scores": {
                "communication": 78,
                "confidence": None,
                "technical_relevance": 74,
                "professionalism": 76,
            },
            "scoring_breakdown": {
                "available_weight_coverage": 0.75,
                "is_complete_assessment": False,
            },
            "question_evaluations": [
                {
                    "question_order": 1,
                    "related_skill_or_topic": "PostgreSQL",
                    "status": "answered",
                    "score": 8,
                },
                {
                    "question_order": 2,
                    "related_skill_or_topic": "FastAPI",
                    "status": "answered",
                    "score": 6,
                },
            ],
        },
    )

    # 2. Evaluated complete session WITH speech metrics
    s2 = InterviewSession(
        user_id=cand.id,
        job_role="Python Developer",
        category="Technical",
        difficulty="Advanced",
        question_count=1,
        duration_seconds=90,
        status="completed",
        score=88,
        evaluation_status="completed",
        submitted_at=now - timedelta(days=1),
        evaluated_at=now - timedelta(days=1),
        questions=[
            {"question_order": 1, "question_text": "Q1", "related_skill_or_topic": "PostgreSQL"},
        ],
        responses=[
            {
                "question_order": 1,
                "answer": "Read replicas and pgBouncer pooling.",
                "audio_transcript": "Um we use read replicas and pgBouncer connection pooling.",
            }
        ],
        speech_metrics={
            "status": "completed",
            "transcribed_question_count": 1,
            "total_spoken_words": 40,
            "total_fillers": 2,
            "filler_rate_percent": 5.0,
            "average_wpm": 130.0,
            "average_clarity_score": 86,
            "average_grammar_score": 88,
            "average_completeness_score": 85,
        },
        evaluation={
            "overall_score": 88,
            "pillar_scores": {
                "communication": 86,
                "confidence": 85,
                "technical_relevance": 90,
                "professionalism": 90,
            },
            "scoring_breakdown": {
                "available_weight_coverage": 1.0,
                "is_complete_assessment": True,
            },
            "question_evaluations": [
                {
                    "question_order": 1,
                    "related_skill_or_topic": "PostgreSQL",
                    "status": "answered",
                    "score": 9,
                }
            ],
        },
    )

    # 3. Completed but unevaluated (0-answer Not Assessed) -> MUST NOT dilute average
    s3 = InterviewSession(
        user_id=cand.id,
        job_role="Python Developer",
        category="HR",
        difficulty="Beginner",
        question_count=2,
        duration_seconds=30,
        status="completed",
        score=None,
        evaluation_status="completed",
        submitted_at=now,
        questions=[{"question_order": 1, "question_text": "Q1"}],
        responses=[{"question_order": 1, "answer": ""}],
        evaluation={
            "overall_score": None,
            "rating_label": "Not assessed",
            "question_evaluations": [],
        },
    )

    # 4. In-progress session -> counted as active/in_progress, NOT completed
    s4 = InterviewSession(
        user_id=cand.id,
        job_role="Cloud Engineer",
        category="Behavioral",
        difficulty="Intermediate",
        question_count=3,
        duration_seconds=15,
        status="in_progress",
        score=None,
    )

    # 5. Another candidate's session -> MUST NEVER leak into cand's analytics
    s_other = InterviewSession(
        user_id=other.id,
        job_role="Other Role",
        category="Technical",
        difficulty="Advanced",
        question_count=1,
        duration_seconds=100,
        status="completed",
        score=20,
        evaluation_status="completed",
    )

    r1 = Resume(user_id=cand.id, filename="cand1.pdf", file_size=1024, status="parsed")
    session.add_all([s1, s2, s3, s4, s_other, r1])
    await session.commit()

    res = await client.get("/api/v1/candidate/analytics", headers=bearer(token))
    assert res.status_code == 200, res.text
    body = res.json()

    summary = body["summary"]
    assert summary["total_interviews"] == 4
    assert summary["completed_interviews"] == 3
    assert summary["in_progress_interviews"] == 1
    assert summary["evaluated_interviews"] == 2
    assert summary["unevaluated_completed_interviews"] == 1
    assert summary["total_practice_time_seconds"] == 240
    # Average strictly over s1 (76) and s2 (88) = 82.0 (s3=None excluded!)
    assert summary["average_score"] == 82.0
    assert summary["best_score"] == 88
    assert summary["latest_score"] == 88
    assert summary["score_delta_from_previous"] == 12
    assert summary["complete_assessments_count"] == 1
    assert summary["partial_assessments_count"] == 1
    assert summary["resumes_uploaded"] == 1
    assert summary["parsed_resumes"] == 1

    # Preserved nominal weights 30 / 25 / 30 / 15
    assert body["pillar_weights"] == {
        "communication": 0.30,
        "confidence": 0.25,
        "technical_relevance": 0.30,
        "professionalism": 0.15,
    }

    # Confidence average MUST only reflect s2 (85.0), NEVER counting s1 (None) as 0!
    comp_map = {c["key"]: c for c in body["competency_breakdown"]}
    assert comp_map["confidence"]["average_score"] == 85.0
    assert comp_map["confidence"]["evaluated_count"] == 1
    assert comp_map["confidence"]["unavailable_count"] == 1
    assert comp_map["communication"]["average_score"] == 82.0

    # Skill performance: PostgreSQL attempted twice (8 & 9 -> avg 8.5), FastAPI once (6.0)
    skills = {sk["topic"]: sk for sk in body["skill_performance"]}
    assert skills["PostgreSQL"]["attempts"] == 2
    assert skills["PostgreSQL"]["average_score_10"] == 8.5
    assert skills["FastAPI"]["average_score_10"] == 6.0

    # Speech trends populated strictly from s2
    st = body["speech_trends"]
    assert st["sessions_with_speech_count"] == 1
    assert st["average_wpm"] == 130.0
    assert st["total_fillers"] == 2
    assert st["average_filler_rate_percent"] == 5.0
    assert st["pronunciation_status"] == "unavailable"

    # Evidence-based recommendations generated deterministically (mentions FastAPI & filler rate)
    rec_titles = " ".join(r["title"] for r in body["recommendations"])
    assert "FastAPI" in rec_titles
    assert "filler" in rec_titles.lower()

    # Filtered candidate analytics: category=Technical & difficulty=Advanced matches only s2
    filtered = await client.get(
        "/api/v1/candidate/analytics",
        headers=bearer(token),
        params={"days": 30, "category": "Technical", "difficulty": "Advanced"},
    )
    assert filtered.status_code == 200, filtered.text
    f_body = filtered.json()
    assert f_body["summary"]["total_interviews"] == 1
    assert f_body["summary"]["evaluated_interviews"] == 1
    assert f_body["summary"]["average_score"] == 88.0


async def test_recruiter_analytics_and_server_side_filtering(client, session):
    cand_top, cand_token = await user_with_token(
        client, session, ("candidate",), "m4_top@example.com"
    )
    cand_mid, _ = await user_with_token(client, session, ("candidate",), "m4_mid@example.com")
    admin_only = await create_user(
        session, email="m4_pure_admin@example.com", roles=("admin",)
    )
    _rec, rec_token = await user_with_token(
        client, session, ("recruiter",), "m4_recruiter@example.com"
    )

    session.add_all(
        [
            InterviewSession(
                user_id=cand_top.id,
                job_role="Python Developer",
                category="Technical",
                difficulty="Advanced",
                question_count=3,
                duration_seconds=180,
                status="completed",
                score=91,
                evaluation_status="completed",
                evaluation={
                    "pillar_scores": {
                        "communication": 90,
                        "confidence": None,
                        "technical_relevance": 92,
                        "professionalism": 90,
                    },
                    "scoring_breakdown": {"is_complete_assessment": False},
                },
            ),
            InterviewSession(
                user_id=cand_mid.id,
                job_role="Data Analyst",
                category="HR",
                difficulty="Beginner",
                question_count=2,
                duration_seconds=90,
                status="completed",
                score=64,
                evaluation_status="completed",
                evaluation={
                    "pillar_scores": {
                        "communication": 65,
                        "confidence": None,
                        "technical_relevance": 62,
                        "professionalism": 66,
                    },
                    "scoring_breakdown": {"is_complete_assessment": False},
                },
            ),
            Resume(user_id=cand_top.id, filename="top.pdf", file_size=2048, status="parsed"),
        ]
    )
    await session.commit()

    # Candidate must get 403 on recruiter analytics & discovery
    denied = await client.get("/api/v1/recruiter/analytics", headers=bearer(cand_token))
    assert denied.status_code == 403

    # Recruiter server-side filtering & sorting
    filtered = await client.get(
        "/api/v1/recruiter/candidates",
        headers=bearer(rec_token),
        params={"min_score": 80, "category": "Technical", "sort_by": "score_desc"},
    )
    assert filtered.status_code == 200
    f_body = filtered.json()
    assert f_body["total"] == 1
    assert f_body["items"][0]["email"] == "m4_top@example.com"
    assert f_body["items"][0]["average_score"] == 91.0
    assert f_body["items"][0]["best_score"] == 91

    # Recruiter cannot inspect pure admin account via candidate detail route
    admin_detail = await client.get(
        f"/api/v1/recruiter/candidates/{admin_only.id}",
        headers=bearer(rec_token),
    )
    assert admin_detail.status_code == 404

    # Recruiter analytics endpoint
    ana = await client.get("/api/v1/recruiter/analytics", headers=bearer(rec_token))
    assert ana.status_code == 200, ana.text
    a_body = ana.json()
    assert a_body["summary"]["total_candidates"] == 2
    assert a_body["summary"]["evaluated_interviews"] == 2
    assert a_body["summary"]["average_candidate_score"] == 77.5
    assert a_body["candidate_comparisons"][0]["email"] == "m4_top@example.com"
    assert "never generate hiring or rejection decisions" in a_body["privacy_notice"].lower()


async def test_admin_analytics_and_genuine_pending_recruiter_requests(client, session):
    admin = await create_user(session, email="m4_admin@example.com", roles=("admin",))
    admin_token, _ = await login_ok(client, admin.email, PASSWORD)

    # Normal candidate registration -> NOT a pending recruiter request
    reg_normal = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "m4_normal_cand@example.com",
            "password": PASSWORD,
            "full_name": "Normal Cand",
        },
    )
    assert reg_normal.status_code == 201
    assert reg_normal.json()["recruiter_approval_requested"] is False

    # Candidate registering from Recruiter workspace with request_recruiter_access=True
    reg_rec_req = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "m4_pending_rec@example.com",
            "password": PASSWORD,
            "full_name": "Pending Recruiter",
            "request_recruiter_access": True,
        },
    )
    assert reg_rec_req.status_code == 201
    req_user = reg_rec_req.json()
    assert req_user["roles"] == ["candidate"]  # Never self-grants recruiter!
    assert req_user["recruiter_approval_requested"] is True

    # Verify the pending user still gets 403 on recruiter endpoints before admin approval
    pending_token, _ = await login_ok(client, "m4_pending_rec@example.com", PASSWORD)
    rec_denied = await client.get("/api/v1/recruiter/analytics", headers=bearer(pending_token))
    assert rec_denied.status_code == 403

    # Admin sees exact genuine pending_recruiter_requests == 1
    ana1 = await client.get("/api/v1/admin/analytics", headers=bearer(admin_token))
    assert ana1.status_code == 200, ana1.text
    a1 = ana1.json()
    assert a1["user_metrics"]["pending_recruiter_requests"] == 1
    assert len(a1["pending_recruiters"]) == 1
    assert a1["pending_recruiters"][0]["email"] == "m4_pending_rec@example.com"
    assert len(a1["activity_trends"]) == 14

    # Filter /admin/users?pending_recruiter=true
    pending_page = await client.get(
        "/api/v1/admin/users",
        headers=bearer(admin_token),
        params={"pending_recruiter": True},
    )
    assert pending_page.status_code == 200
    assert pending_page.json()["total"] == 1

    # Admin grants recruiter role -> pending request clears automatically
    grant = await client.post(
        f"/api/v1/admin/users/{req_user['id']}/roles",
        headers=bearer(admin_token),
        json={"role": "recruiter"},
    )
    assert grant.status_code == 200
    assert grant.json()["recruiter_approval_requested"] is False

    # Normal candidate submits a later recruiter request via /candidate/recruiter-request,
    # then admin dismisses it
    norm_token, _ = await login_ok(client, "m4_normal_cand@example.com", PASSWORD)
    late_req = await client.post(
        "/api/v1/candidate/recruiter-request",
        headers=bearer(norm_token),
    )
    assert late_req.status_code == 200
    assert late_req.json()["recruiter_approval_requested"] is True

    dismiss = await client.post(
        f"/api/v1/admin/users/{reg_normal.json()['id']}/recruiter-request/dismiss",
        headers=bearer(admin_token),
    )
    assert dismiss.status_code == 200
    assert dismiss.json()["recruiter_approval_requested"] is False
    assert "recruiter" not in dismiss.json()["roles"]

    # Candidate / recruiter cannot access admin analytics
    c_ana = await client.get("/api/v1/admin/analytics", headers=bearer(norm_token))
    r_ana = await client.get("/api/v1/admin/analytics", headers=bearer(pending_token))
    assert c_ana.status_code == 403
    assert r_ana.status_code == 403


async def test_admin_oversight_recruiter_endpoints_and_candidate_ownership_isolation(
    client, session
):
    """Admins can inspect recruiter analytics, candidate directory, and PDF reports read-only,
    without implicitly gaining recruiter role, and candidate /candidate/* practice stays isolated.
    """
    admin_only, admin_token = await user_with_token(
        client, session, ("admin",), "m4_admin_oversight@example.com"
    )
    cand, cand_token = await user_with_token(
        client, session, ("candidate",), "m4_cand_private@example.com"
    )

    resume = Resume(user_id=cand.id, filename="cand_cv.pdf", file_size=1024, status="parsed")
    iv = InterviewSession(
        user_id=cand.id,
        job_role="Platform Engineer",
        category="Technical",
        difficulty="Intermediate",
        question_count=1,
        duration_seconds=180,
        status="completed",
        evaluation_status="completed",
        score=88,
        questions=[{"question_text": "Explain ACID.", "category": "Technical"}],
        responses=[{"question": "Explain ACID.", "answer": "Atomicity, Consistency..."}],
        evaluation={
            "overall_score": 88,
            "rating_label": "Good",
            "pillar_scores": {
                "communication": 86,
                "confidence": None,
                "technical_relevance": 90,
                "professionalism": 87,
            },
            "scoring_breakdown": {
                "available_weight_coverage": 0.75,
                "is_complete_assessment": False,
                "calculation_method": "Renormalized across available pillars.",
            },
        },
        submitted_at=utcnow(),
    )
    session.add_all([resume, iv])
    await session.commit()

    # 1. Admin without explicit recruiter role can read recruiter oversight endpoints
    stats_res = await client.get("/api/v1/recruiter/stats", headers=bearer(admin_token))
    assert stats_res.status_code == 200
    ana = await client.get("/api/v1/recruiter/analytics", headers=bearer(admin_token))
    assert ana.status_code == 200
    assert ana.json()["summary"]["total_candidates"] == 1

    cand_list = await client.get("/api/v1/recruiter/candidates", headers=bearer(admin_token))
    assert cand_list.status_code == 200
    assert cand_list.json()["total"] == 1
    assert cand_list.json()["items"][0]["email"] == "m4_cand_private@example.com"

    detail = await client.get(
        f"/api/v1/recruiter/candidates/{cand.id}", headers=bearer(admin_token)
    )
    assert detail.status_code == 200
    assert detail.json()["interviews"][0]["score"] == 88

    pdf = await client.get(
        f"/api/v1/recruiter/candidates/{cand.id}/interviews/{iv.id}/report/pdf",
        headers=bearer(admin_token),
    )
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")

    # 2. Pure admin account is NOT treated as a candidate & did NOT receive recruiter role
    me = (await client.get("/api/v1/users/me", headers=bearer(admin_token))).json()
    assert me["roles"] == ["admin"]
    assert (
        await client.get(
            f"/api/v1/recruiter/candidates/{admin_only.id}", headers=bearer(admin_token)
        )
    ).status_code == 404

    # 3. Admin visiting Candidate Practice (/candidate/*) only accesses their OWN records
    own_ivs = (await client.get("/api/v1/candidate/interviews", headers=bearer(admin_token))).json()
    own_res = (await client.get("/api/v1/candidate/resumes", headers=bearer(admin_token))).json()
    assert own_ivs == []
    assert own_res == []
    assert (
        await client.get(f"/api/v1/candidate/interviews/{iv.id}", headers=bearer(admin_token))
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/candidate/resumes/{resume.id}", headers=bearer(admin_token))
    ).status_code == 404

    # 4. Candidate and suspended user cannot access recruiter oversight or admin endpoints
    cand_rec_res = await client.get("/api/v1/recruiter/candidates", headers=bearer(cand_token))
    assert cand_rec_res.status_code == 403
    cand_stats_res = await client.get("/api/v1/recruiter/stats", headers=bearer(cand_token))
    assert cand_stats_res.status_code == 403

    await set_status_sql(session, admin_only.id, "suspended")
    susp_rec_res = await client.get("/api/v1/recruiter/candidates", headers=bearer(admin_token))
    assert susp_rec_res.status_code == 401
    susp_admin_res = await client.get("/api/v1/admin/users", headers=bearer(admin_token))
    assert susp_admin_res.status_code == 401
