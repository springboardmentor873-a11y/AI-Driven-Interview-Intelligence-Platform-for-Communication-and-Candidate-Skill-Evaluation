
import re
import time
import json
import os

from collections import Counter
from typing import Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from google import genai
from groq import Groq
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Resume, ResumeSkill, InterviewSession


load_dotenv()

router = APIRouter(
    prefix="/api/interview-ai",
    tags=["AI Interview"]
)


# =====================================================
# COMMON AI HELPERS
# =====================================================

def generate_groq_response(
    prompt: str,
    api_key: str,
    system_message: str
):
    groq_client = Groq(api_key=api_key)

    completion = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
        max_completion_tokens=4096
    )

    response_text = completion.choices[0].message.content

    if not response_text:
        raise ValueError("Groq returned an empty response")

    return response_text


def get_rating(score: float) -> str:
    if score >= 90:
        return "Excellent"
    elif score >= 75:
        return "Good"
    elif score >= 60:
        return "Average"
    elif score >= 40:
        return "Needs Improvement"
    return "Poor"


def validate_score(value, field_name):
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not 0 <= value <= 100
    ):
        raise ValueError(f"Invalid score: {field_name}")

    return round(float(value), 2)


def clean_text_list(value, limit=5):
    if not isinstance(value, list):
        return []

    return [
        str(item).strip()
        for item in value[:limit]
        if item is not None and str(item).strip()
    ]


# =====================================================
# INTERVIEW QUESTION GENERATION
# =====================================================

class GenerateQuestionsRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_count: int = Field(default=10, ge=1, le=20)
    question_type: Literal[
        "technical", "behavioral", "mixed"
    ] = "mixed"


def validate_generated_questions(data, requested_count):
    if not isinstance(data, dict):
        raise ValueError("Invalid response format")

    questions = data.get("questions")

    if not isinstance(questions, list):
        raise ValueError("Questions must be a list")

    if len(questions) != requested_count:
        raise ValueError(
            f"Expected {requested_count} questions, "
            f"but received {len(questions)}"
        )

    validated_questions = []

    for index, item in enumerate(questions, start=1):
        if not isinstance(item, dict):
            raise ValueError("Invalid question item")

        question = item.get("question")
        category = item.get("category")
        skill = item.get("skill", category)
        expected_points = item.get("expected_answer_points")

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question text is missing")

        if not isinstance(category, str) or not category.strip():
            raise ValueError("Question category is missing")

        if not isinstance(skill, str) or not skill.strip():
            skill = category

        if not isinstance(expected_points, list):
            raise ValueError("Expected answer points must be a list")

        expected_points = [
            point.strip()
            for point in expected_points
            if isinstance(point, str) and point.strip()
        ]

        if not expected_points:
            raise ValueError("Expected answer points cannot be empty")

        difficulty = str(item.get("difficulty", "medium")).lower()

        if difficulty not in ["easy", "medium", "hard"]:
            difficulty = "medium"

        validated_questions.append({
            "question_number": index,
            "question": question.strip(),
            "category": category.strip(),
            "skill": skill.strip(),
            "difficulty": difficulty,
            "expected_answer_points": expected_points
        })

    return validated_questions


def generate_questions_with_groq(prompt: str, api_key: str):
    return generate_groq_response(
        prompt=prompt,
        api_key=api_key,
        system_message=(
            "You are an experienced technical interviewer. "
            "Generate relevant interview questions based only "
            "on candidate information. Include a specific skill "
            "for every question. Return valid JSON and follow "
            "the exact requested question count."
        )
    )


