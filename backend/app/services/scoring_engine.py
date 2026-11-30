"""
SmartHire AI — Scoring Engine
Computes rubric-based evaluation metrics for completed interview sessions.

Scoring rubric (from project specification):
  Communication  : 30%
  Confidence     : 25%
  Technical      : 30%
  Professionalism: 15%

Rating bands:
  90-100 Excellent | 75-89 Good | 60-74 Average | 40-59 Needs Improvement | <40 Poor
"""

from typing import List, Dict, Any
import re
import math


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _word_count(text: str) -> int:
    return len(text.split()) if text else 0


def _sentence_count(text: str) -> int:
    if not text:
        return 0
    sentences = re.split(r'[.!?]+', text.strip())
    return max(len([s for s in sentences if s.strip()]), 1)


def _avg_sentence_length(text: str) -> float:
    wc = _word_count(text)
    sc = _sentence_count(text)
    return wc / sc if sc else 0


def _keyword_match_ratio(answer: str, expected_keywords: List[str]) -> float:
    """Return 0.0–1.0 ratio of expected keywords found in the answer."""
    if not expected_keywords or not answer:
        return 0.0
    answer_lower = answer.lower()
    matched = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)
    return matched / len(expected_keywords)


def _rating_label(score: float) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Average"
    if score >= 40:
        return "Needs Improvement"
    return "Poor"


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


# ---------------------------------------------------------------------------
# Per-question scoring helpers
# ---------------------------------------------------------------------------

def _score_technical_for_question(
    answer_text: str,
    expected_keywords: List[str],
) -> float:
    """Score 0-100 based on keyword coverage and answer depth."""
    if not answer_text or not answer_text.strip():
        return 0.0

    keyword_ratio = _keyword_match_ratio(answer_text, expected_keywords)
    keyword_score = keyword_ratio * 70  # up to 70 pts from keywords

    wc = _word_count(answer_text)
    # Depth bonus: answers with reasonable depth get up to 30 pts
    if wc >= 100:
        depth_score = 30.0
    elif wc >= 50:
        depth_score = 20.0
    elif wc >= 20:
        depth_score = 12.0
    else:
        depth_score = 5.0

    return _clamp(keyword_score + depth_score)


def _score_communication_for_question(answer_text: str) -> float:
    """Score 0-100 based on response length, vocabulary diversity, and sentence structure."""
    if not answer_text or not answer_text.strip():
        return 0.0

    wc = _word_count(answer_text)
    sc = _sentence_count(answer_text)
    avg_sl = _avg_sentence_length(answer_text)
    unique_words = len(set(answer_text.lower().split()))
    vocab_diversity = unique_words / wc if wc else 0

    # Length component (up to 35 pts)
    if wc >= 80:
        length_score = 35.0
    elif wc >= 40:
        length_score = 25.0
    elif wc >= 15:
        length_score = 15.0
    else:
        length_score = 5.0

    # Sentence structure (up to 35 pts) — optimal avg sentence length is 12-25 words
    if 12 <= avg_sl <= 25:
        structure_score = 35.0
    elif 8 <= avg_sl < 12 or 25 < avg_sl <= 35:
        structure_score = 25.0
    elif sc >= 2:
        structure_score = 15.0
    else:
        structure_score = 8.0

    # Vocabulary diversity (up to 30 pts)
    diversity_score = min(vocab_diversity * 50, 30.0)

    return _clamp(length_score + structure_score + diversity_score)


def _score_confidence_for_question(
    duration_seconds: int,
    time_limit: int,
    audio_present: bool,
    video_present: bool,
    answer_text: str,
) -> float:
    """Score 0-100 based on timing, AV presence, and answer completeness."""
    if not answer_text or not answer_text.strip():
        return 0.0

    # Time usage component (up to 40 pts)
    # Ideal: used 30-80% of allocated time
    if time_limit > 0 and duration_seconds > 0:
        usage_ratio = duration_seconds / time_limit
        if 0.25 <= usage_ratio <= 0.85:
            time_score = 40.0
        elif 0.15 <= usage_ratio < 0.25 or 0.85 < usage_ratio <= 1.0:
            time_score = 30.0
        elif usage_ratio < 0.15:
            time_score = 15.0  # Too quick = possibly unsure
        else:
            time_score = 20.0  # Exceeded time
    else:
        time_score = 20.0

    # AV presence component (up to 30 pts)
    av_score = 0.0
    if video_present:
        av_score += 15.0
    if audio_present:
        av_score += 15.0

    # Answer completion (up to 30 pts)
    wc = _word_count(answer_text)
    if wc >= 50:
        completion_score = 30.0
    elif wc >= 25:
        completion_score = 22.0
    elif wc >= 10:
        completion_score = 14.0
    else:
        completion_score = 5.0

    return _clamp(time_score + av_score + completion_score)


