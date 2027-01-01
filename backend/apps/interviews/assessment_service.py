import re

from django.conf import settings
from apps.ai_services import generate_assessment_feedback

from .models import (
    Answer,
    AssessmentFeedback,
    BehavioralMetrics,
    CommunicationMetrics,
    InterviewAssessment,
)


FILLER_WORDS = (
    "um",
    "uh",
    "actually",
    "basically",
    "you know",
    "like",
)


def clamp_score(value):
    return round(max(0.0, min(100.0, float(value))), 2)


def get_performance_rating(score):
    if score is None:
        return ""
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Average"
    if score >= 40:
        return "Needs Improvement"
    return "Poor"


def count_filler_words(text):
    lowered = re.sub(r"[^\w\s]", " ", text.lower())
    count = 0
    for filler in FILLER_WORDS:
        pattern = r"\b" + re.escape(filler).replace(r"\ ", r"\s+") + r"\b"
        count += len(re.findall(pattern, lowered))
    return count


def analyze_communication(
    answer,
    duration_seconds=None,
    word_details=None,
    text_override=None,
    segments=None,
):
    from .pronunciation_service import evaluate_spoken_clarity

    text = text_override if text_override is not None else (answer.answer_text or "")
    words = re.findall(r"\b[\w'-]+\b", text)
    word_count = len(words)
    filler_count = count_filler_words(text)

    sentences = [
        part.strip()
        for part in re.split(r"[.!?]+", text)
        if part.strip()
    ]
    grammar_issue_count = 0
    if text:
        if not text.rstrip().endswith((".", "!", "?")):
            grammar_issue_count += 1
        if re.search(r"\bi\b", text):
            grammar_issue_count += 1
        for sentence in sentences:
            if sentence and sentence[0].islower():
                grammar_issue_count += 1
        repeated = re.findall(r"\b([a-z]+)\s+\1\b", text.lower())
        grammar_issue_count += len(repeated)

    wpm = None
    if duration_seconds and duration_seconds > 0:
        wpm = round(word_count / (duration_seconds / 60), 2)

    if wpm is None:
        speaking_pace = "unavailable"
    elif wpm < 110:
        speaking_pace = "slow"
    elif wpm <= 160:
        speaking_pace = "balanced"
    else:
        speaking_pace = "fast"

    pause_count = 0
    total_pause_seconds = 0.0
    if segments and len(segments) >= 2:
        for prev_seg, next_seg in zip(segments, segments[1:]):
            prev_end = prev_seg.get("end")
            next_start = next_seg.get("start")
            if prev_end is not None and next_start is not None:
                gap = float(next_start) - float(prev_end)
                if gap >= 0.6:
                    pause_count += 1
                    total_pause_seconds += gap
    total_pause_seconds = round(total_pause_seconds, 2)

    criteria = getattr(answer.question, "expected_criteria", []) or []
    answer_terms = {term.lower() for term in re.findall(r"\b[\w'-]+\b", text)}
    criteria_terms = {
        term.lower()
        for criterion in criteria
        for term in re.findall(r"\b[\w'-]+\b", criterion)
        if len(term) > 3
    }
    coverage = (
        (len(answer_terms & criteria_terms) / len(criteria_terms) * 100)
        if criteria_terms
        else 100.0 if word_count >= 20 else 50.0
    )
    completeness = clamp_score(
        min(100.0, coverage * 0.75 + min(word_count, 120) / 120 * 25)
    )

    filler_ratio = filler_count / word_count if word_count else 0
    clarity = clamp_score(
        100
        - min(50, filler_ratio * 500)
        - min(25, grammar_issue_count * 5)
        - (20 if word_count < 10 else 0)
    )

    filler_detail = {}
    lowered = re.sub(r"[^\w\s]", " ", text.lower())
    for filler in FILLER_WORDS:
        pattern = r"\b" + re.escape(filler).replace(r"\ ", r"\s+") + r"\b"
        filler_detail[filler] = len(re.findall(pattern, lowered))

    pronunciation = evaluate_spoken_clarity(word_details)
    pronunciation_supported = bool(pronunciation and pronunciation.get("pronunciation_supported"))
    pronunciation_score = pronunciation.get("pronunciation_score") if pronunciation_supported else None

    metrics = {
        "word_count": word_count,
        "words_per_minute": wpm,
        "speaking_pace": speaking_pace,
        "pause_count": pause_count if segments else None,
        "total_pause_seconds": total_pause_seconds if segments else None,
        "filler_words": filler_detail,
        "filler_word_count": filler_count,
        "filler_word_rate": round(filler_ratio, 4),
        "grammar_issue_count": grammar_issue_count,
        "response_completeness": completeness,
        "speech_clarity": clarity,
        "pronunciation_supported": pronunciation_supported,
        "pronunciation_score": pronunciation_score,
        "pronunciation_details": pronunciation,
        "duration_source": "recorded_duration" if duration_seconds else "unavailable",
        "assessment_method": "deterministic_text_analysis",
        "disclaimer": (
            "Observable text communication indicators only; they are not "
            "definitive measures of speaking ability."
        ),
    }
    CommunicationMetrics.objects.update_or_create(
        answer=answer,
        defaults={
            "word_count": word_count,
            "words_per_minute": wpm,
            "filler_word_count": filler_count,
            "filler_word_rate": round(filler_ratio, 4),
            "grammar_issue_count": grammar_issue_count,
            "response_completeness": completeness,
            "speech_clarity": clarity,
            "pronunciation_supported": pronunciation_supported,
            "pronunciation_score": pronunciation_score,
            "response_duration_seconds": duration_seconds,
            "metrics": metrics,
        },
    )
    return metrics


