
import math
from typing import Optional, Literal

from groq import Groq
from pydantic import BaseModel, Field

from app.core.config import settings


InterviewType = Literal[
    "Technical",
    "HR",
    "Behavioral",
    "Aptitude",
]
class QuestionFeedback(BaseModel):
    question_number: int
    assessment: Literal["Good", "Needs Improvement"]
    feedback: str
    missing_points: list[str]
    suggested_answer: str
    answer_improvements: list[str]

class AnswerEvaluation(BaseModel):
    communication_score: int = Field(ge=0, le=100)
    technical_relevance_score: int = Field(ge=0, le=100)
    professionalism_score: int = Field(ge=0, le=100)
    confidence_score: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
    )

    strengths: list[str]
    weaknesses: list[str]
    improvement_suggestions: list[str]
    practice_recommendations: list[str]
    question_feedback: list[QuestionFeedback]


EVALUATION_SCHEMA = {
    "type": "object",
    "properties": {
        "communication_score": {
            "type": "integer",
            "minimum": 0,
            "maximum": 100,
        },
        "technical_relevance_score": {
            "type": "integer",
            "minimum": 0,
            "maximum": 100,
        },
        "professionalism_score": {
            "type": "integer",
            "minimum": 0,
            "maximum": 100,
        },
        "confidence_score": {
            "type": ["integer", "null"],
            "minimum": 0,
            "maximum": 100,
        },
        "strengths": {
            "type": "array",
            "items": {"type": "string"},
        },
        "weaknesses": {
            "type": "array",
            "items": {"type": "string"},
        },
        "improvement_suggestions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "practice_recommendations": {
            "type": "array",
            "items": {"type": "string"},
        },
                "question_feedback": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question_number": {
                        "type": "integer",
                    },
                    "assessment": {
                        "type": "string",
                        "enum": ["Good", "Needs Improvement"],
                    },
                    "feedback": {
                        "type": "string",
                    },
                    "missing_points": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "suggested_answer": {
                        "type": "string",
                    },
                    "answer_improvements": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": [
                    "question_number",
                    "assessment",
                    "feedback",
                    "missing_points",
                    "suggested_answer",
                    "answer_improvements",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "communication_score",
        "technical_relevance_score",
        "professionalism_score",
        "confidence_score",
        "strengths",
        "weaknesses",
        "improvement_suggestions",
        "practice_recommendations",
        "question_feedback",
    ],
    "additionalProperties": False,
}


INTERVIEW_RUBRICS = {
    "Technical": """
Evaluate:
- Technical correctness and conceptual understanding.
- Problem-solving and logical reasoning.
- Appropriate use of programming concepts.
- Coverage of expected technical answer points.
""",

    "HR": """
Evaluate:
- Relevance and completeness of the response.
- Self-awareness and clarity of career goals.
- Communication and interpersonal understanding.
- Professional and workplace-appropriate responses.
""",

    "Behavioral": """
Evaluate:
- Teamwork and collaboration.
- Accountability and ownership.
- Adaptability and willingness to learn.
- Conflict resolution and problem-solving.
- Quality of examples and use of the STAR approach.
Do not require a technical answer when the question asks about behavior.
""",

    "Aptitude": """
Evaluate:
- Correctness of the answer.
- Logical and analytical reasoning.
- Mathematical or problem-solving approach where relevant.
- Clarity of the explanation and expected answer coverage.
""",
}


def calculate_delivery_indicator_score(
    delivery_evidence: Optional[dict],
) -> Optional[int]:
    """
    Calculate an experimental observable delivery-indicator score.

    This is not a psychological confidence, personality, or attention
    measurement. It uses only supplied camera-facing observations and
    filler-word counts from recognized spoken transcripts.

    The evidence is client-reported and is not independently verified
    by this backend. Insufficient or inconsistent evidence returns None.
    """

    if not isinstance(delivery_evidence, dict):
        return None

    camera = delivery_evidence.get("camera_tracking")
    speech = delivery_evidence.get("speech")

    if not isinstance(camera, dict) or not isinstance(speech, dict):
        return None

    try:
        total_samples = int(camera["total_samples"])
        face_detected_samples = int(camera["face_detected_samples"])
        valid_gaze_samples = int(camera["valid_gaze_samples"])
        camera_facing_samples = int(camera["camera_facing_samples"])

        face_detection_rate = float(camera["face_detection_rate"])
        camera_facing_rate = float(camera["camera_facing_rate"])

        recorded_answer_count = int(speech["recorded_answer_count"])
        total_word_count = int(speech["total_word_count"])
        filler_word_count = int(speech["filler_word_count"])
        fillers_per_100_words = float(speech["fillers_per_100_words"])

    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    numeric_rates = (
        face_detection_rate,
        camera_facing_rate,
        fillers_per_100_words,
    )

    if not all(math.isfinite(value) for value in numeric_rates):
        return None

    # Reject impossible sample counts and insufficient camera evidence.
    if (
        total_samples <= 0
        or face_detected_samples < 0
        or face_detected_samples > total_samples
        or valid_gaze_samples < 5
        or valid_gaze_samples > face_detected_samples
        or camera_facing_samples < 0
        or camera_facing_samples > valid_gaze_samples
    ):
        return None

    # Reject insufficient spoken-transcript evidence.
    if (
        recorded_answer_count < 1
        or recorded_answer_count > 15
        or total_word_count < 20
        or total_word_count > 100_000
        or filler_word_count < 0
        or filler_word_count > total_word_count
    ):
        return None

    if (
        not 0 <= face_detection_rate <= 100
        or not 0 <= camera_facing_rate <= 100
        or not 0 <= fillers_per_100_words <= 100
    ):
        return None

    expected_face_detection_rate = (
        face_detected_samples / total_samples
    ) * 100

    expected_camera_facing_rate = (
        camera_facing_samples / valid_gaze_samples
    ) * 100

    expected_filler_rate = (
        filler_word_count / total_word_count
    ) * 100

    # Reject materially inconsistent rate/count combinations.
    if abs(expected_face_detection_rate - face_detection_rate) > 2:
        return None

    if abs(expected_camera_facing_rate - camera_facing_rate) > 2:
        return None

    if abs(expected_filler_rate - fillers_per_100_words) > 1:
        return None

    # These are limited observable indicators, not validated measures
    # of psychological confidence, attention, or speaking ability.
    camera_indicator = camera_facing_rate

    speech_indicator = max(
        0.0,
        100.0 - (fillers_per_100_words * 10),
    )

    return round(
        (camera_indicator * 0.50)
        + (speech_indicator * 0.50)
    )