def _score_professionalism_for_question(
    duration_seconds: int,
    time_limit: int,
    answer_text: str,
) -> float:
    """Score 0-100 based on time management and response organization."""
    if not answer_text or not answer_text.strip():
        return 0.0

    # Time management (up to 40 pts)
    if time_limit > 0 and duration_seconds > 0:
        usage_ratio = duration_seconds / time_limit
        if 0.3 <= usage_ratio <= 0.9:
            time_score = 40.0
        elif usage_ratio < 0.3:
            time_score = 20.0
        else:
            time_score = 25.0
    else:
        time_score = 25.0

    # Response organization — multiple sentences suggests structured thinking (up to 35 pts)
    sc = _sentence_count(answer_text)
    if sc >= 4:
        org_score = 35.0
    elif sc >= 2:
        org_score = 25.0
    else:
        org_score = 12.0

    # Courtesy / filler word avoidance (up to 25 pts)
    filler_words = ["um", "uh", "like", "basically", "actually", "you know", "i mean"]
    answer_lower = answer_text.lower()
    filler_count = sum(answer_lower.count(fw) for fw in filler_words)
    if filler_count == 0:
        courtesy_score = 25.0
    elif filler_count <= 2:
        courtesy_score = 18.0
    elif filler_count <= 5:
        courtesy_score = 10.0
    else:
        courtesy_score = 5.0

    return _clamp(time_score + org_score + courtesy_score)


# ---------------------------------------------------------------------------
# Feedback generators
# ---------------------------------------------------------------------------

def _generate_strengths(
    tech_score: float,
    comm_score: float,
    conf_score: float,
    prof_score: float,
    per_question: List[Dict[str, Any]],
) -> List[str]:
    strengths = []
    if tech_score >= 75:
        strengths.append("Strong technical knowledge — demonstrated solid understanding of core concepts and industry-relevant keywords.")
    if comm_score >= 75:
        strengths.append("Excellent communication skills — answers were well-structured with clear and concise language.")
    if conf_score >= 75:
        strengths.append("High confidence level — maintained composure with appropriate response pacing and media engagement.")
    if prof_score >= 75:
        strengths.append("Professional demeanor — responses were organized, timely, and free of filler language.")

    # Check for standout individual questions
    high_q = [q for q in per_question if q.get("overall", 0) >= 85]
    if high_q:
        strengths.append(f"Exceptional performance on {len(high_q)} of {len(per_question)} questions with scores above 85%.")

    if not strengths:
        if tech_score >= 50 or comm_score >= 50:
            strengths.append("Shows foundational understanding — with targeted practice, scores can improve significantly.")
        else:
            strengths.append("Completed the interview session, demonstrating willingness to participate and improve.")

    return strengths


def _generate_weaknesses(
    tech_score: float,
    comm_score: float,
    conf_score: float,
    prof_score: float,
    per_question: List[Dict[str, Any]],
) -> List[str]:
    weaknesses = []
    if tech_score < 60:
        weaknesses.append("Technical depth needs improvement — several expected keywords and concepts were missing from responses.")
    if comm_score < 60:
        weaknesses.append("Communication clarity could be enhanced — consider structuring answers with clearer sentence flow and vocabulary.")
    if conf_score < 60:
        weaknesses.append("Confidence signals were low — ensure camera and microphone are active, and use the full allotted time thoughtfully.")
    if prof_score < 60:
        weaknesses.append("Professionalism can be strengthened — work on reducing filler words and improving answer organization.")

    low_q = [q for q in per_question if q.get("overall", 100) < 40]
    if low_q:
        weaknesses.append(f"Struggled on {len(low_q)} of {len(per_question)} questions — review those topic areas for deeper study.")

    if not weaknesses:
        weaknesses.append("No major weaknesses identified — continue refining edge-case knowledge and advanced problem-solving.")

    return weaknesses


def _generate_improvement_suggestions(
    tech_score: float,
    comm_score: float,
    conf_score: float,
    prof_score: float,
) -> List[str]:
    suggestions = []

    if tech_score < 75:
        suggestions.append("Review core technical concepts and practice articulating solutions using industry-standard terminology.")
        suggestions.append("Study common system design patterns, data structures, and framework-specific internals for your tech stack.")
    if comm_score < 75:
        suggestions.append("Practice mock interviews with a focus on the STAR method (Situation, Task, Action, Result) for structured answers.")
        suggestions.append("Read technical articles and explain concepts aloud to improve vocabulary and articulation speed.")
    if conf_score < 75:
        suggestions.append("Conduct practice sessions with camera and microphone enabled to build comfort with recorded interviews.")
        suggestions.append("Use the full time allocation — rushed answers signal uncertainty even when the content is correct.")
    if prof_score < 75:
        suggestions.append("Record yourself answering questions and review for filler words, pacing, and answer organization.")
        suggestions.append("Prepare a brief outline before answering each question to deliver organized, concise responses.")

    if not suggestions:
        suggestions.append("Continue practicing to maintain and sharpen your excellent interview performance.")
        suggestions.append("Explore advanced topics in your domain to stay ahead in senior-level interview rounds.")

    return suggestions


