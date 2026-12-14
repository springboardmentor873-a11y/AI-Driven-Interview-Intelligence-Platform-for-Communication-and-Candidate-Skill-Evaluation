"""Per-question scoring formulas and their explanations."""

from math import fsum, isfinite

from . import scoring_config as config
from .speech_metrics import (
    filler_rate,
    normalised_words,
    sentence_count,
    topic_coverage,
    word_count,
    words_per_minute,
)


def signal(score, explanation, **inputs):
    return {'score': score, 'explanation': explanation, 'inputs': inputs}


def weighted_score(scores, weights):
    available = {name: value for name, value in scores.items() if value is not None}
    total_weight = sum(weights[name] for name in available)
    if not total_weight:
        return None
    return fsum(value * weights[name] for name, value in available.items()) / total_weight


def effective_weights(scores, weights):
    available_weight = sum(weights[name] for name, score in scores.items() if score is not None)
    return {
        name: weights[name] / available_weight * config.PERCENT_MAX if score is not None else 0
        for name, score in scores.items()
    }


def _number(value, maximum=None):
    if type(value) not in (int, float) or (type(value) is float and not isfinite(value)) or value < 0:
        return None
    return value if maximum is None or value <= maximum else None


def _ai_number(evaluation, name):
    if evaluation.get('ai_used') is True:
        return _number(evaluation.get(name), config.PERCENT_MAX)
    return None


def _bounded(score):
    return max(0, min(config.PERCENT_MAX, score))


def _pace(pace, speaking, duration):
    score = None
    if pace is not None:
        distance = max(config.PACE_MIN_WPM - pace, pace - config.PACE_MAX_WPM, 0)
        score = _bounded(config.PERCENT_MAX - distance * config.PACE_PENALTY_PER_WPM)
    return signal(
        score,
        'Pace loses points for each word per minute outside the target range.' if score is not None
        else 'Pace needs answer text and a positive duration.',
        words_per_minute=pace, speaking_seconds=speaking, duration_seconds=duration,
        target_min=config.PACE_MIN_WPM, target_max=config.PACE_MAX_WPM,
        penalty_per_word_per_minute=config.PACE_PENALTY_PER_WPM,
    )


def _communication(question, words, pace, fillers, speaking, duration):
    clarity = _number(question.recognition_confidence, config.RECOGNITION_CONFIDENCE_MAX)
    grammar = _ai_number(question.evaluation, 'grammar_score')
    return {
        'pace': _pace(pace, speaking, duration),
        'fillers': signal(
            _bounded(config.PERCENT_MAX - fillers * config.FILLER_PENALTY_PER_100_WORDS) if words else None,
            'Each filler per 100 words reduces this score.' if words else 'Filler scoring needs answer text.',
            fillers_per_100_words=fillers, word_count=words,
            penalty_per_filler=config.FILLER_PENALTY_PER_100_WORDS,
        ),
        'clarity': signal(
            clarity * config.PERCENT_MAX if clarity is not None else None,
            'This score is the speech recogniser’s confidence as a percentage.' if clarity is not None
            else 'The speech recogniser supplied no confidence value.',
            recognition_confidence=clarity,
        ),
        'answer_length': signal(
            _bounded(words / config.FULL_LENGTH_WORDS * config.PERCENT_MAX) if words else None,
            'Answer length earns points in proportion to the word target.' if words else 'Length scoring needs answer text.',
            word_count=words, target_words=config.FULL_LENGTH_WORDS,
        ),
        'grammar': signal(
            grammar, 'This score uses the AI grammar judgment.' if grammar is not None
            else 'An AI grammar judgment was unavailable.',
            grammar_judgment=grammar,
        ),
    }


def _confidence(question, speaking, duration):
    delay = _number(question.first_word_delay_seconds)
    hesitation = None
    if delay is not None:
        span = config.HESITATION_ZERO_SCORE_SECONDS - config.HESITATION_FULL_SCORE_SECONDS
        hesitation = _bounded((config.HESITATION_ZERO_SCORE_SECONDS - delay) / span * config.PERCENT_MAX)
    continuity = speaking / duration if speaking is not None and duration else None
    frames = question.face_metrics.get('frames_analysed')
    has_frames = type(frames) is int and 0 < frames <= config.MAX_FACE_FRAMES
    eyes = _number(question.face_metrics.get('eye_contact_percent'), config.PERCENT_MAX) if has_frames else None
    engagement = _number(question.face_metrics.get('engagement_score'), config.PERCENT_MAX) if has_frames else None
    return {
        'hesitation': signal(
            hesitation, 'This score falls as the delay before the first recognised word increases.' if hesitation is not None
            else 'The browser supplied no first-word delay.',
            first_word_delay_seconds=delay, full_score_seconds=config.HESITATION_FULL_SCORE_SECONDS,
            zero_score_seconds=config.HESITATION_ZERO_SCORE_SECONDS,
        ),
        'speaking_continuity': signal(
            _bounded(continuity / config.CONTINUITY_FULL_SCORE_SHARE * config.PERCENT_MAX)
            if continuity is not None else None,
            'This score uses the share of answer time spent speaking.' if continuity is not None
            else 'Speaking continuity needs speaking time and a positive answer duration.',
            speaking_seconds=speaking, duration_seconds=duration, speaking_share=continuity,
            full_score_share=config.CONTINUITY_FULL_SCORE_SHARE,
        ),
        'eye_contact': signal(
            eyes, 'This experimental score uses the camera’s estimate of looking toward the camera.' if eyes is not None
            else 'An experimental eye-contact estimate was unavailable.',
            eye_contact_percent=eyes, frames_analysed=frames if has_frames else None,
        ),
        'facial_engagement': signal(
            engagement,
            'This experimental score uses the browser’s facial movement indicator.' if engagement is not None
            else 'An experimental facial movement indicator was unavailable.',
            engagement_score=engagement, frames_analysed=frames if has_frames else None,
        ),
    }