@router.post("/generate-questions")
def generate_interview_questions(
    request: GenerateQuestionsRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can generate interview questions"
        )

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    groq_api_key = os.getenv("GROQ_API_KEY")

    if not gemini_api_key and not groq_api_key:
        raise HTTPException(
            status_code=500,
            detail="No AI provider API key is configured"
        )

    resume = db.query(Resume).filter(
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Please upload your resume first"
        )

    resume_skills = db.query(ResumeSkill).filter(
        ResumeSkill.resume_id == resume.id,
        ResumeSkill.user_id == current_user.id
    ).first()

    if not resume_skills:
        raise HTTPException(
            status_code=404,
            detail="Please extract your resume skills first"
        )

    skills_data = resume_skills.skills

    if not isinstance(skills_data, dict):
        raise HTTPException(
            status_code=422,
            detail="Invalid resume skills data"
        )

    available_skills = {
        category: skills
        for category, skills in skills_data.items()
        if isinstance(skills, list) and skills
    }

    if not available_skills:
        raise HTTPException(
            status_code=422,
            detail="No skills found in your resume"
        )

    previous_sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.candidate_id == current_user.id,
            InterviewSession.status == "completed"
        )
        .order_by(InterviewSession.created_at.desc())
        .limit(5)
        .all()
    )

    previous_questions = []

    for session in previous_sessions:
        if isinstance(session.questions, list):
            for item in session.questions:
                if isinstance(item, dict):
                    question = item.get("question")

                    if isinstance(question, str) and question.strip():
                        previous_questions.append(question.strip())

    prompt = f"""
You are an experienced technical interviewer.

Generate personalized interview questions using ONLY
the candidate skills provided below.

CANDIDATE SKILLS:
{json.dumps(available_skills, indent=2)}

PREVIOUSLY ASKED QUESTIONS:
{json.dumps(previous_questions, indent=2)}

Difficulty: {request.difficulty}
Number of questions: {request.question_count}
Question type: {request.question_type}

INSTRUCTIONS:
1. Generate exactly {request.question_count} questions.
2. Questions must match candidate skills.
3. Do not assume unsupported experience.
4. Avoid duplicate questions.
5. Do not repeat previously asked questions.
6. Explore practical scenarios.
7. Use clear interview language.
8. Technical questions should test concepts and problem-solving.
9. Behavioral questions should use realistic workplace situations.
10. Keep the requested difficulty.
11. Provide 2-5 expected answer points per question.
12. Do not provide complete answers.
13. Assign one specific resume skill to every question.
14. Keep skill names consistent.

Return ONLY valid JSON:

{{
    "questions": [
        {{
            "question": "Question text",
            "category": "OOP",
            "skill": "Java",
            "difficulty": "{request.difficulty}",
            "expected_answer_points": [
                "Expected point 1",
                "Expected point 2"
            ]
        }}
    ]
}}
"""

    questions = None
    provider_used = None
    last_error = None

    # Gemini primary provider
    if gemini_api_key:
        try:
            client = genai.Client(api_key=gemini_api_key)

            for attempt in range(2):
                try:
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt,
                        config={
                            "temperature": 0.7,
                            "response_mime_type": "application/json"
                        }
                    )

                    if not response or not response.text:
                        raise ValueError("Empty Gemini response")

                    generated_data = json.loads(response.text)

                    questions = validate_generated_questions(
                        generated_data,
                        request.question_count
                    )

                    provider_used = "Gemini (gemini-3.5-flash-lite)"
                    break

                except Exception as error:
                    last_error = error
                    print(
                        f"Gemini question generation attempt "
                        f"{attempt + 1} failed:",
                        repr(error)
                    )

                    if attempt == 0:
                        time.sleep(1)

        except Exception as error:
            last_error = error
            print("Gemini initialization failed:", repr(error))

    # Groq fallback
    if questions is None and groq_api_key:
        try:
            groq_response = generate_questions_with_groq(
                prompt,
                groq_api_key
            )

            generated_data = json.loads(groq_response)
            groq_questions = generated_data.get("questions")

            if not isinstance(groq_questions, list):
                raise ValueError("Invalid Groq questions response")

            groq_questions = groq_questions[:request.question_count]

            missing_count = (
                request.question_count - len(groq_questions)
            )

            if missing_count > 0:
                additional_prompt = f"""
Generate exactly {missing_count} additional interview questions.

Difficulty: {request.difficulty}
Interview type: {request.question_type}

Candidate skills:
{json.dumps(available_skills, indent=2)}

Already generated questions. Do not repeat:
{json.dumps(groq_questions, indent=2)}

Previously asked questions. Do not repeat:
{json.dumps(previous_questions, indent=2)}

Return ONLY valid JSON with a questions array.
Every question must contain question, category, skill,
difficulty and 2-5 expected_answer_points.
"""

                additional_response = generate_questions_with_groq(
                    additional_prompt,
                    groq_api_key
                )

                additional_data = json.loads(additional_response)
                additional_questions = additional_data.get("questions")

                if not isinstance(additional_questions, list):
                    raise ValueError("Invalid additional questions")

                groq_questions.extend(
                    additional_questions[:missing_count]
                )

            questions = validate_generated_questions(
                {"questions": groq_questions},
                request.question_count
            )

            provider_used = "Groq (openai/gpt-oss-20b)"

        except Exception as error:
            last_error = error
            questions = None
            print("Groq question generation failed:", repr(error))

    if questions is None:
        print("All question generation providers failed:", repr(last_error))

        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to generate interview questions. "
                "Both AI providers are unavailable or returned invalid data."
            )
        )

    return {
        "message": "Interview questions generated successfully",
        "candidate_id": current_user.id,
        "resume_id": resume.id,
        "difficulty": request.difficulty,
        "question_type": request.question_type,
        "total_questions": len(questions),
        "ai_provider": provider_used,
        "questions": questions
    }


