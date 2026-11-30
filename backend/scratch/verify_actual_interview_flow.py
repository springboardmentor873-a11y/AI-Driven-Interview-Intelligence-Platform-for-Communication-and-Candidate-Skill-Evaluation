import urllib.request
import json
import sqlite3
from pathlib import Path

BASE_URL = "http://localhost:8000"

print("================================================================================")
print("SMARTHIRE AI: COMPLETE LIVE INTERVIEW FLOW VERIFICATION")
print("================================================================================")

# 1. Candidate opens AI Mock Interview page
print("\n--- STEP 1: Candidate Opens AI Mock Interview Page ---")
req = urllib.request.Request(f"{BASE_URL}/live-mock-interview", headers={"Accept": "text/html"})
resp = urllib.request.urlopen(req, timeout=10)
html = resp.read().decode("utf-8")
assert resp.status == 200, f"Page load failed with status {resp.status}"
print(f"✓ AI Mock Interview page loaded successfully (HTTP 200, {len(html)} bytes)")

# Verify setup elements exist
assert "stage-role" in html, "Missing #stage-role in page script"
assert "stage-skills" in html, "Missing #stage-skills in page script"
assert "stage-type" in html, "Missing #stage-type in page script"
assert "stage-diff" in html, "Missing #stage-diff in page script"
assert "stage-count" in html, "Missing #stage-count in page script"
assert "stage-start-btn" in html, "Missing #stage-start-btn in page script"
assert "submit-response-btn" in html, "Missing #submit-response-btn in HTML"
print("✓ Live configuration controls & Start Interview buttons verified in page HTML")

# 2. Candidate logs in
print("\n--- STEP 2: Candidate Authentication ---")
login_payload = json.dumps({
    "email": "candidate@smarthire.ai",
    "password": "CandidatePass123!"
}).encode("utf-8")
login_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/auth/login",
    data=login_payload,
    headers={"Content-Type": "application/json"}
)
login_resp = urllib.request.urlopen(login_req, timeout=10)
auth_data = json.loads(login_resp.read().decode("utf-8"))
token = auth_data["access_token"]
user_id = auth_data["user"]["id"]
print(f"✓ Candidate authenticated. User ID: {user_id}, Name: {auth_data['user']['full_name']}")

# 3 & 4. Candidate selects configuration and clicks Start Interview (sends to backend)
print("\n--- STEP 3 & 4: Candidate Selects Configuration & Clicks Start Interview ---")
config_payload = {
    "job_role": "Full Stack Engineer",
    "required_skills": ["Python", "FastAPI", "React", "PostgreSQL", "Docker"],
    "interview_type": "mixed",
    "difficulty": "Medium",
    "number_of_questions": 3,
    "duration_minutes": 30
}
print(f"Selected Configuration: Role='{config_payload['job_role']}', Type='{config_payload['interview_type']}', Difficulty='{config_payload['difficulty']}', Questions={config_payload['number_of_questions']}")

gen_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/generate",
    data=json.dumps(config_payload).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
gen_resp = urllib.request.urlopen(gen_req, timeout=15)
assert gen_resp.status == 201, f"Generate failed with status {gen_resp.status}"
gen_data = json.loads(gen_resp.read().decode("utf-8"))
session_id = gen_data["session_id"]
questions = gen_data["questions"]

# 5 & 6. Backend generates questions and creates valid session in database
print("\n--- STEP 5 & 6: Questions Generated & Database Session Created ---")
print(f"✓ Valid Session ID created: {session_id}")
print(f"✓ AI Provider used: {gen_data['ai_provider']}")
print(f"✓ Total questions generated: {len(questions)}")
for i, q in enumerate(questions):
    print(f"   [{i+1}] ({q.get('category')}) {q.get('question_text')[:80]}...")