# ---------------------------------------------------------------------------
# Main scoring function
# ---------------------------------------------------------------------------

def compute_session_scores(
    questions: List[Dict[str, Any]],
    responses: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Compute rubric-based evaluation scores for a completed interview session.

    Args:
        questions: List of question dicts (each with 'id', 'expected_keywords', etc.)
        responses: List of response dicts (each with 'question_id', 'answer_text', etc.)

    Returns:
        Dict with communication_score, confidence_score, technical_score,
        professionalism_score, overall_score, strengths, weaknesses,
        improvement_suggestions, and detailed_metrics.
    """
    # Build a lookup from question_id -> response
    response_map: Dict[int, Dict[str, Any]] = {}
    for r in responses:
        response_map[r.get("question_id", -1)] = r

    per_question_metrics: List[Dict[str, Any]] = []
    tech_scores = []
    comm_scores = []
    conf_scores = []
    prof_scores = []

    for q in questions:
        q_id = q.get("id", 0)
        expected_kw = q.get("expected_keywords", [])
        time_limit = q.get("time_limit_seconds", 120)
        resp = response_map.get(q_id, {})

        answer_text = resp.get("answer_text", "") or ""
        duration = resp.get("duration_seconds", 0) or 0
        audio = resp.get("audio_present", False)
        video = resp.get("video_present", False)

        t_score = _score_technical_for_question(answer_text, expected_kw)
        c_score = _score_communication_for_question(answer_text)
        cn_score = _score_confidence_for_question(duration, time_limit, audio, video, answer_text)
        p_score = _score_professionalism_for_question(duration, time_limit, answer_text)

        q_overall = round(t_score * 0.30 + cn_score * 0.25 + c_score * 0.30 + p_score * 0.15, 1)

        metric = {
            "question_id": q_id,
            "question_text": q.get("question", ""),
            "category": q.get("category", ""),
            "answered": bool(answer_text.strip()),
            "technical_score": round(t_score, 1),
            "communication_score": round(c_score, 1),
            "confidence_score": round(cn_score, 1),
            "professionalism_score": round(p_score, 1),
            "overall": round(q_overall, 1),
            "keyword_match_ratio": round(_keyword_match_ratio(answer_text, expected_kw), 2),
            "word_count": _word_count(answer_text),
            "duration_seconds": duration,
            "rating": _rating_label(q_overall),
        }
        per_question_metrics.append(metric)
        tech_scores.append(t_score)
        comm_scores.append(c_score)
        conf_scores.append(cn_score)
        prof_scores.append(p_score)

    # Aggregate scores (average across questions, or 0 if none)
    n = len(questions) or 1
    avg_tech = round(sum(tech_scores) / n, 1) if tech_scores else 0.0
    avg_comm = round(sum(comm_scores) / n, 1) if comm_scores else 0.0
    avg_conf = round(sum(conf_scores) / n, 1) if conf_scores else 0.0
    avg_prof = round(sum(prof_scores) / n, 1) if prof_scores else 0.0

    # Weighted composite per the project rubric
    overall = round(
        avg_comm * 0.30 + avg_conf * 0.25 + avg_tech * 0.30 + avg_prof * 0.15,
        1
    )

    strengths = _generate_strengths(avg_tech, avg_comm, avg_conf, avg_prof, per_question_metrics)
    weaknesses = _generate_weaknesses(avg_tech, avg_comm, avg_conf, avg_prof, per_question_metrics)
    suggestions = _generate_improvement_suggestions(avg_tech, avg_comm, avg_conf, avg_prof)

    return {
        "communication_score": avg_comm,
        "confidence_score": avg_conf,
        "technical_score": avg_tech,
        "professionalism_score": avg_prof,
        "overall_score": overall,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvement_suggestions": suggestions,
        "detailed_metrics": {
            "per_question": per_question_metrics,
            "total_questions": len(questions),
            "total_answered": sum(1 for m in per_question_metrics if m["answered"]),
            "overall_rating": _rating_label(overall),
            "rubric_weights": {
                "communication": 0.30,
                "confidence": 0.25,
                "technical": 0.30,
                "professionalism": 0.15,
            },
        },
    }
