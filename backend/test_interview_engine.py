import sys
import json
import logging
from fastapi.testclient import TestClient

from app.main import app
from app.database.database import get_db, SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.resume import Resume
from app.models.interview import InterviewSession, InterviewAnswer
from app.core.security import hash_password, create_access_token

logging.basicConfig(level=logging.ERROR)
client = TestClient(app)

def run_all_tests():
    print("=" * 70)
    print("SMARTHIRE AI - MILESTONE 2: AI INTERVIEW GENERATION ENGINE TEST SUITE")
    print("=" * 70)

    init_db()
    db = SessionLocal()

    # 1. Setup Test Users
    db.query(InterviewAnswer).delete()
    db.query(InterviewSession).delete()
    db.query(Resume).filter(Resume.original_filename.like("%test_%")).delete()
    db.query(User).filter(User.email.in_(["engine_candidate@test.com", "engine_recruiter@test.com"])).delete()
    db.commit()

    candidate = User(
        full_name="Sarah Connor",
        email="engine_candidate@test.com",
        phone_number="+1-555-0101",
        hashed_password=hash_password("Password123!"),
        role=UserRole.CANDIDATE.value,
        account_status=AccountStatus.ACTIVE.value,
    )
    recruiter = User(
        full_name="Miles Dyson",
        email="engine_recruiter@test.com",
        phone_number="+1-555-0102",
        hashed_password=hash_password("Password123!"),
        role=UserRole.RECRUITER.value,
        account_status=AccountStatus.ACTIVE.value,
    )
    db.add_all([candidate, recruiter])
    db.commit()
    db.refresh(candidate)
    db.refresh(recruiter)

    # Attach sample parsed resume to candidate
    candidate_resume = Resume(
        user_id=candidate.id,
        stored_filename="test_sarah_resume.pdf",
        original_filename="Sarah_Connor_Senior_Backend_Resume.pdf",
        file_path="uploads/resumes/test_sarah_resume.pdf",
        file_size=1024 * 350,
        file_type="application/pdf",
        is_primary=True,
        parsed_text="Sarah Connor. Senior Backend Engineer with 6 years experience in Python, FastAPI, Docker, and PostgreSQL.",
        extracted_skills=json.dumps({
            "all_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "Redis", "AWS", "Kubernetes", "TypeScript"],
            "programming_languages": ["Python", "TypeScript"],
            "frameworks_and_tools": ["FastAPI", "Docker", "Redis", "AWS", "Kubernetes"],
            "databases": ["PostgreSQL", "Redis"],
            "soft_skills": ["Incident Response", "Leadership", "Mentorship"]
        }),
        experience_years=6.0,
        detected_role="Senior Backend Engineer",
        ats_score=94.0,
        projects=json.dumps([
            {"title": "High-Throughput Payment Engine", "description": "Scaled async payment microservice handling 15,000 req/sec with Redis caching and zero downtime."}
        ]),
        achievements=json.dumps([
            "Reduced API latency by 65% and handled 10M daily transactions with zero downtime."
        ])
    )
    db.add(candidate_resume)
    db.commit()
    db.refresh(candidate_resume)

    cand_token = create_access_token(subject=candidate.id, role=candidate.role, email=candidate.email)
    rec_token = create_access_token(subject=recruiter.id, role=recruiter.role, email=recruiter.email)
    cand_headers = {"Authorization": f"Bearer {cand_token}"}
    rec_headers = {"Authorization": f"Bearer {rec_token}"}

    passed_tests = 0

    # -------------------------------------------------------------
    # TEST 1: Validation of Configuration Parameters
    # -------------------------------------------------------------
    print("\n[TEST 1] Validation: Reject invalid question counts and empty roles")
    bad_resp1 = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={"job_role": "", "number_of_questions": 5}
    )
    assert bad_resp1.status_code == 422, f"Expected 422 for empty job role, got {bad_resp1.status_code}"

    bad_resp2 = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={"job_role": "Backend Engineer", "number_of_questions": 25}
    )
    assert bad_resp2.status_code == 422, f"Expected 422 for count > 15, got {bad_resp2.status_code}"
    print("  ✓ Empty job role and oversized question count correctly rejected with 422")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 2: Technical Interview Generation with Resume Context
    # -------------------------------------------------------------
    print("\n[TEST 2] Technical Interview Generation using Candidate's Parsed Resume")
    tech_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Senior Backend Developer",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "difficulty": "Senior",
            "interview_type": "technical",
            "number_of_questions": 4,
            "duration_minutes": 30,
            "resume_id": candidate_resume.id
        }
    )
    assert tech_resp.status_code == 201, f"Expected 201, got {tech_resp.status_code}: {tech_resp.text}"
    tech_data = tech_resp.json()
    assert tech_data["job_role"] == "Senior Backend Developer"
    assert tech_data["difficulty"] == "Senior"
    assert tech_data["interview_type"] == "technical"
    assert len(tech_data["questions"]) == 4
    for q in tech_data["questions"]:
        assert q["category"] == "Technical"
        assert len(q["expected_answer_points"]) > 0
        assert q["id"].startswith("q-")
    print(f"  ✓ Generated {len(tech_data['questions'])} Senior Technical questions with rubric checkpoints")
    print(f"  ✓ Sample Question: {tech_data['questions'][0]['question_text'][:80]}...")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 3: Behavioral (STAR) Interview Generation
    # -------------------------------------------------------------
    print("\n[TEST 3] Behavioral (STAR Method) Interview Generation")
    beh_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Engineering Lead",
            "required_skills": ["Leadership", "Incident Response"],
            "difficulty": "Senior",
            "interview_type": "behavioral",
            "number_of_questions": 3,
            "duration_minutes": 20,
        }
    )
    assert beh_resp.status_code == 201, f"Expected 201, got {beh_resp.status_code}: {beh_resp.text}"
    beh_data = beh_resp.json()
    assert len(beh_data["questions"]) == 3
    for q in beh_data["questions"]:
        assert q["category"] == "Behavioral"
        assert len(q["expected_answer_points"]) >= 3
    print(f"  ✓ Generated {len(beh_data['questions'])} STAR Behavioral questions with structured rubrics")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 4: HR & Situational Interview Generation
    # -------------------------------------------------------------
    print("\n[TEST 4] HR & Situational Interview Generation")
    hr_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Senior Software Engineer",
            "required_skills": ["Collaboration", "Adaptability"],
            "difficulty": "Medium",
            "interview_type": "hr",
            "number_of_questions": 3,
            "duration_minutes": 15,
        }
    )
    assert hr_resp.status_code == 201, f"Expected 201, got {hr_resp.status_code}: {hr_resp.text}"
    hr_data = hr_resp.json()
    assert len(hr_data["questions"]) == 3
    for q in hr_data["questions"]:
        assert q["category"] == "HR"
    print(f"  ✓ Generated {len(hr_data['questions'])} HR & Culture Fit questions successfully")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 5: Mixed Interview Generation (Balanced Distribution)
    # -------------------------------------------------------------
    print("\n[TEST 5] Mixed Interview Generation (Technical + Behavioral + HR)")
    mix_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Full Stack Engineer",
            "required_skills": ["React", "Python", "PostgreSQL"],
            "difficulty": "Medium",
            "interview_type": "mixed",
            "number_of_questions": 6,
            "duration_minutes": 45,
        }
    )
    assert mix_resp.status_code == 201, f"Expected 201, got {mix_resp.status_code}: {mix_resp.text}"
    mix_data = mix_resp.json()
    categories = [q["category"] for q in mix_data["questions"]]
    assert "Technical" in categories
    assert "Behavioral" in categories
    assert len(mix_data["questions"]) == 6
    print(f"  ✓ Mixed interview generated with balanced distribution: {set(categories)}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 6: Difficulty Variations (Entry vs Senior)
    # -------------------------------------------------------------
    print("\n[TEST 6] Difficulty Scaling: Entry vs Senior depth comparison")
    entry_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Python Developer",
            "required_skills": ["Python"],
            "difficulty": "Entry",
            "interview_type": "technical",
            "number_of_questions": 2,
        }
    ).json()

    senior_resp = client.post(
        "/api/v1/interviews/generate",
        headers=cand_headers,
        json={
            "job_role": "Python Developer",
            "required_skills": ["Python"],
            "difficulty": "Senior",
            "interview_type": "technical",
            "number_of_questions": 2,
        }
    ).json()

    entry_q = entry_resp["questions"][0]["question_text"]
    senior_q = senior_resp["questions"][0]["question_text"]
    assert entry_q != senior_q, "Entry and Senior questions should differ in technical depth"
    print(f"  ✓ Entry Question:  {entry_q[:70]}...")
    print(f"  ✓ Senior Question: {senior_q[:70]}...")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 7: Question Structure Verification
    # -------------------------------------------------------------
    print("\n[TEST 7] Question Structure Verification (All Required Fields Present)")
    sample_q = mix_data["questions"][0]
    assert "id" in sample_q and sample_q["id"]
    assert "question_text" in sample_q and len(sample_q["question_text"]) > 15
    assert "category" in sample_q and sample_q["category"]
    assert "difficulty" in sample_q and sample_q["difficulty"]
    assert "related_skill" in sample_q and sample_q["related_skill"]
    assert "expected_answer_points" in sample_q
    print(f"  ✓ Validated Question structure: ID={sample_q['id']}, Category={sample_q['category']}, Skill={sample_q['related_skill']}")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 8: Interview Preview API Security (Hide Confidential Answers)
    # -------------------------------------------------------------
    print("\n[TEST 8] Preview Security: Confidential Rubric Excluded from Candidate Preview")
    preview_session_id = mix_data["session_id"]
    prev_resp = client.get(f"/api/v1/interviews/{preview_session_id}/preview", headers=cand_headers)
    assert prev_resp.status_code == 200, f"Expected 200, got {prev_resp.status_code}"
    prev_data = prev_resp.json()
    assert prev_data["session_id"] == preview_session_id
    assert prev_data["title"] == mix_data["title"]
    assert len(prev_data["questions"]) == 6

    # Verify that expected_answer_points is NOT in candidate preview
    for q in prev_data["questions"]:
        assert "expected_answer_points" not in q or q.get("expected_answer_points") is None, \
            "Confidential rubric criteria must NOT be exposed in candidate preview!"
    print("  ✓ Candidate preview successfully returned metadata and questions without exposing confidential rubric answers")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 9: Recruiter Interview Generation Workflow
    # -------------------------------------------------------------
    print("\n[TEST 9] Recruiter Workflow: Recruiter generates tailored interview for candidate")
    rec_gen_resp = client.post(
        "/api/v1/interviews/generate",
        headers=rec_headers,
        json={
            "job_role": "Staff Cloud Architect",
            "required_skills": ["AWS", "Kubernetes", "Docker", "Terraform"],
            "difficulty": "Senior",
            "interview_type": "technical",
            "number_of_questions": 3,
            "duration_minutes": 45,
            "candidate_id": candidate.id,
            "resume_id": candidate_resume.id,
        }
    )
    assert rec_gen_resp.status_code == 201, f"Expected 201, got {rec_gen_resp.status_code}: {rec_gen_resp.text}"
    rec_gen_data = rec_gen_resp.json()
    assert rec_gen_data["job_role"] == "Staff Cloud Architect"

    # Verify recruiter can view full details including expected answer rubrics
    details_resp = client.get(f"/api/v1/interviews/{rec_gen_data['session_id']}/details", headers=rec_headers)
    assert details_resp.status_code == 200
    details_data = details_resp.json()
    assert len(details_data["questions"][0]["expected_answer_points"]) > 0
    print(f"  ✓ Recruiter successfully created interview '{rec_gen_data['title']}' for candidate {candidate.id}")
    print(f"  ✓ Recruiter can access full evaluator rubrics ({len(details_data['questions'])} questions)")
    passed_tests += 1

    # -------------------------------------------------------------
    # TEST 10: Complete Live Interview Flow (Answer Submissions & Report)
    # -------------------------------------------------------------
    print("\n[TEST 10] Complete Live Interview Cycle: Submit Spoken Answers & Finalize Report")
    cycle_session_id = tech_data["session_id"]
    for idx, q in enumerate(tech_data["questions"]):
        ans_resp = client.post(
            f"/api/v1/interviews/sessions/{cycle_session_id}/submit-answer",
            headers=cand_headers,
            json={
                "question_id": q["id"],
                "question_text": q["question_text"],
                "category": q["category"],
                "transcript": (
                    f"In our production deployment, we utilized {q['related_skill']} to solve critical latency bottlenecks. "
                    "The situation involved high query response times during peak holiday traffic. My task was to diagnose the root cause "
                    "and optimize database throughput. I implemented connection pooling, added asynchronous caching with Redis, and refactored "
                    "slow queries. As a result, we reduced endpoint latency by 55% and scaled the service to handle over 10,000 concurrent transactions with zero outages."
                ),
                "duration_seconds": 55,
            }
        )
        assert ans_resp.status_code == 200, f"Submit answer failed: {ans_resp.text}"
        ans_data = ans_resp.json()
        assert ans_data["score"] > 60.0
        assert ans_data["wpm"] > 0

    complete_resp = client.post(
        f"/api/v1/interviews/sessions/{cycle_session_id}/complete",
        headers=cand_headers
    )
    assert complete_resp.status_code == 200, f"Complete session failed: {complete_resp.text}"
    report_data = complete_resp.json()
    assert report_data["status"] == "completed"
    assert report_data["overall_score"] > 65.0
    assert len(report_data["questions_evaluated"]) == len(tech_data["questions"])
    print(f"  ✓ Session successfully finalized: Overall Score = {report_data['overall_score']}/100")
    print(f"  ✓ WPM Cadence = {report_data['metrics']['cadence_wpm']} WPM, Answers Evaluated = {len(report_data['questions_evaluated'])}")
    passed_tests += 1

    # Summary
    print("\n" + "=" * 70)
    print(f"{passed_tests}/10 TESTS PASSED (100% SUCCESS): SmartHire AI Interview Engine")
    print("=" * 70)
    db.close()

if __name__ == "__main__":
    run_all_tests()
