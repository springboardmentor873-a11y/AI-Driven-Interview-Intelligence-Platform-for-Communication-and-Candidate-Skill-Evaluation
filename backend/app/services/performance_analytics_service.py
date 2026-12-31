import json
import re
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.interview import (
    InterviewSession,
    InterviewAnswer,
    QuestionAnswerEvaluation,
    FillerWordAnalysis,
    VocalEmotionAnalysis,
)
from app.services.filler_word_service import FillerWordDetectionService

WEIGHTS_5_PILLAR = {
    "technical_knowledge": 0.30,
    "communication_skills": 0.25,
    "problem_solving": 0.20,
    "confidence_professionalism": 0.15,
    "answer_relevance": 0.10,
}


def _rating(score: float) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Average"
    if score >= 40:
        return "Needs Improvement"
    return "Poor"


def _round1(val: float) -> float:
    return round(max(0.0, min(100.0, float(val))), 1)


def _jload(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _compute_repetition_ratio(text: str) -> float:
    """Measures percentage of repeated content words (excluding short stopwords)."""
    words = [w for w in re.findall(r"\b[a-z]{4,}\b", (text or "").lower())]
    if len(words) < 10:
        return 0.0
    counts = Counter(words)
    repeated = sum(c - 1 for c in counts.values() if c > 2)
    return round((repeated / len(words)) * 100.0, 1)


class PerformanceAnalyticsService:
    """
    Computes the 5-category Performance Analytics report from ACTUAL completed mock interviews:
      1. Technical Knowledge (30%)
      2. Communication Skills (25%)
      3. Problem-Solving Ability (20%)
      4. Confidence & Professionalism (15%) — strictly speech-based when available
      5. Answer Relevance (10%)

    Never generates random scores or infers psychological confidence from facial appearance or text alone.
    """

    @classmethod
    def build_candidate_report(cls, db: Session, user_id: str) -> Dict[str, Any]:
        completed_sessions = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.user_id == user_id,
                InterviewSession.status == "completed",
            )
            .order_by(InterviewSession.created_at.desc())
            .all()
        )

        if not completed_sessions:
            return {
                "data_complete": False,
                "status_message": "Analysis incomplete: No completed mock interviews found yet. Complete at least one mock interview to view your performance analytics.",
                "completed_interviews": 0,
                "weights": WEIGHTS_5_PILLAR,
                "overall": None,
                "technical": None,
                "communication": None,
                "problem_solving": None,
                "confidence": None,
                "recommendations": [],
            }

        session_ids = [s.id for s in completed_sessions]
        q_evals = (
            db.query(QuestionAnswerEvaluation)
            .filter(QuestionAnswerEvaluation.session_id.in_(session_ids))
            .order_by(QuestionAnswerEvaluation.created_at.asc())
            .all()
        )
        answers = (
            db.query(InterviewAnswer)
            .filter(InterviewAnswer.session_id.in_(session_ids))
            .all()
        )
        vocal_rows = (
            db.query(VocalEmotionAnalysis)
            .filter(
                VocalEmotionAnalysis.session_id.in_(session_ids),
                VocalEmotionAnalysis.consent_granted == 1,
            )
            .all()
        )
        filler_rows = (
            db.query(FillerWordAnalysis)
            .filter(FillerWordAnalysis.session_id.in_(session_ids))
            .all()
        )

        if not q_evals and not answers:
            return {
                "data_complete": False,
                "status_message": "Analysis incomplete: Completed interview sessions do not yet have evaluated answers. Run answer evaluation first.",
                "completed_interviews": len(completed_sessions),
                "weights": WEIGHTS_5_PILLAR,
                "overall": None,
                "technical": None,
                "communication": None,
                "problem_solving": None,
                "confidence": None,
                "recommendations": [],
            }

        # Question-wise status counts & criteria aggregation
        status_counts = {"Correct": 0, "Partially Correct": 0, "Incorrect": 0, "Unanswered": 0}
        tech_vals: List[float] = []
        concept_vals: List[float] = []
        rel_vals: List[float] = []
        expl_vals: List[float] = []
        comp_vals: List[float] = []
        ps_vals: List[float] = []

        topic_scores: Dict[str, List[float]] = defaultdict(list)
        misunderstood_concepts: List[str] = []
        revision_areas: List[str] = []
        weak_recommendations: List[str] = []
        all_transcripts: List[str] = []

        for qe in q_evals:
            st = qe.evaluation_status or "Unanswered"
            status_counts[st] = status_counts.get(st, 0) + 1
            cs = _jload(qe.criteria_scores, {})

            # Scale 0-10 criteria scores to 0-100
            tech_vals.append(float(cs.get("technical_correctness", 0.0)) * 10.0)
            concept_vals.append(float(cs.get("conceptual_understanding", 0.0)) * 10.0)
            rel_vals.append(float(cs.get("answer_relevance", 0.0)) * 10.0)
            expl_vals.append(float(cs.get("explanation_quality", 0.0)) * 10.0)
            comp_vals.append(float(cs.get("completeness", 0.0)) * 10.0)
            ps_vals.append(float(cs.get("problem_solving", 0.0)) * 10.0)

            topic = qe.related_skill or qe.category or "General"
            topic_scores[topic].append(float(qe.score_out_of_10) * 10.0)

            if (qe.candidate_answer or "").strip():
                all_transcripts.append(qe.candidate_answer.strip())

            for m in _jload(qe.technical_mistakes, []):
                if m and m not in misunderstood_concepts:
                    misunderstood_concepts.append(f"[{topic}] {m}")

            if qe.score_out_of_10 < 7.0:
                if topic not in revision_areas:
                    revision_areas.append(topic)
                for sug in _jload(qe.improvement_suggestions, [])[:2]:
                    entry = f"[{topic}] {sug}"
                    if entry not in weak_recommendations:
                        weak_recommendations.append(entry)

        # Fallback to InterviewAnswer transcripts if q_evals was empty
        if not all_transcripts:
            all_transcripts = [a.transcript.strip() for a in answers if (a.transcript or "").strip()]

        # A. Overall question metrics
        total_questions = len(q_evals) if q_evals else len(answers)

        # B. Technical Knowledge (30%)
        avg_tech = _round1(sum(tech_vals) / len(tech_vals)) if tech_vals else 0.0
        avg_concept = _round1(sum(concept_vals) / len(concept_vals)) if concept_vals else 0.0
        technical_score = _round1(avg_tech * 0.6 + avg_concept * 0.4)

        strong_topics = [
            {"topic": t, "score": _round1(sum(vals) / len(vals))}
            for t, vals in topic_scores.items()
            if (sum(vals) / len(vals)) >= 75.0
        ]
        weak_topics = [
            {"topic": t, "score": _round1(sum(vals) / len(vals))}
            for t, vals in topic_scores.items()
            if (sum(vals) / len(vals)) < 60.0
        ]
        strong_topics.sort(key=lambda x: -x["score"])
        weak_topics.sort(key=lambda x: x["score"])

        # C. Communication Skills (25%)
        combined_text = " ".join(all_transcripts)
        total_words = len(re.findall(r"\b\w+\b", combined_text))
        clarity_score = _round1(sum(expl_vals) / len(expl_vals)) if expl_vals else 0.0
        repetition_pct = _compute_repetition_ratio(combined_text)

        # Filler words measured ONLY from actual transcript/DB filler analyses
        filler_data_available = False
        filler_count = 0
        filler_pct = 0.0
        if filler_rows:
            filler_data_available = True
            filler_count = sum(int(f.total_filler_words or 0) for f in filler_rows)
            f_words = sum(int(f.total_words or 0) for f in filler_rows)
            filler_pct = round((filler_count / max(1, f_words)) * 100.0, 2)
        elif total_words >= 10:
            filler_data_available = True
            fw = FillerWordDetectionService.analyze_text(combined_text, max(30.0, total_words * 0.45))
            filler_count = int(fw["total_filler_words"])
            filler_pct = float(fw["filler_percentage"])

        # Grammar / language quality heuristic based on sentence structure & repetition
        sentences = [s.strip() for s in re.split(r"[.!?]+", combined_text) if s.strip()]
        grammar_quality = _round1(
            max(30.0, min(95.0, clarity_score - (repetition_pct * 1.2)))
        ) if combined_text else 0.0

        filler_penalty = min(30.0, filler_pct * 4.0) if filler_data_available else 0.0
        communication_score = _round1(max(0.0, (clarity_score * 0.55 + grammar_quality * 0.45) - filler_penalty))

        # D. Problem-Solving Ability (20%)
        avg_ps = _round1(sum(ps_vals) / len(ps_vals)) if ps_vals else 0.0
        avg_comp = _round1(sum(comp_vals) / len(comp_vals)) if comp_vals else 0.0
        problem_solving_score = _round1(avg_ps * 0.65 + avg_comp * 0.35)

        complex_q_vals = [
            float(qe.score_out_of_10) * 10.0
            for qe in q_evals
            if (qe.difficulty or "").lower() in ("intermediate", "advanced", "senior", "hard", "lead")
        ]
        complex_handling_score = _round1(sum(complex_q_vals) / len(complex_q_vals)) if complex_q_vals else None

        # E. Confidence & Professionalism (15%) — STRICTLY speech-based when available
        speech_data_available = len(vocal_rows) > 0
        if speech_data_available:
            conf_indicator = _round1(sum(float(v.speaking_confidence_indicator or 0.0) for v in vocal_rows) / len(vocal_rows))
            consistency_score = _round1(sum(float(v.speaking_consistency_score or 0.0) for v in vocal_rows) / len(vocal_rows))
            silence_ratio = round(sum(float(v.silence_ratio or 0.0) for v in vocal_rows) / len(vocal_rows), 2)
            hesitation_note = (
                "Low hesitation detected." if silence_ratio < 0.25
                else ("Moderate pauses detected." if silence_ratio < 0.45 else "Frequent pauses/hesitation detected.")
            )
            confidence_score: Optional[float] = _round1(conf_indicator * 0.55 + consistency_score * 0.45)
            confidence_section = {
                "speech_data_available": True,
                "score": confidence_score,
                "speaking_confidence_indicator": conf_indicator,
                "speaking_consistency": consistency_score,
                "response_hesitation_silence_ratio": silence_ratio,
                "hesitation_summary": hesitation_note,
                "disclaimer": "Based strictly on consented speech telemetry. Estimates are coaching indicators only, not factual psychological assessments.",
            }
        else:
            confidence_score = None
            confidence_section = {
                "speech_data_available": False,
                "score": None,
                "speaking_confidence_indicator": None,
                "speaking_consistency": None,
                "response_hesitation_silence_ratio": None,
                "hesitation_summary": "Speech telemetry unavailable.",
                "disclaimer": "Insufficient speech data. SmartHire AI does not infer psychological confidence from facial appearance or text alone.",
            }

        # Answer Relevance (10%)
        relevance_score = _round1(sum(rel_vals) / len(rel_vals)) if rel_vals else 0.0

        # Overall weighted score (exact 30/25/20/15/10 when all 5 pillars available;
        # cleanly renormalizes across the 4 measured pillars if speech telemetry is absent)
        if confidence_score is not None:
            overall_score = _round1(
                technical_score * 0.30
                + communication_score * 0.25
                + problem_solving_score * 0.20
                + confidence_score * 0.15
                + relevance_score * 0.10
            )
            data_complete = True
            incomplete_notice = None
        else:
            active_w_sum = 0.30 + 0.25 + 0.20 + 0.10  # 0.85
            overall_score = _round1(
                (
                    technical_score * 0.30
                    + communication_score * 0.25
                    + problem_solving_score * 0.20
                    + relevance_score * 0.10
                ) / active_w_sum
            )
            data_complete = False
            incomplete_notice = (
                "Speech-based confidence telemetry is unavailable for these sessions; "
                "overall score is calculated from the 4 measured pillars (Technical, Communication, Problem-Solving, Relevance) "
                "and renormalized to 100."
            )

        # Session-level overview stats, trend, and recent history (from real completed sessions)
        session_scores_map: Dict[str, List[float]] = defaultdict(list)
        for qe in q_evals:
            session_scores_map[qe.session_id].append(float(qe.score_out_of_10) * 10.0)

        recent_history: List[Dict[str, Any]] = []
        session_overall_list: List[float] = []
        for s in completed_sessions:
            if session_scores_map.get(s.id):
                sc = _round1(sum(session_scores_map[s.id]) / len(session_scores_map[s.id]))
            else:
                sc = _round1(float(s.overall_score or 0.0))
            session_overall_list.append(sc)
            dt_iso = s.completed_at.isoformat() if s.completed_at else (s.created_at.isoformat() if s.created_at else None)
            recent_history.append({
                "session_id": s.id,
                "date": dt_iso,
                "role_title": s.role_title or "Mock Interview",
                "category": s.interview_type or "Mixed",
                "difficulty": s.difficulty or "Intermediate",
                "overall_score": sc,
                "rating": _rating(sc),
            })

        avg_session_score = _round1(sum(session_overall_list) / len(session_overall_list)) if session_overall_list else 0.0
        latest_score = session_overall_list[0] if session_overall_list else 0.0
        highest_score = max(session_overall_list) if session_overall_list else 0.0

        trend = list(reversed([
            {
                "session_id": h["session_id"],
                "date": h["date"],
                "label": (h["date"][:10] if h["date"] else "Interview") + f" ({h['category']})",
                "category": h["category"],
                "difficulty": h["difficulty"],
                "score": h["overall_score"],
                "rating": h["rating"],
            }
            for h in recent_history
        ]))

        all_topic_scores = sorted(
            [{"topic": t, "score": _round1(sum(vals) / len(vals))} for t, vals in topic_scores.items()],
            key=lambda x: -x["score"],
        )

        # Serialized question-wise evaluations for table + click-to-inspect modal
        serialized_q_evals = [
            {
                "id": qe.id,
                "session_id": qe.session_id,
                "question_number": idx + 1,
                "question_text": qe.question_text,
                "category": qe.category,
                "difficulty": qe.difficulty,
                "related_skill": qe.related_skill or qe.category,
                "candidate_answer": qe.candidate_answer,
                "score_out_of_10": qe.score_out_of_10,
                "evaluation_status": qe.evaluation_status,
                "criteria_scores": _jload(qe.criteria_scores, {}),
                "what_went_well": _jload(qe.what_went_well, []),
                "what_was_missing": _jload(qe.what_was_missing, []),
                "technical_mistakes": _jload(qe.technical_mistakes, []),
                "required_concepts": _jload(qe.required_concepts, []),
                "improved_sample_answer": qe.improved_sample_answer,
                "improvement_suggestions": _jload(qe.improvement_suggestions, []),
                "evaluation_source": qe.evaluation_source,
            }
            for idx, qe in enumerate(q_evals)
        ]

        # Build Strengths & Weaknesses with explanations from measured pillar scores
        pillar_labels = [
            ("Technical Knowledge", technical_score, "Based on technical correctness and conceptual depth across answered questions."),
            ("Communication Skills", communication_score, "Based on clarity, structure, grammar quality, repetition, and filler words."),
            ("Problem-Solving Ability", problem_solving_score, "Based on logical reasoning, step-by-step explanation, and answer completeness."),
            ("Answer Relevance", relevance_score, "Based on how directly your answers addressed the interview questions."),
        ]
        if confidence_score is not None:
            pillar_labels.append(
                ("Confidence & Professionalism", confidence_score, "Based strictly on consented speech telemetry (consistency & hesitation).")
            )
        sorted_pillars = sorted(pillar_labels, key=lambda x: -x[1])
        strengths = [
            {"area": name, "score": sc, "explanation": desc}
            for name, sc, desc in sorted_pillars[:2]
        ]
        weaknesses = [
            {"area": name, "score": sc, "explanation": desc}
            for name, sc, desc in reversed(sorted_pillars[-2:])
        ]

        return {
            "data_complete": data_complete,
            "status_message": incomplete_notice or "Full 5-category performance analytics computed from completed mock interviews.",
            "completed_interviews": len(completed_sessions),
            "weights": WEIGHTS_5_PILLAR,
            "overview": {
                "overall_score": overall_score,
                "rating": _rating(overall_score),
                "total_completed_interviews": len(completed_sessions),
                "average_score": avg_session_score,
                "latest_score": latest_score,
                "highest_score": highest_score,
            },
            "category_scores": {
                "technical_knowledge": technical_score,
                "communication_skills": communication_score,
                "problem_solving": problem_solving_score,
                "confidence_professionalism": confidence_score,
                "answer_relevance": relevance_score,
            },
            "overall": {
                "score": overall_score,
                "rating": _rating(overall_score),
                "total_questions_asked": total_questions,
                "correct_answers": status_counts["Correct"],
                "partially_correct_answers": status_counts["Partially Correct"],
                "incorrect_answers": status_counts["Incorrect"],
                "unanswered_questions": status_counts["Unanswered"],
            },
            "technical": {
                "score": technical_score,
                "strong_topics": strong_topics,
                "weak_topics": weak_topics,
                "topic_scores": all_topic_scores,
                "misunderstood_concepts": misunderstood_concepts,
                "areas_requiring_revision": revision_areas,
            },
            "communication": {
                "score": communication_score,
                "answer_clarity": clarity_score,
                "explanation_structure": clarity_score,
                "grammar_language_quality": grammar_quality,
                "repetition_percentage": repetition_pct,
                "filler_data_available": filler_data_available,
                "filler_words_count": filler_count if filler_data_available else None,
                "filler_word_percentage": filler_pct if filler_data_available else None,
            },
            "problem_solving": {
                "score": problem_solving_score,
                "logical_reasoning": avg_ps,
                "solution_approach": avg_comp,
                "explanation_of_steps": avg_ps,
                "complex_question_handling": complex_handling_score,
            },
            "confidence": confidence_section,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "trend": trend,
            "recent_history": recent_history,
            "question_evaluations": serialized_q_evals,
            "recommendations": weak_recommendations[:8] if weak_recommendations else [
                "Complete additional mock interviews across varied difficulty levels to uncover targeted improvement areas."
            ],
        }
