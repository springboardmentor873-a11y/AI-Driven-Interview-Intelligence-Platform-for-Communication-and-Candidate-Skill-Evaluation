import os
import sys
import json

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.interview import InterviewSession, InterviewAnswer, QuestionAnswerEvaluation


def main():
    init_db()
    c = TestClient(app)
    db = SessionLocal()
    session_id = None
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        login = c.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        check("Candidate login succeeds", login.status_code == 200)
        user_id = login.json()["user"]["id"]
        h = {"Authorization": f"Bearer {login.json()['access_token']}"}

        questions = [
            {
                "id": "q-py-1",
                "question_text": "Explain the difference between a list and a tuple in Python, and how memory allocation differs between them.",
                "category": "Technical",
                "difficulty": "Beginner",
                "related_skill": "Python",
                "expected_answer_points": [
                    "Lists are mutable while tuples are immutable.",
                    "Tuples use less memory and have faster iteration/creation.",
                    "Tuples can be used as dictionary keys because they are hashable.",
                ],
            },
            {
                "id": "q-fa-2",
                "question_text": "How does FastAPI use Pydantic and dependency injection to validate requests and manage database sessions?",
                "category": "Technical",
                "difficulty": "Intermediate",
                "related_skill": "FastAPI",
                "expected_answer_points": [
                    "Uses Pydantic type hints for request validation and OpenAPI docs.",
                    "Uses Depends with generator yield/finally to close DB sessions cleanly.",
                ],
            },
            {
                "id": "q-re-3",
                "question_text": "What are the rules of React Hooks, and why should hooks not be called conditionally?",
                "category": "Technical",
                "difficulty": "Beginner",
                "related_skill": "React",
                "expected_answer_points": [
                    "Call hooks only at the top level of React function components.",
                    "Hook call order must stay consistent across renders.",
                ],
            },
            {
                "id": "q-pg-4",
                "question_text": "What is the purpose of an index in PostgreSQL, and what are the trade-offs of adding too many indexes?",
                "category": "Technical",
                "difficulty": "Intermediate",
                "related_skill": "PostgreSQL",
                "expected_answer_points": [
                    "Indexes speed up read queries (B-Tree, GIN).",
                    "Too many indexes slow down INSERT/UPDATE/DELETE and consume storage.",
                ],
            },
        ]

        sess = InterviewSession(
            user_id=user_id,
            title="Question-Wise Eval Test",
            role_title="Full Stack Engineer",
            interview_type="Technical",
            difficulty="Intermediate",
            status="completed",
            generated_questions=json.dumps(questions),
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
        session_id = sess.id

        # Q1: Strong correct answer
        db.add(InterviewAnswer(
            session_id=session_id,
            question_text=questions[0]["question_text"],
            category="Technical",
            transcript=(
                "In Python, lists are mutable sequences so you can append or modify elements in place, "
                "whereas tuples are immutable. Because tuples are fixed in size, Python allocates a smaller "
                "memory block and avoids over-allocation, making iteration and creation faster. Therefore, "
                "tuples can also be used as dictionary keys when they contain hashable items. First, use a "
                "list for dynamic collections; second, choose a tuple for constant records."
            ),
        ))
        # Q2: Partial / brief answer
        db.add(InterviewAnswer(
            session_id=session_id,
            question_text=questions[1]["question_text"],
            category="Technical",
            transcript="FastAPI uses Pydantic models for validating incoming JSON requests automatically.",
        ))
        # Q3: Incorrect answer containing a real technical misconception
        db.add(InterviewAnswer(
            session_id=session_id,
            question_text=questions[2]["question_text"],
            category="Technical",
            transcript="You can call React hooks inside a loop or if condition so components skip unnecessary updates.",
        ))
        # Q4: Intentionally left UNANSWERED
        db.commit()

        ev_res = c.post(f"/api/v1/interviews/sessions/{session_id}/evaluate-answers", headers=h)
        check("POST /evaluate-answers succeeds (200)", ev_res.status_code == 200, ev_res.text)
        body = ev_res.json()
        evals = body["evaluations"]

        check("All 4 questions evaluated", len(evals) == 4, f"got {len(evals)}")
        check("Provider notice returned honestly when no LLM key configured", body["external_ai_configured"] is False and bool(body["ai_provider_notice"]), str(body.get("ai_provider_notice")))

        e1, e2, e3, e4 = evals[0], evals[1], evals[2], evals[3]
        required_criteria = {
            "technical_correctness", "answer_relevance", "conceptual_understanding",
            "completeness", "explanation_quality", "problem_solving",
        }
        check("All 6 criteria scores present", all(set(e["criteria_scores"].keys()) == required_criteria for e in evals))
        check("Q1 (Strong answer) scored higher than Q2 (Partial)", e1["score_out_of_10"] > e2["score_out_of_10"], f"Q1={e1['score_out_of_10']} Q2={e2['score_out_of_10']}")
        check("Q1 status is Correct", e1["evaluation_status"] == "Correct", f"status={e1['evaluation_status']} score={e1['score_out_of_10']}")
        check("Q2 missing Depends/DB session concept noted", len(e2["what_was_missing"]) >= 1, str(e2["what_was_missing"]))
        check("Q3 misconception detected in technical_mistakes", len(e3["technical_mistakes"]) >= 1, str(e3["technical_mistakes"]))
        check("Q3 is NOT marked Correct", e3["evaluation_status"] in ("Incorrect", "Partially Correct"), f"status={e3['evaluation_status']} score={e3['score_out_of_10']}")
        check("Q4 Unanswered status and 0.0 score (never assumed correct)", e4["evaluation_status"] == "Unanswered" and e4["score_out_of_10"] == 0.0 and e4["candidate_answer"] == "", str(e4))
        check("Different feedback per question (not identical)", e1["what_went_well"] != e2["what_went_well"] and e3["improvement_suggestions"] != e4["improvement_suggestions"])

        # Verify DB persistence via GET endpoint
        get_res = c.get(f"/api/v1/interviews/sessions/{session_id}/question-evaluations", headers=h)
        check("GET /question-evaluations persists all 4 rows", get_res.status_code == 200 and len(get_res.json()["evaluations"]) == 4, get_res.text)

        print("\nEvaluation Summary:")
        for e in evals:
            print(f"  Q{e['question_index']+1} [{e['related_skill']}] -> {e['evaluation_status']} ({e['score_out_of_10']}/10) | mistakes={len(e['technical_mistakes'])} | source={e['evaluation_source']}")

    finally:
        if session_id:
            db.query(QuestionAnswerEvaluation).filter(QuestionAnswerEvaluation.session_id == session_id).delete(synchronize_session=False)
            db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session_id).delete(synchronize_session=False)
            db.query(InterviewSession).filter(InterviewSession.id == session_id).delete(synchronize_session=False)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