# =====================================================
# ANSWER EVALUATION SCHEMAS
# =====================================================

class InterviewAnswerItem(BaseModel):
    question_number: int = Field(ge=1)
    question: str = Field(min_length=5, max_length=2000)
    category: str = Field(min_length=1, max_length=100)

    skill: str = Field(
        default="General",
        min_length=1,
        max_length=100
    )

    difficulty: Literal["easy", "medium", "hard"]

    expected_answer_points: list[str] = Field(
        min_length=1,
        max_length=10
    )

    answer: str = Field(default="", max_length=10000)


class EvaluateAnswersRequest(BaseModel):
    session_id: int

    questions: list[InterviewAnswerItem] = Field(
        min_length=1,
        max_length=20
    )

    force_refresh: bool = False


# =====================================================
# EVALUATION VALIDATION
# =====================================================

def validate_evaluation_response(data, requested_questions):
    if not isinstance(data, dict):
        raise ValueError("Invalid evaluation response")

    category_scores = data.get("category_scores")
    evaluations = data.get("question_evaluations")

    if not isinstance(category_scores, dict):
        raise ValueError("Category scores are missing")

    if not isinstance(evaluations, list):
        raise ValueError("Question evaluations are missing")

    expected_by_number = {
        item["question_number"]: item
        for item in requested_questions
    }

    evaluation_by_number = {}

    for item in evaluations:
        if not isinstance(item, dict):
            raise ValueError("Invalid question evaluation")

        question_number = item.get("question_number")

        if (
            not isinstance(question_number, int)
            or isinstance(question_number, bool)
        ):
            raise ValueError("Invalid question number")

        if question_number not in expected_by_number:
            raise ValueError(
                f"Unexpected question number: {question_number}"
            )

        if question_number in evaluation_by_number:
            raise ValueError(
                f"Duplicate evaluation for question {question_number}"
            )

        evaluation_by_number[question_number] = item

    if set(evaluation_by_number) != set(expected_by_number):
        raise ValueError(
            "AI response does not contain exactly one evaluation "
            "for every answered question"
        )

    validated_scores = {
        "communication": validate_score(
            category_scores.get("communication"),
            "communication"
        ),
        "technical_relevance": validate_score(
            category_scores.get("technical_relevance"),
            "technical_relevance"
        ),
        "professionalism": validate_score(
            category_scores.get("professionalism"),
            "professionalism"
        )
    }

    validated_evaluations = []

    for question_number in sorted(expected_by_number):
        original_question = expected_by_number[question_number]
        item = evaluation_by_number[question_number]

        score = validate_score(
            item.get("score"),
            "question score"
        )

        validated_evaluations.append({
            "question_number": question_number,
            "skill": original_question["skill"],
            "score": score,
            "verdict": get_rating(score),
            "strengths": clean_text_list(
                item.get("strengths", []),
                3
            ),
            "missing_points": clean_text_list(
                item.get("missing_points", []),
                3
            ),
            "feedback": str(item.get("feedback", "")),
            "improved_answer": str(item.get("improved_answer", ""))
        })

    overall_score = round(
        (
            validated_scores["communication"] * 30
            + validated_scores["technical_relevance"] * 30
            + validated_scores["professionalism"] * 15
        ) / 75,
        2
    )

    return {
        "overall_score": overall_score,
        "rating": get_rating(overall_score),
        "category_scores": {
            **validated_scores,
            "confidence": None
        },
        "question_evaluations": validated_evaluations,
        "overall_strengths": clean_text_list(
            data.get("overall_strengths", [])
        ),
        "areas_to_improve": clean_text_list(
            data.get("areas_to_improve", [])
        ),
        "recommendations": clean_text_list(
            data.get("recommendations", [])
        )
    }