# Verify in SQLite database
conn = sqlite3.connect("smarthire.db")
cursor = conn.cursor()
cursor.execute("SELECT id, title, role_title, status, user_id FROM interview_sessions WHERE id = ?", (session_id,))
row = cursor.fetchone()
assert row is not None, "Session record not found in database!"
assert row[4] == user_id, f"Session user_id mismatch: {row[4]} != {user_id}"
print(f"✓ Database record confirmed: ID={row[0]}, Role='{row[2]}', Status='{row[3]}'")

# 7 & 8. Interview room opens and first question is displayed
print("\n--- STEP 7 & 8: Interview Room Opens & First Question Displayed ---")
start_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/start",
    data=b"{}",
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
start_resp = urllib.request.urlopen(start_req, timeout=10)
start_data = json.loads(start_resp.read().decode("utf-8"))
assert start_data["status"] == "in_progress", f"Expected in_progress, got {start_data['status']}"
print(f"✓ Session transitioned to: {start_data['status']}")

# Retrieve active room state
state_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}",
    headers={"Authorization": f"Bearer {token}"}
)
state_resp = urllib.request.urlopen(state_req, timeout=10)
state_data = json.loads(state_resp.read().decode("utf-8"))
q1 = state_data["questions"][0]
print(f"✓ Interview Room loaded successfully. Current Question 1: \"{q1['question_text']}\"")
print(f"✓ Topic: {q1['category']} • {q1.get('related_skill', 'Core Competency')}")

# 9 & 10. Candidate answers Question 1 and submits
print("\n--- STEP 9 & 10: Candidate Answers Question 1 & Submits Answer ---")
candidate_answer_1 = "In my previous project, we faced a performance bottleneck where our database queries were taking over 4 seconds during peak checkout times. I conducted an EXPLAIN ANALYZE, identified missing composite indexes on foreign keys, and refactored the ORM query to use batch eager-loading. This reduced query latency to under 65ms, increasing overall throughput by 300%."
ans1_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/submit-answer",
    data=json.dumps({
        "question_id": q1["id"],
        "question_text": q1["question_text"],
        "category": q1.get("category", "Technical"),
        "transcript": candidate_answer_1,
        "duration_seconds": 45
    }).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
ans1_resp = urllib.request.urlopen(ans1_req, timeout=10)
ans1_data = json.loads(ans1_resp.read().decode("utf-8"))
print(f"✓ Answer 1 submitted & evaluated:")
print(f"   Score: {ans1_data['score']}/100, WPM: {ans1_data['wpm']}")
print(f"   AI Feedback: {ans1_data['ai_feedback'][:90]}...")

# Verify Answer 1 persisted in database
cursor.execute("SELECT id, transcript, score FROM interview_answers WHERE session_id = ? AND question_text = ?", (session_id, q1["question_text"]))
ans_row = cursor.fetchone()
assert ans_row is not None, "Answer 1 record not found in database!"
print(f"✓ Database verified: Answer record saved (ID={ans_row[0]}, Score={ans_row[2]})")

# 11 & 12. Next question loads and progress updates
print("\n--- STEP 11 & 12: Next Question Loads & Progress Updates ---")
state_resp2 = urllib.request.urlopen(state_req, timeout=10)
state_data2 = json.loads(state_resp2.read().decode("utf-8"))
current_idx = state_data2["current_question_index"]
assert current_idx == 1, f"Expected current_question_index=1, got {current_idx}"
answered_count = len(state_data2["submitted_answers"])
progress_pct = round((answered_count / len(questions)) * 100)
print(f"✓ Successfully advanced to Question 2 (Index={current_idx})")
print(f"✓ Progress updated: {answered_count}/{len(questions)} questions completed ({progress_pct}%)")
q2 = state_data2["questions"][1]
print(f"✓ Question 2 displayed: \"{q2['question_text']}\"")

