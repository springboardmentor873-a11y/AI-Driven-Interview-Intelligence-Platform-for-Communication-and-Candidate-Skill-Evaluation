"""Unit tests for Stage 4: 4-pillar weights, missing-data renormalization, and rubric."""

import pytest

from app.candidate.scoring_engine import (
    PILLAR_WEIGHTS,
    build_canonical_responses,
    compute_weighted_assessment,
    get_rating_label,
)


def _sample_m2_eval(tech: int = 80, comm: int = 80, rel: int = 80) -> dict:
    return {
        "overall_score": 80,
        "technical_proficiency": tech,
        "communication_and_clarity": comm,
        "problem_solving": 78,
        "relevance_and_depth": rel,
        "summary": "Solid technical answers.",
        "key_strengths": ["Clear architecture explanation."],
        "key_gaps": ["Could elaborate on caching edge cases."],
        "recommended_topics": ["Redis caching"],
        "next_steps": ["Practice load balancing scenarios."],
        "question_evaluations": [
            {
                "question_order": 1,
                "question": "Explain Redis caching.",
                "status": "answered",
                "score": 8,
                "what_went_well": "Covered cache-aside pattern.",
                "areas_for_improvement": "Discuss stampede prevention.",
                "suggestions": "Explain probabilistic early expiration.",
                "sample_strong_answer": "Cache-aside with TTL and distributed locking...",
            }
        ],
    }


def test_rating_rubric_boundaries():
    assert get_rating_label(None) == "Not assessed"
    assert get_rating_label(95) == "Excellent"
    assert get_rating_label(90) == "Excellent"
    assert get_rating_label(89) == "Good"
    assert get_rating_label(75) == "Good"
    assert get_rating_label(74) == "Average"
    assert get_rating_label(60) == "Average"
    assert get_rating_label(59) == "Needs Improvement"
    assert get_rating_label(40) == "Needs Improvement"
    assert get_rating_label(39) == "Poor"


def test_canonical_responses_keep_typed_and_transcript_separate():
    questions = [
        {"question_order": 1, "question_text": "Q1"},
        {"question_order": 2, "question_text": "Q2"},
        {"question_order": 3, "question_text": "Q3"},
    ]
    responses = [
        {
            "question_order": 1,
            "answer": "Typed notes on Redis.",
            "audio_transcript": "Spoken transcript about Redis.",
            "audio_duration_seconds": 20,
        },
        {
            "question_order": 2,
            "answer": "Same answer",
            "audio_transcript": "Same answer",
            "audio_duration_seconds": 10,
        },
        {
            "question_order": 3,
            "answer": "",
            "audio_transcript": "Only spoken answer.",
            "audio_duration_seconds": 15,
        },
    ]
    canon = build_canonical_responses(questions, responses)
    assert canon[0]["primary_response_source"] == "combined"
    assert "Typed notes on Redis." in canon[0]["answer"]
    assert "Spoken transcript about Redis." in canon[0]["answer"]
    assert canon[0]["typed_answer"] == "Typed notes on Redis."
    assert canon[0]["audio_transcript"] == "Spoken transcript about Redis."

    assert canon[1]["primary_response_source"] == "combined_deduplicated"
    assert canon[1]["answer"] == "Same answer"

    assert canon[2]["primary_response_source"] == "transcript"
    assert canon[2]["typed_answer"] == ""
    assert canon[2]["audio_transcript"] == "Only spoken answer."


def test_weighted_assessment_all_four_pillars_exact_formula():
    questions = [{"question_order": 1, "question_text": "Explain Redis caching."}]
    canon = build_canonical_responses(
        questions,
        [
            {
                "question_order": 1,
                "answer": "Cache-aside uses Redis.",
                "audio_transcript": "Um we use Redis TTL.",
                "audio_duration_seconds": 25,
            }
        ],
    )
    speech_metrics = {
        "status": "completed",
        "transcribed_question_count": 1,
        "total_spoken_words": 55,
        "total_fillers": 1,
        "filler_rate_percent": 1.82,
        "per_filler_counts": {"um": 1},
        "average_wpm": 132.0,
        "average_clarity_score": 86,
        "average_grammar_score": 88,
        "average_completeness_score": 84,
        "average_professional_tone_score": 90,
        "grammar_observations": ["Phrasing is concise and grammatically clean."],
    }
    vision_metrics = {
        "status": "completed",
        "total_frames": 5,
        "valid_observation_frames": 5,
        "face_visibility_percentage": 100.0,
        "eye_contact_percentage": 85.0,
        "facial_engagement_score": 82,
        "dominant_observable_expression": "attentive_neutral",
    }

    res = compute_weighted_assessment(
        questions=questions,
        canonical_responses=canon,
        base_evaluation=_sample_m2_eval(tech=80, comm=80, rel=80),
        speech_metrics=speech_metrics,
        vision_metrics=vision_metrics,
    )

    pillars = res["pillar_scores"]
    assert all(pillars[k] is not None for k in PILLAR_WEIGHTS)
    expected_overall = round(
        pillars["communication"] * 0.30
        + pillars["confidence"] * 0.25
        + pillars["technical_relevance"] * 0.30
        + pillars["professionalism"] * 0.15
    )
    assert res["overall_score"] == expected_overall
    assert res["scoring_breakdown"]["is_complete_assessment"] is True
    assert res["scoring_breakdown"]["available_weight_coverage"] == 1.0
    assert res["scoring_breakdown"]["effective_weights"] == PILLAR_WEIGHTS
    assert res["rating_label"] == get_rating_label(expected_overall)
    assert res["question_evaluations"][0]["submitted_answer"] == "Cache-aside uses Redis."
    assert res["question_evaluations"][0]["audio_transcript"] == "Um we use Redis TTL."


def test_weighted_assessment_renormalizes_when_confidence_unavailable():
    questions = [{"question_order": 1, "question_text": "Explain Redis caching."}]
    canon = build_canonical_responses(
        questions,
        [{"question_order": 1, "answer": "Typed answer only."}],
    )
    res = compute_weighted_assessment(
        questions=questions,
        canonical_responses=canon,
        base_evaluation=_sample_m2_eval(tech=80, comm=80, rel=80),
        speech_metrics=None,
        vision_metrics=None,
    )

    assert res["pillar_scores"]["confidence"] is None
    bd = res["scoring_breakdown"]
    assert bd["is_complete_assessment"] is False
    assert bd["assessment_completeness"] == "partial_written_only"
    assert bd["available_weight_coverage"] == 0.75
    assert bd["effective_weights"]["confidence"] == 0.0
    assert bd["effective_weights"]["communication"] == pytest.approx(0.4, abs=1e-4)
    assert bd["effective_weights"]["technical_relevance"] == pytest.approx(0.4, abs=1e-4)
    assert bd["effective_weights"]["professionalism"] == pytest.approx(0.2, abs=1e-4)
    assert "Unavailable" in res["monitoring_feedback"]["eye_contact_observations"]
    assert "Unavailable" in res["monitoring_feedback"]["filler_word_observations"]


def test_weighted_assessment_zero_answers_stays_not_assessed():
    questions = [{"question_order": 1, "question_text": "Q1"}]
    canon = build_canonical_responses(questions, [{"question_order": 1, "answer": ""}])
    res = compute_weighted_assessment(
        questions=questions,
        canonical_responses=canon,
        base_evaluation=_sample_m2_eval(),
    )
    assert res["overall_score"] is None
    assert res["rating_label"] == "Not assessed"
    assert res["scoring_breakdown"]["assessment_completeness"] == "unassessed_no_answers"
