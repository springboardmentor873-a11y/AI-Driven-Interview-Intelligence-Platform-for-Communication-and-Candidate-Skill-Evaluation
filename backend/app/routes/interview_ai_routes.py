
import time
import json
import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from google import genai
from groq import Groq
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Resume, ResumeSkill, InterviewSession


load_dotenv()

router = APIRouter(
    prefix="/api/interview-ai",
    tags=["AI Interview"]
)


# =====================================================
# COMMON GROQ HELPER
# =====================================================

def generate_groq_response(prompt: str, api_key: str, system_message: str):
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


# =====================================================
# INTERVIEW QUESTION GENERATION
# =====================================================

class GenerateQuestionsRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    question_count: int = Field(
        default=10,
        ge=1,
        le=20
    )

    question_type: Literal[
        "technical",
        "behavioral",
        "mixed"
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

        difficulty = str(
            item.get("difficulty", "medium")
        ).lower()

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
    print("Trying Groq for interview question generation...")

    response_text = generate_groq_response(
        prompt=prompt,
        api_key=api_key,
        system_message=(
            "You are an experienced technical interviewer. "
            "Generate relevant interview questions based only "
            "on the candidate information provided. "
            "Every question must include its specific skill. "
            "Return valid JSON containing a questions array. "
            "Follow the exact requested question count."
        )
    )

    print("Groq question generation response received")

    return response_text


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

    # Fetch previously asked questions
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
You are an experienced technical interviewer
and AI interview assessment expert.

Generate personalized interview questions using
ONLY the candidate skills provided below.

CANDIDATE SKILLS:
{json.dumps(available_skills, indent=2)}

PREVIOUSLY ASKED QUESTIONS:
{json.dumps(previous_questions, indent=2)}

INTERVIEW REQUIREMENTS:

Difficulty: {request.difficulty}
Number of questions: {request.question_count}
Question type: {request.question_type}

INSTRUCTIONS:

1. Generate exactly {request.question_count} questions.
2. Questions must be relevant to candidate skills.
3. Do not assume experience or knowledge not supported by the skills.
4. Avoid duplicate or repetitive questions.
5. Do not repeat previously asked questions.
6. Explore different topics and practical scenarios.
7. Use clear and natural interview language.
8. Technical questions should test concepts and problem-solving.
9. Behavioral questions should use realistic workplace situations.
10. Mixed questions should include technical and behavioral topics.
11. Keep every question at the requested difficulty.
12. Provide 2-5 short expected answer points per question.
13. Do not provide complete answers.
14. Assign one specific skill to every question.
15. The skill must match a skill from the candidate's resume.
16. Keep skill names consistent across related questions.
17. For behavioral questions, use "Communication" or "Professionalism"
    only when appropriate.

Return ONLY valid JSON in this structure:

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

    # Gemini primary provider
    questions = None
    provider_used = None
    last_error = None

    if gemini_api_key:
        try:
            client = genai.Client(api_key=gemini_api_key)

            for attempt in range(2):
                try:
                    print(
                        f"Trying Gemini for interview generation "
                        f"(attempt {attempt + 1}/2)"
                    )

                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt,
                        config={
                            "temperature": 0.7,
                            "response_mime_type": "application/json"
                        }
                    )

                    if not response or not response.text:
                        raise ValueError(
                            "Empty response received from Gemini"
                        )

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
                        "Gemini question generation failed:",
                        repr(error)
                    )

                    if attempt == 0:
                        print("Retrying Gemini once...")
                        time.sleep(1)

        except Exception as error:
            last_error = error
            print("Gemini initialization failed:", repr(error))

    # Groq fallback
    if questions is None and groq_api_key:
        try:
            print("Gemini failed. Switching to Groq...")

            groq_response = generate_questions_with_groq(
                prompt,
                groq_api_key
            )

            generated_data = json.loads(groq_response)
            groq_questions = generated_data.get("questions")

            if not isinstance(groq_questions, list):
                raise ValueError(
                    "Groq did not return a valid questions list"
                )

            groq_questions = groq_questions[:request.question_count]

            missing_count = request.question_count - len(groq_questions)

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

