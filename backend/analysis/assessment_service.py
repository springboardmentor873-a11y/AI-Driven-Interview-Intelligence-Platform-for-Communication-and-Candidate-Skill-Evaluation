"""Reserve, calculate, and save an assessment for a finished interview."""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from interviews.lifecycle import question_status
from interviews.models import Assessment, InterviewSession
from .ai_evaluation import evaluate_answers, evaluation_input, save_answer_evaluations
from .feedback import generate_feedback
from .scoring import QuestionScoreInput, score_interview
from .scoring_config import ASSESSMENT_PENDING_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)
_ELIGIBLE = {InterviewSession.Status.COMPLETED, InterviewSession.Status.ABANDONED}


class InterviewNotAssessable(Exception):
    pass


def _own_answer(question, session):
    answer = getattr(question, 'answer', None)
    return answer if answer is not None and answer.candidate_id == session.candidate_id else None


def reserve_assessment(session):
    """Reserve the assessment while the caller holds the interview row lock."""
    assessment = Assessment.objects.filter(session=session).first()
    ready = assessment is not None and assessment.status == Assessment.Status.READY
    if ready and session.status == InterviewSession.Status.ASSESSED:
        return assessment, None
    if session.status not in _ELIGIBLE:
        raise InterviewNotAssessable('Finish the interview before requesting an assessment.')

    questions = list(session.questions.select_related('answer'))
    if not any(_own_answer(question, session) is not None for question in questions):
        raise InterviewNotAssessable('An assessment needs at least one answer.')
    if ready:
        session.status = InterviewSession.Status.ASSESSED
        session.save(update_fields=['status'])
        return assessment, None

    now = timezone.now()
    if assessment is None:
        assessment = Assessment.objects.create(session=session, processing_started_at=now)
    else:
        cutoff = now - timedelta(seconds=ASSESSMENT_PENDING_TIMEOUT_SECONDS)
        if (
            assessment.status == Assessment.Status.PENDING
            and assessment.processing_started_at is not None
            and assessment.processing_started_at > cutoff
        ):
            return assessment, None
        assessment.status = Assessment.Status.PENDING
        assessment.processing_started_at = now
        assessment.save(update_fields=['status', 'processing_started_at'])
    return assessment, questions


def _assessment_values(session, questions, answers, evaluations):
    finished_at = session.ended_at or timezone.now()
    inputs = []
    for question in questions:
        answer = answers.get(question.pk)
        if answer is None:
            status = 'unanswered' if getattr(question, 'answer', None) else question_status(question, finished_at)
            inputs.append(QuestionScoreInput(question.pk, 'unanswered' if status == 'active' else status))
            continue
        payload = evaluation_input(answer)
        inputs.append(QuestionScoreInput(
            question.pk, 'answered', text=payload['answer'],
            duration_seconds=answer.duration_seconds, first_word_delay_seconds=answer.first_word_delay_seconds,
            speaking_seconds=answer.speaking_seconds, recognition_confidence=answer.recognition_confidence,
            expected_topics=tuple(payload['rubric']['expected_topics']),
            evaluation=evaluations[question.pk], face_metrics=answer.face_metrics,
        ))

    scoring = score_interview(inputs, settings.INTERVIEW_QUESTION_SECONDS)
    feedback, feedback_model = generate_feedback(scoring, evaluations)
    categories = scoring['categories']
    question_rows = []
    for question, row, scored_input in zip(questions, scoring['questions'], inputs, strict=True):
        evaluation = evaluations.get(question.pk, {})
        question_rows.append({
            **row, 'question_text': question.question_text, 'order_no': question.order_no,
            'answer_text': scored_input.text, 'ai_used': evaluation.get('ai_used', False),
            'evidence': evaluation.get('evidence', []), 'improvements': evaluation.get('improvements', []),
        })

    evaluation_model = next((value['ai_model'] for value in evaluations.values() if value['ai_used']), '')
    return {
        'communication': categories['communication']['score'],
        'confidence_indicator': categories['confidence']['score'],
        'technical_relevance': categories['technical_relevance']['score'],
        'professionalism': categories['professionalism']['score'],
        'overall_score': scoring['overall_score'], 'rating': scoring['rating'],
        'score_version': scoring['score_version'], 'feedback': feedback,
        'ai_used': scoring['ai_used'] or bool(feedback_model), 'ai_model': feedback_model or evaluation_model,
        'vision_used': scoring['vision_used'],
        'details': {
            'categories': categories, 'questions': question_rows, 'omitted_categories': scoring['omitted_categories'],
            'feedback_ai_used': bool(feedback_model),
        },
    }


def run_assessment(assessment, session, questions):
    started_at = assessment.processing_started_at
    try:
        answers = {}
        for question in questions:
            answer = _own_answer(question, session)
            if answer is not None:
                answers[question.pk] = answer
        evaluations = evaluate_answers(answers.values())
        values = _assessment_values(session, questions, answers, evaluations)
        with transaction.atomic():
            locked_session = InterviewSession.objects.select_for_update().filter(pk=session.pk).first()
            current = Assessment.objects.filter(pk=assessment.pk).first()
            if locked_session is None or current is None:
                return None
            # A stopped request can be retried; only the current request may save.
            if current.status != Assessment.Status.PENDING or current.processing_started_at != started_at:
                return current
            save_answer_evaluations(answers.values(), evaluations)
            for name, value in values.items():
                setattr(current, name, value)
            current.status = Assessment.Status.READY
            current.processing_started_at = None
            current.save(update_fields=[*values, 'status', 'processing_started_at'])
            locked_session.status = InterviewSession.Status.ASSESSED
            locked_session.save(update_fields=['status'])
        return current
    except Exception as exc:
        logger.error('Assessment failed (%s).', type(exc).__name__)
        Assessment.objects.filter(
            pk=assessment.pk, status=Assessment.Status.PENDING, processing_started_at=started_at,
        ).update(status=Assessment.Status.FAILED, processing_started_at=None)
        return Assessment.objects.filter(pk=assessment.pk).first()