# =====================================================
# SKILL-WISE SCORING
# =====================================================

def calculate_skill_wise_scores(all_questions, question_evaluations):
    evaluation_map = {
        item["question_number"]: item
        for item in question_evaluations
    }

    skill_data = {}

    for question in all_questions:
        skill = question["skill"]
        question_number = question["question_number"]

        evaluation = evaluation_map.get(question_number)

        score = evaluation["score"] if evaluation else 0

        is_answered = (
            evaluation is not None
            and evaluation.get("verdict") != "Unanswered"
        )

        skill_data.setdefault(skill, []).append({
            "score": score,
            "answered": is_answered
        })

    result = {}

    for skill, items in skill_data.items():
        scores = [item["score"] for item in items]

        average = round(
            sum(scores) / len(scores),
            2
        )

        result[skill] = {
            "score": average,
            "total_questions": len(items),
            "answered_questions": sum(
                1 for item in items
                if item["answered"]
            ),
            "rating": get_rating(average)
        }

    return result


def build_unanswered_evaluation(question):
    return {
        "question_number": question["question_number"],
        "skill": question["skill"],
        "score": 0,
        "verdict": "Unanswered",
        "strengths": [],
        "missing_points": question["expected_points"][:3],
        "feedback": "No answer was submitted for this question.",
        "improved_answer": ""
    }


# =====================================================
# GROQ EVALUATION HELPER
# =====================================================

def generate_evaluation_with_groq(prompt: str, api_key: str):
    return generate_groq_response(
        prompt=prompt,
        api_key=api_key,
        system_message=(
            "You are a professional technical interviewer "
            "and candidate assessment expert. Evaluate every "
            "candidate answer fairly. Give partial credit to "
            "incomplete but relevant answers. Preserve exact "
            "question_number. Return valid JSON only."
        )
    )


# =====================================================
# PRESERVE EXISTING COMMUNICATION ANALYSIS
# =====================================================

def preserve_communication_analysis(session, evaluation):
    existing_evaluation = session.evaluation

    if isinstance(existing_evaluation, dict):
        existing_communication = existing_evaluation.get(
            "communication_analysis"
        )

        if existing_communication:
            evaluation["communication_analysis"] = (
                existing_communication
            )

    return evaluation


# =====================================================
# EVALUATE INTERVIEW ANSWERS
# =====================================================