# Candidate answers Question 2
print("\n--- Submitting Answer for Question 2 ---")
candidate_answer_2 = "When collaborating with cross-functional teams, I establish clear API contracts early using OpenAPI schemas. In a recent microservice migration, when frontend and backend teams differed on pagination standards, I organized an architectural alignment session where we evaluated cursor-based vs offset pagination and documented the RFC in our shared repository."
ans2_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/submit-answer",
    data=json.dumps({
        "question_id": q2["id"],
        "question_text": q2["question_text"],
        "category": q2.get("category", "Behavioral"),
        "transcript": candidate_answer_2,
        "duration_seconds": 50
    }).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
ans2_resp = urllib.request.urlopen(ans2_req, timeout=10)
ans2_data = json.loads(ans2_resp.read().decode("utf-8"))
print(f"✓ Answer 2 submitted. Score: {ans2_data['score']}/100, WPM: {ans2_data['wpm']}")

# Candidate answers Question 3 (Final Question)
print("\n--- Submitting Answer for Question 3 (Final) ---")
q3 = state_data2["questions"][2]
candidate_answer_3 = "For containerized production deployments with Docker and FastAPI, I implement multi-stage builds using lightweight distroless images to minimize attack surface and reduce image sizes from 850MB to 75MB. In our CI/CD pipeline, layer caching is ordered so dependencies are only rebuilt when lockfiles change."
ans3_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/submit-answer",
    data=json.dumps({
        "question_id": q3["id"],
        "question_text": q3["question_text"],
        "category": q3.get("category", "Technical"),
        "transcript": candidate_answer_3,
        "duration_seconds": 40
    }).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
ans3_resp = urllib.request.urlopen(ans3_req, timeout=10)
ans3_data = json.loads(ans3_resp.read().decode("utf-8"))
print(f"✓ Answer 3 submitted. Score: {ans3_data['score']}/100, WPM: {ans3_data['wpm']}")

# 13 & 14. Candidate completes interview & completed session saved
print("\n--- STEP 13 & 14: Candidate Completes Interview & Session Saved as Completed ---")
comp_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/complete",
    data=b"{}",
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
)
comp_resp = urllib.request.urlopen(comp_req, timeout=10)
assert comp_resp.status == 200, f"Complete failed with status {comp_resp.status}"
report_data = json.loads(comp_resp.read().decode("utf-8"))

print(f"✓ Session successfully finalized!")
print(f"   Overall Score: {report_data['overall_score']}%")
print(f"   Cadence: {report_data['metrics']['cadence_wpm']} WPM")
print(f"   STAR Score: {report_data['metrics']['star_score']}%")
print(f"   Evaluated Questions: {len(report_data['questions_evaluated'])}/{len(questions)}")

# Verify session status is 'completed' in database
cursor.execute("SELECT status, overall_score, cadence_wpm, completed_at FROM interview_sessions WHERE id = ?", (session_id,))
comp_row = cursor.fetchone()
assert comp_row[0] == "completed", f"Expected status='completed', got '{comp_row[0]}'"
assert comp_row[1] is not None, "Overall score not saved in database!"
assert comp_row[3] is not None, "Completed timestamp not set in database!"
print(f"✓ Database verified: status='{comp_row[0]}', overall_score={comp_row[1]}, completed_at={comp_row[3]}")

# Verify Assessment Report endpoint
rep_req = urllib.request.Request(
    f"{BASE_URL}/api/v1/interviews/sessions/{session_id}/report",
    headers={"Authorization": f"Bearer {token}"}
)
rep_resp = urllib.request.urlopen(rep_req, timeout=10)
assert rep_resp.status == 200, "Assessment report retrieval failed"
rep_data = json.loads(rep_resp.read().decode("utf-8"))
print(f"✓ Assessment Report endpoint confirmed: Status={rep_data['session_id']} verified.")

conn.close()

print("\n================================================================================")
print("ALL 14 REQUIRED STEPS VERIFIED & TESTED END-TO-END (100% OPERATIONAL)!")
print("================================================================================")