Generate new questions with:
- question
- category
- skill
- difficulty
- 2-5 expected_answer_points

The skill must match a candidate resume skill.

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

                additional_response = generate_questions_with_groq(
                    additional_prompt,
                    groq_api_key
                )

                additional_data = json.loads(additional_response)
                additional_questions = additional_data.get("questions")

                if not isinstance(additional_questions, list):
                    raise ValueError(
                        "Groq additional response has invalid format"
                    )

                groq_questions.extend(
                    additional_questions[:missing_count]
                )

            generated_data = {"questions": groq_questions}

            questions = validate_generated_questions(
                generated_data,
                request.question_count
            )

            provider_used = "Groq (openai/gpt-oss-20b)"

            print(
                f"Interview questions successfully generated using Groq: "
                f"{len(questions)} questions"
            )

        except Exception as error:
            last_error = error
            questions = None

            print("Groq question generation failed:", repr(error))

    if questions is None:
        print(
            "All question generation providers failed:",
            repr(last_error)
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to generate interview questions. "
                "Both AI providers are currently unavailable "
                "or returned an invalid response. Please try again."
            )
        )

    print(f"Questions generated successfully using {provider_used}")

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
# AI INTERVIEW ANSWER EVALUATION
# =====================================================

class InterviewAnswerItem(BaseModel):
    question_number: int = Field(ge=1)
    question: str = Field(min_length=5, max_length=2000)
    category: str = Field(min_length=1, max_length=100)

    # Default keeps older frontend requests compatible.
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

    answer: str = Field(
        default="",
        max_length=10000
    )


class EvaluateAnswersRequest(BaseModel):
    session_id: int

    questions: list[InterviewAnswerItem] = Field(
        min_length=1,
        max_length=20
    )


# =====================================================
# EVALUATION VALIDATION AND SKILL SCORE CALCULATION
# =====================================================