@router.post("/evaluate-answers")
def evaluate_interview_answers(
    request: EvaluateAnswersRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can evaluate interview answers"
        )

    session = db.query(InterviewSession).filter(
        InterviewSession.id == request.session_id,
        InterviewSession.candidate_id == current_user.id
    ).first()

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Complete the interview before evaluating answers"
        )

    # Return cached evaluation unless refresh is requested.
    if session.evaluation and not request.force_refresh:
        return {
            "message": "Existing interview evaluation loaded successfully",
            "candidate_id": current_user.id,
            "session_id": session.id,
            "total_questions": len(session.questions or []),
            "ai_provider": "Saved evaluation",
            **session.evaluation
        }

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    groq_api_key = os.getenv("GROQ_API_KEY")

    if not gemini_api_key and not groq_api_key:
        raise HTTPException(
            status_code=500,
            detail="No AI provider API key is configured"
        )

    request_questions = {
        item.question_number: item.model_dump()
        for item in request.questions
    }

    saved_answers = {}

    if isinstance(session.answers, list):
        for item in session.answers:
            if not isinstance(item, dict):
                continue

            number = item.get("question_number")

            if number is None:
                continue

            try:
                number = int(number)
            except (ValueError, TypeError):
                continue

            saved_answers[number] = str(
                item.get("answer") or ""
            ).strip()

    database_questions = (
        session.questions
        if isinstance(session.questions, list)
        else []
    )

    all_questions = []
    seen_question_numbers = set()

    for index, db_question in enumerate(database_questions):
        if not isinstance(db_question, dict):
            continue

        try:
            question_number = int(
                db_question.get("question_number", index + 1)
            )
        except (ValueError, TypeError):
            continue

        request_question = request_questions.get(
            question_number,
            {}
        )

        question_text = (
            db_question.get("question")
            or request_question.get("question")
            or ""
        )

        category = (
            db_question.get("category")
            or request_question.get("category")
            or "General"
        )

        skill = (
            db_question.get("skill")
            or request_question.get("skill")
            or category
        )

        difficulty = (
            db_question.get("difficulty")
            or request_question.get("difficulty")
            or session.difficulty
            or "medium"
        )

        expected_points = (
            db_question.get("expected_answer_points")
            or request_question.get("expected_answer_points")
            or ["Provide a correct and relevant explanation."]
        )

        if not isinstance(expected_points, list):
            expected_points = [
                "Provide a correct and relevant explanation."
            ]

        if question_number in saved_answers:
            answer = saved_answers[question_number]
        else:
            answer = str(
                request_question.get("answer") or ""
            ).strip()

        all_questions.append({
            "question_number": question_number,
            "question": str(question_text),
            "category": str(category),
            "skill": str(skill),
            "difficulty": str(difficulty).lower(),
            "expected_points": expected_points,
            "answer": answer
        })

        seen_question_numbers.add(question_number)

    # Add request questions missing from database.
    for question_number, item in request_questions.items():
        if question_number in seen_question_numbers:
            continue

        all_questions.append({
            "question_number": question_number,
            "question": item["question"],
            "category": item["category"],
            "skill": item["skill"],
            "difficulty": item["difficulty"],
            "expected_points": item["expected_answer_points"],
            "answer": str(item.get("answer") or "").strip()
        })

    all_questions.sort(
        key=lambda item: item["question_number"]
    )

    if not all_questions:
        raise HTTPException(
            status_code=422,
            detail="No interview questions found in this session"
        )

    answered_questions = [
        item for item in all_questions
        if item["answer"].strip()
    ]

    unanswered_questions = [
        item for item in all_questions
        if not item["answer"].strip()
    ]

    print(
        f"Session {session.id}: "
        f"{len(answered_questions)} answered, "
        f"{len(unanswered_questions)} unanswered"
    )

    # All questions skipped.
    if not answered_questions:
        final_evaluations = [
            build_unanswered_evaluation(item)
            for item in all_questions
        ]

        evaluation = {
            "overall_score": 0,
            "rating": "Poor",
            "category_scores": {
                "communication": 0,
                "technical_relevance": 0,
                "professionalism": 0,
                "confidence": None
            },
            "question_evaluations": final_evaluations,
            "skill_wise_scores": calculate_skill_wise_scores(
                all_questions,
                final_evaluations
            ),
            "overall_strengths": [],
            "areas_to_improve": [
                "Attempt the interview questions."
            ],
            "recommendations": [
                "Practice answering questions before your next interview."
            ],
            "answered_questions": 0,
            "unanswered_questions": len(all_questions)
        }

        evaluation = preserve_communication_analysis(
            session,
            evaluation
        )

        try:
            session.evaluation = evaluation
            flag_modified(session, "evaluation")
            db.commit()
            db.refresh(session)

        except Exception as error:
            db.rollback()
            print("Failed to save evaluation:", repr(error))

            raise HTTPException(
                status_code=500,
                detail="Evaluation could not be saved"
            )

        return {
            "message": "Interview evaluation saved successfully",
            "candidate_id": current_user.id,
            "session_id": session.id,
            "total_questions": len(all_questions),
            "ai_provider": "Automatic evaluation",
            **evaluation
        }

    prompt = f"""
You are a professional technical interviewer
and candidate assessment expert.

Evaluate ONLY the answered questions below.

INTERVIEW DATA:
{json.dumps(answered_questions, indent=2)}

EVALUATION RULES:

1. Evaluate every answer against expected answer points.
2. Give each answer a score from 0 to 100.
3. An attempted answer must be evaluated fairly.
4. Do not automatically give zero to incomplete answers.
5. Give partial credit for relevant knowledge.
6. Give zero only when the answer is completely irrelevant or incorrect.
7. Accept technically correct alternative explanations.
8. Do not reward keywords without understanding.
9. Evaluate behavioral answers on clarity, actions and results.
10. Communication means written clarity and grammar.
11. Technical relevance means accuracy and concept coverage.
12. Professionalism means structured and professional language.
13. Do not evaluate voice, confidence, eye contact or expressions.
14. Do not invent candidate experiences.
15. Keep feedback concise and actionable.
16. Return exactly {len(answered_questions)} question evaluations.
17. Every category score must be between 0 and 100.
18. Preserve the exact skill name for every question.
19. Preserve the original question_number.
20. Category scores must reflect ONLY answered questions.
21. Return JSON only.
22. Every answered question must have exactly one evaluation.
23. Do not evaluate unanswered questions.
24. Evaluate the actual answer.

Return ONLY valid JSON:

{{
    "category_scores": {{
        "communication": 65,
        "technical_relevance": 60,
        "professionalism": 70
    }},
    "question_evaluations": [
        {{
            "question_number": 1,
            "skill": "React.js",
            "score": 60,
            "strengths": ["Relevant concept mentioned"],
            "missing_points": ["Explain implementation clearly"],
            "feedback": "Explain the concept with a practical example.",
            "improved_answer": "A concise improved sample answer."
        }}
    ],
    "overall_strengths": [],
    "areas_to_improve": [],
    "recommendations": []
}}

Do not evaluate confidence because this is a text-only evaluation.
Keep improved answers short.
Return valid JSON only.
"""

    evaluation = None
    provider_used = None
    last_error = None

    # Gemini primary provider.
    if gemini_api_key:
        try:
            client = genai.Client(api_key=gemini_api_key)

            for attempt in range(3):
                try:
                    print(
                        f"Gemini evaluation attempt {attempt + 1}/3"
                    )

                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt,
                        config={
                            "temperature": 0.1,
                            "response_mime_type": "application/json",
                            "max_output_tokens": 3072
                        }
                    )

                    if not response or not response.text:
                        raise ValueError(
                            "Empty Gemini evaluation response"
                        )

                    generated_data = json.loads(response.text)

                    evaluation = validate_evaluation_response(
                        generated_data,
                        answered_questions
                    )

                    provider_used = "Gemini (gemini-3.5-flash-lite)"
                    break

                except Exception as error:
                    last_error = error
                    print("Gemini evaluation failed:", repr(error))

                    if attempt < 2:
                        time.sleep(2)

        except Exception as error:
            last_error = error
            print("Gemini initialization failed:", repr(error))

    # Groq fallback.
    if evaluation is None and groq_api_key:
        try:
            groq_response = generate_evaluation_with_groq(
                prompt,
                groq_api_key
            )

            generated_data = json.loads(groq_response)

            evaluation = validate_evaluation_response(
                generated_data,
                answered_questions
            )

            provider_used = "Groq (openai/gpt-oss-20b)"

        except Exception as error:
            last_error = error
            evaluation = None
            print("Groq evaluation failed:", repr(error))

    if evaluation is None:
        print("All evaluation providers failed:", repr(last_error))

        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to evaluate interview answers. "
                "Both Gemini and Groq failed or returned invalid data."
            )
        )

    # Merge unanswered questions.
    final_evaluations = list(
        evaluation["question_evaluations"]
    )

    for item in unanswered_questions:
        final_evaluations.append(
            build_unanswered_evaluation(item)
        )

    final_evaluations.sort(
        key=lambda item: item["question_number"]
    )

    evaluation["question_evaluations"] = final_evaluations

    evaluation["skill_wise_scores"] = calculate_skill_wise_scores(
        all_questions,
        final_evaluations
    )

    evaluation["answered_questions"] = len(answered_questions)
    evaluation["unanswered_questions"] = len(unanswered_questions)

    # Preserve communication report if it already exists.
    evaluation = preserve_communication_analysis(
        session,
        evaluation
    )

    try:
        session.evaluation = evaluation
        flag_modified(session, "evaluation")
        db.commit()
        db.refresh(session)

        print(
            "Interview evaluation saved successfully:",
            session.id
        )

    except Exception as error:
        db.rollback()
        print("Failed to save evaluation:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Evaluation was generated but could not be saved"
        )

    return {
        "message": "Interview answers evaluated and saved successfully",
        "candidate_id": current_user.id,
        "session_id": session.id,
        "total_questions": len(all_questions),
        "ai_provider": provider_used,
        **evaluation
    }