def calculate_technical_score(answer):
    evaluation = answer.evaluation or {}
    scores = [
        dimension["score"]
        for dimension in (
            evaluation.get("correctness"),
            evaluation.get("relevance"),
            evaluation.get("completeness"),
        )
        if isinstance(dimension, dict) and dimension.get("score") is not None
    ]
    if not scores:
        return None
    average = sum(scores) / len(scores)
    return clamp_score(average / 5 * 100)


def calculate_professionalism_score(interview):
    answers = Answer.objects.filter(question__interview=interview)
    if not answers.exists():
        return None

    organization_scores = []
    for answer in answers:
        text = answer.answer_text or ""
        sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
        organization = 100
        if len(sentences) == 0:
            organization = 0
        elif len(sentences) == 1 and len(text.split()) > 35:
            organization = 65
        organization_scores.append(organization)

    organization = sum(organization_scores) / len(organization_scores)
    time_score = 100.0
    if interview.time_limit_seconds:
        time_score = (
            100
            if interview.elapsed_seconds <= interview.time_limit_seconds
            else clamp_score(
                100
                - (
                    (interview.elapsed_seconds - interview.time_limit_seconds)
                    / interview.time_limit_seconds
                    * 100
                )
            )
        )
    return clamp_score(organization * 0.7 + time_score * 0.3)


def calculate_confidence_score(interview):
    try:
        behavioral = interview.behavioral_metrics
    except BehavioralMetrics.DoesNotExist:
        return None
    if behavioral.tracking_status not in {"AVAILABLE", "PARTIAL"}:
        return None
    observations = behavioral.observations or {}
    if observations.get("framing_only") and not observations.get("eye_gaze_supported"):
        return None

    components = [
        (
            behavioral.eye_contact_percentage
            if observations.get("eye_gaze_supported") or behavioral.eye_contact_percentage is not None
            else None,
            0.40,
        ),
        (
            behavioral.facial_engagement_percentage,
            0.30,
        ),
        (
            behavioral.attention_percentage,
            0.20,
        ),
    ]
    components = [item for item in components if item[0] is not None]
    if not components:
        return None
    weighted = sum(value * weight for value, weight in components)
    weight = sum(weight for _, weight in components)
    base = weighted / weight

    if behavioral.response_hesitation_seconds is not None:
        hesitation_penalty = min(
            20,
            behavioral.response_hesitation_seconds * 2,
        )
        base = base - hesitation_penalty
    return clamp_score(base)


def calculate_communication_score(interview):
    metrics = CommunicationMetrics.objects.filter(
        answer__question__interview=interview
    )
    if not metrics.exists():
        return None

    values = []
    for metric in metrics:
        clarity = metric.speech_clarity or 0
        grammar = clamp_score(
            100 - metric.grammar_issue_count * 10
        )
        filler = clamp_score(
            100 - metric.filler_word_rate * 1000
        )
        pace = 100.0
        if metric.words_per_minute is not None:
            pace = (
                100
                if 120 <= metric.words_per_minute <= 160
                else clamp_score(
                    100
                    - abs(metric.words_per_minute - 140) * 0.8
                )
            )
        completeness = metric.response_completeness or 0
        if metric.pronunciation_supported and metric.pronunciation_score is not None:
            values.append(
                clarity * 0.20
                + grammar * 0.15
                + filler * 0.20
                + pace * 0.15
                + completeness * 0.15
                + metric.pronunciation_score * 0.15
            )
        else:
            values.append(
                clarity * 0.25
                + grammar * 0.20
                + filler * 0.20
                + pace * 0.15
                + completeness * 0.20
            )
    return clamp_score(sum(values) / len(values))