def validate_evaluation_response(
    data,
    requested_count,
    requested_skills=None
):
    if not isinstance(data, dict):
        raise ValueError("Invalid evaluation response")

    category_scores = data.get("category_scores")
    evaluations = data.get("question_evaluations")

    if not isinstance(category_scores, dict):
        raise ValueError("Category scores are missing")

    if not isinstance(evaluations, list):
        raise ValueError("Question evaluations are missing")

    if len(evaluations) != requested_count:
        raise ValueError(
            f"Expected {requested_count} evaluations, "
            f"but received {len(evaluations)}"
        )

    def validate_score(value, field_name):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not 0 <= value <= 100
        ):
            raise ValueError(f"Invalid score: {field_name}")

        return round(value, 2)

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

    for index, item in enumerate(evaluations):
        if not isinstance(item, dict):
            raise ValueError("Invalid question evaluation")

        strengths = item.get("strengths", [])
        missing_points = item.get("missing_points", [])

        if not isinstance(strengths, list):
            raise ValueError("Invalid strengths format")

        if not isinstance(missing_points, list):
            raise ValueError("Invalid missing points format")

        # Use the skill supplied with the original question.
        # This prevents the AI from changing skill names.
        if requested_skills and index < len(requested_skills):
            skill = requested_skills[index]
        else:
            skill = item.get("skill", "General")

        if not isinstance(skill, str) or not skill.strip():
            skill = "General"

        validated_evaluations.append({
            "question_number": index + 1,
            "skill": skill.strip(),
            "score": validate_score(
                item.get("score"),
                "question score"
            ),
            "verdict": str(item.get("verdict", "")),
            "strengths": [
                str(point) for point in strengths[:3]
            ],
            "missing_points": [
                str(point) for point in missing_points[:3]
            ],
            "feedback": str(item.get("feedback", "")),
            "improved_answer": str(
                item.get("improved_answer", "")
            )
        })

    overall_strengths = data.get("overall_strengths", [])
    areas_to_improve = data.get("areas_to_improve", [])
    recommendations = data.get("recommendations", [])

    for field_name, value in [
        ("overall_strengths", overall_strengths),
        ("areas_to_improve", areas_to_improve),
        ("recommendations", recommendations)
    ]:
        if not isinstance(value, list):
            raise ValueError(f"Invalid {field_name} format")

    # Calculate overall text-based evaluation.
    # Communication = 30%
    # Technical Relevance = 30%
    # Professionalism = 15%
    # Confidence is not evaluated in text-only interviews.

    overall_score = (
        validated_scores["communication"] * 30
        + validated_scores["technical_relevance"] * 30
        + validated_scores["professionalism"] * 15
    ) / 75

    overall_score = round(overall_score, 2)

    if overall_score >= 90:
        rating = "Excellent"
    elif overall_score >= 75:
        rating = "Good"
    elif overall_score >= 60:
        rating = "Average"
    elif overall_score >= 40:
        rating = "Needs Improvement"
    else:
        rating = "Poor"

    # Calculate skill-wise scores using question scores.
    skill_scores = {}

    for item in validated_evaluations:
        skill = item["skill"]
        score = item["score"]

        if skill not in skill_scores:
            skill_scores[skill] = []

        skill_scores[skill].append(score)

    skill_wise_scores = {}

    for skill, scores in skill_scores.items():
        average_score = round(sum(scores) / len(scores), 2)

        if average_score >= 90:
            skill_rating = "Excellent"
        elif average_score >= 75:
            skill_rating = "Good"
        elif average_score >= 60:
            skill_rating = "Average"
        elif average_score >= 40:
            skill_rating = "Needs Improvement"
        else:
            skill_rating = "Poor"

        skill_wise_scores[skill] = {
            "score": average_score,
            "total_questions": len(scores),
            "rating": skill_rating
        }

    return {
        "overall_score": overall_score,
        "rating": rating,
        "category_scores": {
            **validated_scores,
            "confidence": None
        },
        "question_evaluations": validated_evaluations,
        "skill_wise_scores": skill_wise_scores,
        "overall_strengths": [
            str(item) for item in overall_strengths[:5]
        ],
        "areas_to_improve": [
            str(item) for item in areas_to_improve[:5]
        ],
        "recommendations": [
            str(item) for item in recommendations[:5]
        ]
    }


# =====================================================
# GROQ EVALUATION HELPER
# =====================================================