# =====================================================
# COMMUNICATION ANALYSIS
# =====================================================

class CommunicationAnalysisRequest(BaseModel):
    session_id: int


FILLER_PATTERNS = {
    "um": r"\bum+\b",
    "uh": r"\buh+\b",
    "erm": r"\berm+\b",
    "hmm": r"\bhmm+\b",
    "you know": r"\byou\s+know\b",
    "basically": r"\bbasically\b",
    "actually": r"\bactually\b",
    "i mean": r"\bi\s+mean\b",
    "sort of": r"\bsort\s+of\b",
    "kind of": r"\bkind\s+of\b"
}


def analyze_spoken_transcript(transcript: str):
    """
    Preliminary rule-based transcript analysis.

    This does not measure actual pronunciation,
    speaking speed, confidence or emotion.
    """

    transcript = (
        transcript.strip()
        if isinstance(transcript, str)
        else ""
    )

    if not transcript:
        return {
            "total_words": 0,
            "total_filler_words": 0,
            "filler_percentage": 0,
            "filler_breakdown": {},
            "vocabulary_variety": 0,
            "communication_score": None,
            "strengths": [],
            "suggestions": [],
            "analysis_type": "rule_based_preliminary"
        }

    words = re.findall(
        r"\b[a-zA-Z']+\b",
        transcript.lower()
    )

    total_words = len(words)

    filler_breakdown = {}

    for filler, pattern in FILLER_PATTERNS.items():
        count = len(
            re.findall(pattern, transcript.lower())
        )

        if count > 0:
            filler_breakdown[filler] = count

    total_fillers = sum(filler_breakdown.values())

    filler_percentage = round(
        (total_fillers / max(total_words, 1)) * 100,
        2
    )

    unique_words = len(set(words))

    vocabulary_variety = round(
        (unique_words / max(total_words, 1)) * 100,
        2
    )

    # Preliminary score only.
    score = 100.0
    score -= min(total_fillers * 2, 30)

    if total_words < 10:
        score -= 20
    elif total_words < 25:
        score -= 10

    score = max(
        0,
        min(100, round(score, 2))
    )

    strengths = []
    suggestions = []

    if total_words >= 25:
        strengths.append(
            "Provided a reasonably detailed spoken response."
        )
    elif total_words > 0:
        suggestions.append(
            "Try to explain your answers in more detail."
        )

    if total_fillers == 0:
        strengths.append(
            "No common filler words were detected in the transcript."
        )
    elif filler_percentage <= 3:
        strengths.append(
            "Filler-word usage was relatively low."
        )
    else:
        suggestions.append(
            "Reduce unnecessary filler words such as um, uh and basically."
        )

    if vocabulary_variety >= 60:
        strengths.append(
            "Used a reasonably varied vocabulary."
        )
    else:
        suggestions.append(
            "Try using clear and relevant vocabulary."
        )

    return {
        "total_words": total_words,
        "total_filler_words": total_fillers,
        "filler_percentage": filler_percentage,
        "filler_breakdown": filler_breakdown,
        "vocabulary_variety": vocabulary_variety,
        "communication_score": score,
        "strengths": strengths,
        "suggestions": suggestions,
        "analysis_type": "rule_based_preliminary"
    }