def _technical_relevance(question, coverage, words):
    judgments = {name: _ai_number(question.evaluation, name) for name in ('relevance', 'accuracy', 'completeness')}
    ai_average = fsum(judgments.values()) / len(judgments) if None not in judgments.values() else None
    covered = len(coverage['covered_topics'])
    total = covered + len(coverage['missing_topics'])
    coverage_score = covered / total * config.PERCENT_MAX if words and total else None
    scores = {'ai_judgment': ai_average, 'topic_coverage': coverage_score}
    score = weighted_score(scores, config.TECHNICAL_SIGNAL_WEIGHTS)
    return {
        'ai_judgment': signal(
            ai_average, 'This is the mean AI rubric judgment for relevance, accuracy, and completeness.'
            if ai_average is not None else 'AI rubric judgments were unavailable.',
            **judgments,
        ),
        'topic_coverage': signal(
            coverage_score, 'This score is the percentage of expected topics matched by keywords.'
            if coverage_score is not None else 'Topic coverage needs answer text and expected topics.',
            covered_topic_count=covered, expected_topic_count=total,
        ),
        'question_relevance': signal(
            score, 'This score combines the rubric judgments and keyword coverage that were available.'
            if score is not None else 'This answer had no usable technical relevance signals.',
            **scores, weights=dict(config.TECHNICAL_SIGNAL_WEIGHTS),
            effective_weights=effective_weights(scores, config.TECHNICAL_SIGNAL_WEIGHTS),
        ),
    }


def _professionalism(question, duration, question_seconds, words, sentences):
    remaining = max(0, question_seconds - duration) if duration is not None else None
    clarity = _ai_number(question.evaluation, 'clarity')
    organisation = clarity
    if organisation is None and words:
        organised = sentences >= config.ORGANISATION_MIN_SENTENCES and words >= config.ORGANISATION_MIN_WORDS
        organisation = config.PERCENT_MAX if organised else 0
    flagged_count = sum(word in config.PROFESSIONAL_LANGUAGE_WORDS for word in normalised_words(question.text))
    return {
        'time_management': signal(
            _bounded(remaining / question_seconds * config.PERCENT_MAX) if remaining is not None else None,
            'This score is the percentage of question time left when the answer was saved.' if remaining is not None
            else 'The server supplied no answer duration.',
            duration_seconds=duration, time_left_seconds=remaining, question_seconds=question_seconds,
        ),
        'response_organisation': signal(
            organisation,
            'This score uses the AI clarity judgment.' if clarity is not None
            else 'This answer earns full points when it meets both the word and sentence targets.' if words
            else 'Response organisation needs answer text or an AI clarity judgment.',
            ai_clarity=clarity, word_count=words, sentence_count=sentences,
            target_words=config.ORGANISATION_MIN_WORDS, target_sentences=config.ORGANISATION_MIN_SENTENCES,
        ),
        'professional_language': signal(
            _bounded(config.PERCENT_MAX - flagged_count * config.PROFESSIONAL_LANGUAGE_PENALTY) if words else None,
            'This score deducts points for each occurrence of a word on the language list.' if words
            else 'Professional language scoring needs answer text.',
            flagged_word_count=flagged_count, word_count=words, penalty_per_word=config.PROFESSIONAL_LANGUAGE_PENALTY,
        ),
    }


def score_question_signals(question, question_seconds):
    words = word_count(question.text)
    sentences = sentence_count(question.text)
    speaking = _number(question.speaking_seconds)
    duration = _number(question.duration_seconds)
    pace = words_per_minute(question.text, speaking, duration) if words else None
    fillers = filler_rate(question.text) if words else None
    coverage = topic_coverage(question.text, question.expected_topics)
    return {
        'word_count': words, 'sentence_count': sentences, 'words_per_minute': pace,
        'fillers_per_100_words': fillers, **coverage,
    }, {
        'communication': _communication(question, words, pace, fillers, speaking, duration),
        'confidence': _confidence(question, speaking, duration),
        'technical_relevance': _technical_relevance(question, coverage, words),
        'professionalism': _professionalism(question, duration, question_seconds, words, sentences),
    }