def generate_evaluation_with_groq(prompt: str, api_key: str):
    print("Trying Groq for interview answer evaluation...")

    response_text = generate_groq_response(
        prompt=prompt,
        api_key=api_key,
        system_message=(
            "You are a professional technical interviewer "
            "and candidate assessment expert. "
            "Evaluate every candidate answer fairly and accurately. "
            "Preserve the exact skill assigned to each question. "
            "Return only a valid JSON object using the requested "
            "evaluation structure. Do not include Markdown."
        )
    )

    print("Groq evaluation response received")

    return response_text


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

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    groq_api_key = os.getenv("GROQ_API_KEY")

    if not gemini_api_key and not groq_api_key:
        raise HTTPException(
            status_code=500,
            detail="No AI provider API key is configured"
        )

    # Prepare interview data
    interview_data = []

    for item in request.questions:
        interview_data.append({
            "question_number": item.question_number,
            "question": item.question,
            "category": item.category,
            "skill": item.skill,
            "difficulty": item.difficulty,
            "expected_points": item.expected_answer_points,
            "answer": item.answer.strip()
        })

    requested_skills = [
        item["skill"] for item in interview_data
    ]

    prompt = f"""
You are a professional technical interviewer
and candidate assessment expert.

Evaluate the candidate's answers using the questions
and expected answer points provided below.

INTERVIEW DATA:
{json.dumps(interview_data, indent=2)}

EVALUATION RULES:

1. Evaluate every answer against its expected points.
2. Give each answer a score from 0 to 100.
3. Empty answers must receive score 0.
4. Check correctness, relevance and completeness.
5. Accept technically correct alternative explanations.
6. Do not reward technical keywords without understanding.
7. Evaluate behavioral answers on clarity, actions and results.
8. Communication means written clarity and grammar.
9. Technical relevance means accuracy and concept coverage.
10. Professionalism means structured and professional language.
11. Do not evaluate voice, confidence, eye contact or expressions.
12. Do not invent candidate experiences.
13. Keep feedback concise and actionable.
14. Return exactly {len(interview_data)} question evaluations.
15. Each question evaluation must have a score, verdict,
    strengths, missing_points, feedback and improved_answer.
16. All category scores must be numbers between 0 and 100.
17. Do not include any text outside the JSON response.
18. Evaluate each answer according to its assigned skill.
19. Preserve the exact skill name provided in the interview data.
20. Do not combine different skills into one skill.
21. Return the skill field for every question evaluation.

Return ONLY valid JSON in this structure:

{{
    "category_scores": {{
        "communication": 75,
        "technical_relevance": 80,
        "professionalism": 85
    }},
    "question_evaluations": [
        {{
            "skill": "Java",
            "score": 80,
            "verdict": "Good",
            "strengths": ["Correct explanation"],
            "missing_points": ["Token expiration handling"],
            "feedback": "Explain token expiry and logout strategy.",
            "improved_answer": "A concise improved sample answer."
        }}
    ],
    "overall_strengths": [
        "Good conceptual understanding"
    ],
    "areas_to_improve": [
        "Explain implementation details more clearly"
    ],
    "recommendations": [
        "Practice practical authentication scenarios"
    ]
}}

Do not evaluate confidence because this is a text-only interview.
Keep each improved answer short.
Do not include Markdown or text outside JSON.
"""

    evaluation = None
    provider_used = None
    last_error = None

    # Gemini primary provider
    if gemini_api_key:
        try:
            print("Trying Gemini for interview evaluation...")

            client = genai.Client(api_key=gemini_api_key)

            max_attempts = 3

            for attempt in range(max_attempts):
                try:
                    print(
                        f"Gemini evaluation attempt "
                        f"{attempt + 1}/{max_attempts}"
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
                            "Empty evaluation response from Gemini"
                        )

                    generated_data = json.loads(response.text)

                    evaluation = validate_evaluation_response(
                        generated_data,
                        len(interview_data),
                        requested_skills
                    )

                    provider_used = "Gemini (gemini-3.5-flash-lite)"

                    print("Gemini evaluation successful")
                    break

                except Exception as error:
                    last_error = error

                    print(
                        "Gemini evaluation failed:",
                        repr(error)
                    )

                    if attempt < max_attempts - 1:
                        print("Retrying Gemini evaluation...")
                        time.sleep(2)

        except Exception as error:
            last_error = error
            print("Gemini initialization failed:", repr(error))

    # Groq fallback
    if evaluation is None and groq_api_key:
        try:
            print(
                "Gemini unavailable or invalid. "
                "Switching to Groq for evaluation..."
            )

            groq_response = generate_evaluation_with_groq(
                prompt,
                groq_api_key
            )

            generated_data = json.loads(groq_response)

            evaluation = validate_evaluation_response(
                generated_data,
                len(interview_data),
                requested_skills
            )

            provider_used = "Groq (openai/gpt-oss-20b)"

            print("Groq evaluation successful")

        except Exception as error:
            last_error = error
            evaluation = None

            print("Groq evaluation failed:", repr(error))

    if evaluation is None:
        print(
            "All evaluation providers failed:",
            repr(last_error)
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to evaluate interview answers. "
                "Both Gemini and Groq are currently unavailable "
                "or returned an invalid response. Please try again."
            )
        )

    # Save evaluation in PostgreSQL
    try:
        session.evaluation = evaluation

        db.commit()
        db.refresh(session)

        print(
            f"Interview evaluation saved successfully "
            f"for session ID: {session.id}"
        )

    except Exception as error:
        db.rollback()

        print(
            "Failed to save interview evaluation:",
            repr(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Evaluation was generated but could not be saved"
        )

    return {
        "message": "Interview answers evaluated and saved successfully",
        "candidate_id": current_user.id,
        "session_id": session.id,
        "total_questions": len(interview_data),
        "ai_provider": provider_used,
        **evaluation
    }