def generate_communication_ai_feedback(
    transcript: str,
    gemini_api_key: str = None,
    groq_api_key: str = None
):
    """
    Generate grammar and sentence clarity feedback.
    Gemini is primary and Groq is fallback.
    """

    if not transcript.strip():
        return None

    prompt = f"""
You are an English communication coach.

Analyze this spoken interview transcript.

IMPORTANT:
- This transcript comes from speech recognition.
- Speech recognition may contain transcription errors.
- Do not assume every unusual word is a grammar mistake.
- Focus on sentence clarity and understandable expression.
- Do not evaluate technical correctness.
- Do not evaluate confidence, emotion or personality.
- Give constructive and beginner-friendly feedback.

TRANSCRIPT:
{transcript[:10000]}

Return ONLY valid JSON:

{{
    "grammar_feedback": [
        "A short observation about grammar."
    ],
    "clarity_feedback": [
        "A short observation about sentence clarity."
    ],
    "improved_expression": [
        "A better way to express a sentence, if needed."
    ],
    "overall_feedback": "A short constructive summary."
}}

Keep each list concise.
If the transcript is already clear, mention that.
"""

    # Gemini primary.
    if gemini_api_key:
        try:
            client = genai.Client(
                api_key=gemini_api_key
            )

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config={
                    "temperature": 0.2,
                    "response_mime_type": "application/json",
                    "max_output_tokens": 1024
                }
            )

            if response and response.text:
                data = json.loads(response.text)

                return {
                    "grammar_feedback": clean_text_list(
                        data.get("grammar_feedback", []),
                        5
                    ),
                    "clarity_feedback": clean_text_list(
                        data.get("clarity_feedback", []),
                        5
                    ),
                    "improved_expression": clean_text_list(
                        data.get("improved_expression", []),
                        5
                    ),
                    "overall_feedback": str(
                        data.get("overall_feedback", "")
                    )
                }

        except Exception as error:
            print(
                "Gemini communication analysis failed:",
                repr(error)
            )

    # Groq fallback.
    if groq_api_key:
        try:
            response_text = generate_groq_response(
                prompt=prompt,
                api_key=groq_api_key,
                system_message=(
                    "You are an English communication coach. "
                    "Analyze spoken interview transcripts fairly. "
                    "Return valid JSON only."
                )
            )

            data = json.loads(response_text)

            return {
                "grammar_feedback": clean_text_list(
                    data.get("grammar_feedback", []),
                    5
                ),
                "clarity_feedback": clean_text_list(
                    data.get("clarity_feedback", []),
                    5
                ),
                "improved_expression": clean_text_list(
                    data.get("improved_expression", []),
                    5
                ),
                "overall_feedback": str(
                    data.get("overall_feedback", "")
                )
            }

        except Exception as error:
            print(
                "Groq communication analysis failed:",
                repr(error)
            )

    return None