def deterministic_feedback(interview, assessment):
    communication = assessment.communication_score
    technical = assessment.technical_score
    confidence = assessment.confidence_score
    strengths = []
    weaknesses = []

    if technical is not None and technical >= 70:
        strengths.append("Answers show relevant technical keyword coverage.")
    elif technical is not None:
        weaknesses.append("Technical answers need stronger accuracy and detail.")

    if communication is not None and communication >= 70:
        strengths.append("Responses demonstrate clear and structured communication.")
    elif communication is not None:
        weaknesses.append("Reduce filler words and strengthen response structure.")

    if confidence is not None and confidence >= 70:
        strengths.append(
            "Camera tracking indicates consistent face-centered framing."
        )
    elif confidence is not None:
        weaknesses.append(
            "Keep your face centered in the camera frame; this is a position indicator, not gaze or emotion detection."
        )

    if not strengths:
        strengths.append("The interview produced measurable response data.")
    return {
        "strengths": strengths,
        "weaknesses": weaknesses,
        "communication_suggestions": [
            "Pause briefly before answering instead of using filler words.",
            "Structure answers with context, action, and a clear outcome.",
        ],
        "technical_suggestions": [
            "Explain each technical decision and identify trade-offs.",
            "Support answers with concise examples from projects or experience.",
        ],
        "confidence_recommendations": [
            "Practice consistent camera-facing posture; this is an observable indicator, not a judgment of confidence.",
        ],
        "practice_recommendations": [
            "Complete one timed mock interview and review the answer transcripts.",
        ],
        "learning_resources": [
            "Django/REST interview preparation",
            "Behavioral STAR method practice",
            "Communication pacing exercises",
        ],
        "source": "deterministic",
        "disclaimer": (
            "Behavioral and communication indicators are limited practice "
            "signals, not definitive psychological or factual assessments."
        ),
    }


def recompute_assessment(interview, ai_consent=False):
    communication = calculate_communication_score(interview)
    confidence = calculate_confidence_score(interview)
    technical_answers = Answer.objects.filter(question__interview=interview)
    technical_values = [
        value
        for value in (
            calculate_technical_score(answer)
            for answer in technical_answers
        )
        if value is not None
    ]
    technical = (
        clamp_score(sum(technical_values) / len(technical_values))
        if technical_values
        else None
    )
    professionalism = calculate_professionalism_score(interview)

    behavioral_obs = {}
    if hasattr(interview, "behavioral_metrics"):
        behavioral_obs = interview.behavioral_metrics.observations or {}
    pronunciation_supported = CommunicationMetrics.objects.filter(
        answer__question__interview=interview,
        pronunciation_supported=True,
    ).exists()

    category_details = {
        "communication": {"weight": 0.30, "score": communication, "method": "deterministic_text_metrics"},
        "confidence": {
            "weight": 0.25,
            "score": confidence,
            "method": (
                "mediapipe_iris_and_expression"
                if behavioral_obs.get("eye_gaze_supported")
                else "framing_only_unavailable"
                if behavioral_obs.get("framing_only")
                else "camera_framing_and_hesitation_indicator"
            ),
        },
        "technical": {"weight": 0.30, "score": technical, "method": "answer_rubric_evaluation"},
        "professionalism": {"weight": 0.15, "score": professionalism, "method": "structure_and_time_heuristic"},
        "formula": "0.30*communication + 0.25*confidence + 0.30*technical + 0.15*professionalism",
        "emotion_recognition_supported": bool(behavioral_obs.get("emotion_recognition_supported")),
        "eye_gaze_supported": bool(behavioral_obs.get("eye_gaze_supported")),
        "pronunciation_supported": pronunciation_supported,
    }
    missing = [
        name
        for name in ("communication", "confidence", "technical", "professionalism")
        if category_details[name]["score"] is None
    ]

    overall = None
    if not missing:
        overall = clamp_score(
            communication * 0.30
            + confidence * 0.25
            + technical * 0.30
            + professionalism * 0.15
        )

    assessment, _ = InterviewAssessment.objects.update_or_create(
        interview=interview,
        defaults={
            "communication_score": communication,
            "confidence_score": confidence,
            "technical_score": technical,
            "professionalism_score": professionalism,
            "overall_score": overall,
            "rating": get_performance_rating(overall),
            "missing_data": missing,
            "category_details": category_details,
        },
    )

    feedback_data = deterministic_feedback(interview, assessment)
    if ai_consent and settings.GEMINI_API_KEY:
        try:
            result = generate_assessment_feedback(
                interview=interview,
                assessment=category_details,
                missing_data=missing,
                local_only=False,
            )
            if isinstance(result.data, dict):
                feedback_data = result.data
                feedback_data["source"] = result.source
        except Exception:
            feedback_data = deterministic_feedback(interview, assessment)
    has_pending_tasks = False
    if hasattr(interview, "background_tasks"):
        has_pending_tasks = interview.background_tasks.filter(
            status__in=["PENDING", "PROCESSING"]
        ).exists()
    is_preliminary = bool(missing) or has_pending_tasks

    AssessmentFeedback.objects.update_or_create(
        interview=interview,
        defaults={
            "strengths": feedback_data["strengths"],
            "weaknesses": feedback_data["weaknesses"],
            "communication_suggestions": feedback_data[
                "communication_suggestions"
            ],
            "technical_suggestions": feedback_data["technical_suggestions"],
            "confidence_recommendations": feedback_data[
                "confidence_recommendations"
            ],
            "practice_recommendations": feedback_data[
                "practice_recommendations"
            ],
            "learning_resources": feedback_data["learning_resources"],
            "source": feedback_data["source"],
            "is_preliminary": is_preliminary,
            "disclaimer": feedback_data["disclaimer"],
        },
    )

    if interview.status == interview.Status.COMPLETED and not has_pending_tasks:
        try:
            from .notification_service import notify_assessment_ready

            notify_assessment_ready(interview, assessment)
        except Exception:
            pass

    return assessment