def evaluate_interview_answers(
    questions: list[dict],
    answers: list[dict],
    interview_type: InterviewType,
    delivery_evidence: Optional[dict] = None,
) -> dict:

    if not settings.GROQ_API_KEY:
        raise ValueError("Groq API key is not configured")

    if not questions or not answers:
        raise ValueError("Questions and answers are required")

    if interview_type not in INTERVIEW_RUBRICS:
        raise ValueError("Unsupported interview type")

    question_map = {
        question["question_number"]: question
        for question in questions
        if "question_number" in question
    }

    matched_answers = []

    for answer in answers:
        question_number = answer.get("question_number")

        if question_number not in question_map:
            continue

        matched_answers.append({
            "question_number": question_number,
            "question": question_map[question_number].get(
                "question", ""
            ),
            "expected_answer_points": question_map[
                question_number
            ].get("expected_answer_points", []),
            "candidate_answer": answer.get("answer_text", ""),
        })

    if not matched_answers:
        raise ValueError(
            "No answers matched the generated questions"
        )

    rubric = INTERVIEW_RUBRICS[interview_type]

    client = Groq(
        api_key=settings.GROQ_API_KEY,
        timeout=90,
    )

    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "system",
                    "content": f"""
You are an evaluator for an interview practice platform.

Interview type: {interview_type}

Use this interview-specific evaluation rubric:
{rubric}

Evaluate only the supplied matched questions and answers.

Scoring dimensions:
1. Communication (30%): written clarity, organization,
   grammar and completeness.
2. Relevance (30%): use the interview-specific rubric
   and expected answer points. The database field is
   technical_relevance_score, but for HR and Behavioral
   interviews it means answer relevance, not technical knowledge.
3. Professionalism (15%): relevance, respectful wording
   and professional organization.

Return null for confidence_score. The application calculates
the separate experimental delivery indicator from validated
observable measurements.

Do not infer confidence, attention, personality, or emotion
from facial expressions, eye gaze, appearance, or other visual traits.

Do not claim to measure pronunciation, spoken delivery,
hesitation, or time management without relevant evidence.

Do not invent evidence or award unsupported scores.
Scores must be integers from 0 to 100.

Give specific, constructive feedback.

For EVERY matched question, return one question_feedback object.

Question feedback rules:
1. Use the exact question_number supplied.
2. Set assessment to "Good" when the answer adequately covers the expected points; otherwise use "Needs Improvement".
3. Explain what the candidate answered correctly in feedback.
4. List missing or incorrect concepts in missing_points.
5. Provide a clear, accurate suggested_answer that addresses the question.
6. Give practical answer_improvements.
7. For HR and Behavioral questions, suggested_answer must be an example, not the only acceptable response.
8. For Technical and Aptitude questions, use expected_answer_points to guide correctness.
9. Never invent facts about the candidate or claim they said something absent from their answer.
10. Return one feedback object for every matched question, including unanswered or empty answers if supplied.

Return only data matching the JSON schema.
"""
                },
                {
                    "role": "user",
                    "content": f"""
Matched interview answers:
{matched_answers}
"""
                },
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "interview_answer_evaluation",
                    "strict": True,
                    "schema": EVALUATION_SCHEMA,
                },
            },
        )

        result_text = response.choices[0].message.content

        if not result_text:
            raise ValueError(
                "Groq returned an empty evaluation"
            )

        result = AnswerEvaluation.model_validate_json(
            result_text
        )

        evaluation = result.model_dump()

        delivery_score = calculate_delivery_indicator_score(
            delivery_evidence
        )

        # Retain the existing database field for compatibility.
        # The frontend should label this as an experimental
        # observable delivery indicator, not psychological confidence.
        evaluation["confidence_score"] = delivery_score

        if delivery_score is not None:
            evaluation["overall_score"] = round(
                evaluation["communication_score"] * 0.30
                + delivery_score * 0.25
                + evaluation["technical_relevance_score"] * 0.30
                + evaluation["professionalism_score"] * 0.15
            )
        else:
            evaluation["overall_score"] = None

        return evaluation

    finally:
        client.close()