@router.post("/analyze-communication")
def analyze_interview_communication(
    request: CommunicationAnalysisRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can analyze communication"
        )

    session = db.query(InterviewSession).filter(
        InterviewSession.id == request.session_id,
        InterviewSession.candidate_id == current_user.id
    ).first()

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=(
                "Complete the interview before communication analysis"
            )
        )

    saved_answers = (
        session.answers
        if isinstance(session.answers, list)
        else []
    )

    transcript_parts = []

    for item in saved_answers:
        if not isinstance(item, dict):
            continue

        spoken_text = str(
            item.get("spoken_transcript") or ""
        ).strip()

        if spoken_text:
            transcript_parts.append(spoken_text)

    if not transcript_parts:
        raise HTTPException(
            status_code=422,
            detail=(
                "No spoken transcript found for this interview. "
                "Communication analysis requires spoken responses."
            )
        )

    full_transcript = " ".join(transcript_parts)

    basic_analysis = analyze_spoken_transcript(
        full_transcript
    )

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    groq_api_key = os.getenv("GROQ_API_KEY")

    ai_feedback = generate_communication_ai_feedback(
        transcript=full_transcript,
        gemini_api_key=gemini_api_key,
        groq_api_key=groq_api_key
    )

    communication_analysis = {
        **basic_analysis,
        "ai_feedback": ai_feedback,
        "transcript_available": True,
        "transcript_source": "browser_speech_recognition",
        "note": (
            "This analysis is based on the speech-recognition "
            "transcript. It does not measure actual pronunciation, "
            "speaking pace, confidence or emotion."
        )
    }

    existing_evaluation = session.evaluation

    if isinstance(existing_evaluation, dict):
        updated_evaluation = dict(existing_evaluation)
    else:
        updated_evaluation = {}

    updated_evaluation["communication_analysis"] = (
        communication_analysis
    )

    try:
        session.evaluation = updated_evaluation
        flag_modified(session, "evaluation")

        db.commit()
        db.refresh(session)

    except Exception as error:
        db.rollback()

        print(
            "Failed to save communication analysis:",
            repr(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Communication analysis could not be saved"
        )

    return {
        "message": "Communication analysis completed successfully",
        "candidate_id": current_user.id,
        "session_id": session.id,
        "communication_analysis": communication_analysis
    }
