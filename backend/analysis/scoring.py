"""Calculate an interview score from recorded signals and rubric judgments."""

from dataclasses import dataclass, field
from math import fsum, isfinite

from . import scoring_config as config
from .score_signals import effective_weights, score_question_signals, signal, weighted_score


@dataclass(frozen=True)
class QuestionScoreInput:
    question_id: int
    status: str
    text: str = ''
    duration_seconds: float | None = None
    first_word_delay_seconds: float | None = None
    speaking_seconds: float | None = None
    recognition_confidence: float | None = None
    expected_topics: tuple[str, ...] = ()
    evaluation: dict = field(default_factory=dict)
    face_metrics: dict = field(default_factory=dict)


_SIGNAL_LABELS = {
    'pace': 'pace',
    'fillers': 'filler word',
    'clarity': 'speech recognition',
    'answer_length': 'answer length',
    'grammar': 'grammar',
    'hesitation': 'first-word delay',
    'speaking_continuity': 'speaking continuity',
    'eye_contact': 'experimental eye-contact',
    'facial_engagement': 'experimental facial engagement',
    'question_relevance': 'technical relevance',
    'time_management': 'time management',
    'response_organisation': 'response organisation',
    'professional_language': 'professional language',
}


def _score_question(question, question_seconds):
    if question.status == 'answered':
        metrics, sub_scores = score_question_signals(question, question_seconds)
    else:
        metrics = {}
        sub_scores = {
            'technical_relevance': {
                'question_relevance': signal(0, 'An unanswered question earns zero for technical relevance.', answered=False),
            },
            'professionalism': {
                'time_management': signal(
                    0, 'An unanswered question earns zero for time management.', answered=False,
                    time_left_seconds=0, question_seconds=question_seconds,
                ),
            },
        }
    omitted = {
        category: [name for name, sub_score in signals.items() if sub_score['score'] is None]
        for category, signals in sub_scores.items()
    }
    return {
        'question_id': question.question_id, 'status': question.status, 'metrics': metrics,
        'sub_scores': sub_scores, 'omitted_signals': {category: names for category, names in omitted.items() if names},
    }


def _average_signal(questions, category, name):
    values = []
    missing = []
    for question in questions:
        sub_score = question['sub_scores'].get(category, {}).get(name)
        if sub_score is None:
            continue
        item = {'question_id': question['question_id']}
        if sub_score['score'] is None:
            missing.append(item['question_id'])
        else:
            values.append({**item, 'score': sub_score['score']})

    explanation = (
        f'We averaged the {_SIGNAL_LABELS[name]} scores from {len(values)} questions.'
        if values else f'There were no usable {_SIGNAL_LABELS[name]} scores.'
    )
    score = fsum(item['score'] for item in values) / len(values) if values else None
    return signal(score, explanation, question_scores=values, missing_question_ids=missing)


def _etiquette(questions):
    answered = sum(question['status'] == 'answered' for question in questions)
    return signal(
        answered / len(questions) * config.PERCENT_MAX if questions else None,
        'This score is the share of questions answered.',
        answered_questions=answered, total_questions=len(questions),
    )


def _score_category(questions, category):
    weights = config.SUB_SCORE_WEIGHTS[category]
    sub_scores = {
        name: _etiquette(questions) if name == 'etiquette' else _average_signal(questions, category, name)
        for name in weights
    }
    scores = {name: sub_score['score'] for name, sub_score in sub_scores.items()}
    omitted = [name for name, score in scores.items() if score is None]
    adjusted_weights = effective_weights(scores, weights)
    for name, sub_score in sub_scores.items():
        sub_score['weight'] = weights[name]
        sub_score['effective_weight'] = adjusted_weights[name]
    return {
        'score': weighted_score(scores, weights), 'weight': config.CATEGORY_WEIGHTS[category],
        'sub_scores': sub_scores, 'omitted_signals': omitted,
    }


def _rating(rounded_score):
    return next(label for minimum, label in config.RATING_BANDS if rounded_score >= minimum)


def score_interview(questions, question_seconds):
    """Return scores, explanations and effective weights for a finished interview."""
    if not isfinite(question_seconds) or question_seconds <= 0:
        raise ValueError('Question time must be positive.')
    rows = [_score_question(question, question_seconds) for question in questions]
    categories = {name: _score_category(rows, name) for name in config.CATEGORY_WEIGHTS}
    scores = {name: category['score'] for name, category in categories.items()}
    omitted = [name for name, score in scores.items() if score is None]
    adjusted_weights = effective_weights(scores, config.CATEGORY_WEIGHTS)
    for name, category in categories.items():
        category['effective_weight'] = adjusted_weights[name]

    overall = weighted_score(scores, config.CATEGORY_WEIGHTS)
    if overall is None:
        rating = None
    else:
        overall = round(overall, config.SCORE_DECIMAL_PLACES)
        rating = _rating(overall)

    confidence_signals = categories['confidence']['sub_scores']
    technical_signals = (
        question['sub_scores']['technical_relevance'].get('ai_judgment') for question in rows
    )
    return {
        'score_version': config.SCORE_VERSION, 'overall_score': overall, 'rating': rating,
        'categories': categories, 'questions': rows, 'omitted_categories': omitted,
        'ai_used': any(judgment and judgment['score'] is not None for judgment in technical_signals),
        'vision_used': any(confidence_signals[name]['score'] is not None for name in ('eye_contact', 'facial_engagement')),
    }
