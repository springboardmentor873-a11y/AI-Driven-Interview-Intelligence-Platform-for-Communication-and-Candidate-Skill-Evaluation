"""Documented four-pillar weighted scoring engine and grounded AI feedback synthesis."""

from typing import Any

PILLAR_WEIGHTS: dict[str, float] = {
    "communication": 0.30,
    "confidence": 0.25,
    "technical_relevance": 0.30,
    "professionalism": 0.15,
}


def get_rating_label(score: int | float | None) -> str:
    """Map numeric 0-100 score onto the official Milestone 3 rubric."""
    if score is None:
        return "Not assessed"
    val = float(score)
    if val >= 90:
        return "Excellent"
    if val >= 75:
        return "Good"
    if val >= 60:
        return "Average"
    if val >= 40:
        return "Needs Improvement"
    return "Poor"


def build_canonical_responses(
    questions: list[dict[str, Any]],
    responses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build transient unified evaluation payloads keeping typed and transcript fields intact."""
    canonical: list[dict[str, Any]] = []
    for idx, q in enumerate(questions):
        resp: dict[str, Any] = {}
        if idx < len(responses):
            resp = responses[idx] or {}
        else:
            for item in responses:
                if item and item.get("question_order") == idx + 1:
                    resp = item
                    break

        typed = (resp.get("answer") or "").strip()
        transcript = (resp.get("audio_transcript") or "").strip()

        if typed and transcript:
            if typed.lower() == transcript.lower():
                combined = typed
                source = "combined_deduplicated"
            else:
                combined = f"Written response:\n{typed}\n\nSpoken response:\n{transcript}"
                source = "combined"
        elif typed:
            combined = typed
            source = "typed"
        elif transcript:
            combined = transcript
            source = "transcript"
        else:
            combined = ""
            source = "unanswered"

        canonical.append(
            {
                "question_order": q.get("question_order", idx + 1),
                "question": q.get("question_text") or q.get("question") or f"Question {idx + 1}",
                "answer": combined,
                "typed_answer": typed,
                "audio_transcript": transcript,
                "primary_response_source": source,
                "duration_seconds": resp.get("duration_seconds", 0),
                "audio_duration_seconds": resp.get("audio_duration_seconds", 0),
            }
        )
    return canonical


def _compute_pace_score(wpm: float | None) -> int | None:
    if wpm is None:
        return None
    if 105 <= wpm <= 155:
        return 95
    if wpm < 105:
        dist = 105 - wpm
        return max(45, round(95 - dist * 0.7))
    dist = wpm - 155
    return max(45, round(95 - dist * 0.65))


def _compute_filler_score(filler_rate: float | None) -> int | None:
    if filler_rate is None:
        return None
    if filler_rate <= 1.0:
        return 98
    return max(35, min(98, round(103 - filler_rate * 5.5)))


def _compute_communication_pillar(
    m2_comm: int,
    speech_metrics: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    has_speech = bool(
        speech_metrics
        and speech_metrics.get("status") == "completed"
        and speech_metrics.get("transcribed_question_count", 0) > 0
    )
    if not has_speech:
        return m2_comm, {
            "status": "written_only",
            "written_clarity_score": m2_comm,
            "spoken_communication_score": None,
            "filler_score": None,
            "pace_score": None,
            "method": "Derived from written response clarity and structure (no audio recorded).",
        }

    assert speech_metrics is not None  # noqa: S101
    clarity = speech_metrics.get("average_clarity_score")
    grammar = speech_metrics.get("average_grammar_score")
    completeness = speech_metrics.get("average_completeness_score")
    sub_vals = [v for v in (clarity, grammar, completeness) if v is not None]
    spoken_text_avg = round(sum(sub_vals) / len(sub_vals)) if sub_vals else m2_comm

    filler_score = _compute_filler_score(speech_metrics.get("filler_rate_percent"))
    pace_score = _compute_pace_score(speech_metrics.get("average_wpm"))

    if pace_score is not None and filler_score is not None:
        speech_composite = round(spoken_text_avg * 0.55 + filler_score * 0.25 + pace_score * 0.20)
        formula = (
            "0.35 * written_clarity + 0.65 * "
            "(0.55 * clarity_grammar_completeness + 0.25 * filler_control + 0.20 * pace)"
        )
    elif filler_score is not None:
        speech_composite = round(spoken_text_avg * 0.70 + filler_score * 0.30)
        formula = (
            "0.35 * written_clarity + 0.65 * "
            "(0.70 * clarity_grammar_completeness + 0.30 * filler_control)"
        )
    else:
        speech_composite = spoken_text_avg
        formula = "0.35 * written_clarity + 0.65 * spoken_clarity"

    score = max(0, min(100, round(m2_comm * 0.35 + speech_composite * 0.65)))
    return score, {
        "status": "audio_and_text",
        "written_clarity_score": m2_comm,
        "spoken_communication_score": spoken_text_avg,
        "filler_score": filler_score,
        "pace_score": pace_score,
        "method": formula,
    }


def _compute_confidence_pillar(
    speech_metrics: dict[str, Any] | None,
    vision_metrics: dict[str, Any] | None,
) -> tuple[int | None, dict[str, Any]]:
    has_vision = bool(
        vision_metrics
        and vision_metrics.get("status") == "completed"
        and vision_metrics.get("eye_contact_percentage") is not None
        and vision_metrics.get("facial_engagement_score") is not None
    )
    has_speech = bool(
        speech_metrics
        and speech_metrics.get("status") == "completed"
        and speech_metrics.get("transcribed_question_count", 0) > 0
    )

    if not has_vision and not has_speech:
        return None, {
            "status": "unavailable",
            "eye_contact_score": None,
            "facial_engagement_score": None,
            "speech_steadiness_score": None,
            "method": (
                "Confidence score is unavailable because neither valid webcam observations "
                "nor spoken audio responses were captured."
            ),
        }

    speech_steadiness: int | None = None
    if has_speech:
        assert speech_metrics is not None  # noqa: S101
        filler_score = _compute_filler_score(speech_metrics.get("filler_rate_percent"))
        pace_score = _compute_pace_score(speech_metrics.get("average_wpm"))
        if filler_score is not None and pace_score is not None:
            speech_steadiness = round(filler_score * 0.55 + pace_score * 0.45)
        elif filler_score is not None:
            speech_steadiness = filler_score

    if has_vision and has_speech and speech_steadiness is not None:
        assert vision_metrics is not None  # noqa: S101
        eye_pct = float(vision_metrics["eye_contact_percentage"])
        eng_score = float(vision_metrics["facial_engagement_score"])
        raw_conf = eye_pct * 0.40 + eng_score * 0.30 + speech_steadiness * 0.30
        score = max(0, min(100, round(raw_conf)))
        return score, {
            "status": "completed",
            "eye_contact_score": round(eye_pct, 1),
            "facial_engagement_score": round(eng_score),
            "speech_steadiness_score": speech_steadiness,
            "method": "0.40 * eye_contact + 0.30 * facial_engagement + 0.30 * speech_steadiness",
        }

    if has_vision:
        assert vision_metrics is not None  # noqa: S101
        eye_pct = float(vision_metrics["eye_contact_percentage"])
        eng_score = float(vision_metrics["facial_engagement_score"])
        score = max(0, min(100, round(eye_pct * 0.57 + eng_score * 0.43)))
        return score, {
            "status": "vision_only",
            "eye_contact_score": round(eye_pct, 1),
            "facial_engagement_score": round(eng_score),
            "speech_steadiness_score": None,
            "method": "0.57 * eye_contact + 0.43 * facial_engagement (no audio recorded)",
        }

    else:
        return speech_steadiness, {
            "status": "audio_only",
            "eye_contact_score": None,
            "facial_engagement_score": None,
            "speech_steadiness_score": speech_steadiness,
            "method": (
                "0.55 * low_filler_hesitation + 0.45 * pace_steadiness (insufficient camera frames)"
            ),
        }


def _compute_professionalism_pillar(
    *,
    answered_count: int,
    total_questions: int,
    m2_comm: int,
    speech_metrics: dict[str, Any] | None,
    vision_metrics: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    completion_pct = round((answered_count / max(total_questions, 1)) * 100)
    tone_score = (
        (speech_metrics or {}).get("average_professional_tone_score")
        if speech_metrics and speech_metrics.get("status") == "completed"
        else None
    )
    effective_tone = int(tone_score) if tone_score is not None else m2_comm

    has_vision = bool(vision_metrics and vision_metrics.get("total_frames", 0) >= 3)
    if has_vision:
        assert vision_metrics is not None  # noqa: S101
        visibility = float(vision_metrics.get("face_visibility_percentage") or 0.0)
        raw_prof = completion_pct * 0.40 + effective_tone * 0.45 + visibility * 0.15
        score = max(0, min(100, round(raw_prof)))
        method = "0.40 * response_completion + 0.45 * professional_tone + 0.15 * camera_presence"
    else:
        score = max(0, min(100, round(completion_pct * 0.45 + effective_tone * 0.55)))
        method = "0.45 * response_completion + 0.55 * professional_tone"

    return score, {
        "status": "completed",
        "completion_rate_score": completion_pct,
        "professional_tone_score": effective_tone,
        "method": method,
    }


def _build_grounded_monitoring_feedback(
    *,
    pillar_scores: dict[str, int | None],
    speech_metrics: dict[str, Any] | None,
    vision_metrics: dict[str, Any] | None,
    comm_detail: dict[str, Any],
) -> dict[str, Any]:
    """Generate Module G grounded strengths, weaknesses, and coaching strictly from real data."""
    comm_strengths: list[str] = []
    comm_weaknesses: list[str] = []
    recommendations: list[str] = []
    practice_suggestions: list[str] = []

    has_speech = bool(
        speech_metrics
        and speech_metrics.get("status") == "completed"
        and speech_metrics.get("transcribed_question_count", 0) > 0
    )
    has_vision = bool(
        vision_metrics
        and vision_metrics.get("status") == "completed"
        and vision_metrics.get("eye_contact_percentage") is not None
    )

    if has_speech:
        assert speech_metrics is not None  # noqa: S101
        filler_rate = speech_metrics.get("filler_rate_percent", 0.0)
        total_fillers = speech_metrics.get("total_fillers", 0)
        spoken_words = speech_metrics.get("total_spoken_words", 0)
        top_fillers = list((speech_metrics.get("per_filler_counts") or {}).items())[:3]
        avg_wpm = speech_metrics.get("average_wpm")

        if filler_rate <= 2.5:
            comm_strengths.append(
                f"Maintained clean spoken delivery ({total_fillers} filler words "
                f"across {spoken_words} words)."
            )
            filler_obs = (
                f"Low hesitation filler frequency ({filler_rate}% across {spoken_words} words)."
            )
        else:
            top_desc = ", ".join(f"'{k}' ({v}x)" for k, v in top_fillers)
            comm_weaknesses.append(
                f"Frequent filler usage ({filler_rate}% of spoken words): {top_desc}."
            )
            filler_obs = (
                f"Detected {total_fillers} fillers ({filler_rate}% of spoken words), "
                f"led by {top_desc}."
            )
            recommendations.append(
                "Pause silently for 1–2 seconds before answering instead of using filler words."
            )
            practice_suggestions.append(
                "Record 60-second technical explanations targeting under 2% filler rate."
            )

        if avg_wpm is None:
            pace_fb = "Speaking pace unavailable (spoken clips were under 5 seconds)."
        elif 100 <= avg_wpm <= 160:
            comm_strengths.append(f"Controlled conversational pace ({avg_wpm} WPM).")
            pace_fb = (
                f"Average speaking pace of {avg_wpm} WPM falls within the ideal 100–160 WPM window."
            )
        elif avg_wpm < 100:
            pace_fb = (
                f"Deliberate pace at {avg_wpm} WPM; "
                "slightly brisker transitions may improve fluency."
            )
            recommendations.append(
                "Practice concise summary openings to keep technical explanations flowing."
            )
        else:
            comm_weaknesses.append(
                f"Fast speaking pace ({avg_wpm} WPM) may make details harder to absorb."
            )
            pace_fb = (
                f"Fast speaking pace at {avg_wpm} WPM; intentionally slowing down aids clarity."
            )
            recommendations.append(
                "Insert deliberate pauses after architectural trade-offs "
                "to pace delivery near 130–150 WPM."
            )

        avg_clarity = speech_metrics.get("average_clarity_score")
        avg_grammar = speech_metrics.get("average_grammar_score")
        avg_completeness = speech_metrics.get("average_completeness_score")
        grammar_obs_list = speech_metrics.get("grammar_observations") or []

        if avg_grammar is not None:
            if avg_grammar >= 80:
                comm_strengths.append(f"Clear grammar and phrasing precision ({avg_grammar}/100).")
            else:
                comm_weaknesses.append(
                    f"Spoken grammar and phrasing could be tightened ({avg_grammar}/100)."
                )
        if avg_clarity is not None and avg_clarity >= 80:
            comm_strengths.append(f"Structured spoken clarity ({avg_clarity}/100).")
        if avg_completeness is not None and avg_completeness < 70:
            comm_weaknesses.append(
                f"Spoken response completeness scored {avg_completeness}/100; "
                "expand answers with concrete architectural rationale."
            )
        for obs in grammar_obs_list[:2]:
            if obs not in comm_weaknesses:
                comm_weaknesses.append(obs)
        for s_item in (speech_metrics.get("communication_strengths") or [])[:2]:
            if s_item not in comm_strengths:
                comm_strengths.append(s_item)
        for w_item in (speech_metrics.get("communication_weaknesses") or [])[:2]:
            if w_item not in comm_weaknesses:
                comm_weaknesses.append(w_item)
    else:
        filler_obs = "Unavailable — no spoken audio responses were recorded for this session."
        pace_fb = "Unavailable — speaking pace requires recorded audio responses."
        if comm_detail.get("written_clarity_score", 0) >= 75:
            comm_strengths.append(
                "Written responses demonstrated structured and clear articulation."
            )
        else:
            comm_weaknesses.append(
                "Written answers can be structured more clearly using "
                "problem-action-result framing."
            )

    if has_vision:
        assert vision_metrics is not None  # noqa: S101
        ec_pct = float(vision_metrics["eye_contact_percentage"])
        eng_score = int(vision_metrics["facial_engagement_score"])
        dom_expr = (
            vision_metrics.get("dominant_observable_expression") or "attentive_neutral"
        ).replace("_", " ")
        poor_light = int(vision_metrics.get("poor_lighting_frames", 0))
        multi_face = int(vision_metrics.get("multiple_face_frames", 0))

        if ec_pct >= 70:
            eye_obs = f"Consistent camera eye-contact alignment across {ec_pct}% of valid frames."
            comm_strengths.append(
                f"Strong camera gaze consistency ({ec_pct}% across valid observation frames)."
            )
        else:
            eye_obs = f"Camera eye-contact alignment observed in {ec_pct}% of valid frames."
            recommendations.append(
                "Position notes near your webcam lens to maintain steadier camera-level gaze."
            )

        eng_obs = (
            f"Observable presentation score {eng_score}/100; "
            f"most frequent visual state: '{dom_expr}'."
        )
        if poor_light > 0:
            eng_obs += f" Note: {poor_light} frame(s) experienced poor lighting."
        if multi_face > 0:
            eng_obs += f" Note: {multi_face} frame(s) detected multiple faces."
    else:
        if vision_metrics and vision_metrics.get("total_frames", 0) > 0:
            eye_obs = (
                "Insufficient valid observation frames to compute reliable eye-contact consistency."
            )
            eng_obs = (
                "Insufficient valid observation frames "
                "(lighting, face visibility, or count threshold not met)."
            )
        else:
            eye_obs = (
                "Unavailable — camera monitoring was not enabled or no valid frames were captured."
            )
            eng_obs = "Unavailable — no facial engagement observations recorded."

    if not recommendations:
        recommendations.append(
            "Continue practicing role-relevant technical and behavioral answers "
            "under timed conditions."
        )
    if not practice_suggestions:
        practice_suggestions.append(
            "Run a mixed audio + video mock session to benchmark "
            "verbal delivery and gaze consistency."
        )

    return {
        "communication_strengths": comm_strengths
        or ["Addressed interview prompts with understandable phrasing."],
        "communication_weaknesses": comm_weaknesses,
        "filler_word_observations": filler_obs,
        "speaking_pace_feedback": pace_fb,
        "eye_contact_observations": eye_obs,
        "facial_engagement_observations": eng_obs,
        "improvement_recommendations": recommendations,
        "practice_suggestions": practice_suggestions,
        "pronunciation_status": "unavailable",
        "pronunciation_note": (
            "Phoneme-level pronunciation scoring is unavailable "
            "with the configured speech service."
        ),
    }


def compute_weighted_assessment(
    *,
    questions: list[dict[str, Any]],
    canonical_responses: list[dict[str, Any]],
    base_evaluation: dict[str, Any],
    speech_metrics: dict[str, Any] | None = None,
    vision_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine Milestone 2 technical evaluation with Milestone 3 multimodal weights."""
    result = dict(base_evaluation)

    answered_count = sum(1 for r in canonical_responses if (r.get("answer") or "").strip())

    # Preserve typed vs transcript separation inside per-question evaluations
    q_evals = list(result.get("question_evaluations") or [])
    for idx, q_eval in enumerate(q_evals):
        if idx < len(canonical_responses):
            canon = canonical_responses[idx]
            q_eval["submitted_answer"] = canon["typed_answer"]
            q_eval["audio_transcript"] = canon["audio_transcript"] or None
            q_eval["audio_duration_seconds"] = canon["audio_duration_seconds"]
            q_eval["primary_response_source"] = canon["primary_response_source"]

    if answered_count == 0:
        result["overall_score"] = None
        result["rating_label"] = "Not assessed"
        result["pillar_scores"] = {
            "communication": None,
            "confidence": None,
            "technical_relevance": None,
            "professionalism": None,
        }
        result["scoring_breakdown"] = {
            "nominal_weights": dict(PILLAR_WEIGHTS),
            "effective_weights": {k: 0.0 for k in PILLAR_WEIGHTS},
            "available_weight_coverage": 0.0,
            "is_complete_assessment": False,
            "assessment_completeness": "unassessed_no_answers",
            "calculation_method": "No typed or spoken answers were submitted for assessment.",
            "components": {},
        }
        result["monitoring_feedback"] = _build_grounded_monitoring_feedback(
            pillar_scores=result["pillar_scores"],
            speech_metrics=None,
            vision_metrics=None,
            comm_detail={},
        )
        return result

    m2_tech = int(result.get("technical_proficiency") or result.get("overall_score") or 0)
    m2_rel = int(result.get("relevance_and_depth") or m2_tech)
    m2_comm = int(result.get("communication_and_clarity") or result.get("overall_score") or 0)

    tech_pillar = max(0, min(100, round(m2_tech * 0.60 + m2_rel * 0.40)))
    comm_pillar, comm_detail = _compute_communication_pillar(m2_comm, speech_metrics)
    conf_pillar, conf_detail = _compute_confidence_pillar(speech_metrics, vision_metrics)
    prof_pillar, prof_detail = _compute_professionalism_pillar(
        answered_count=answered_count,
        total_questions=len(questions),
        m2_comm=m2_comm,
        speech_metrics=speech_metrics,
        vision_metrics=vision_metrics,
    )

    pillar_scores: dict[str, int | None] = {
        "communication": comm_pillar,
        "confidence": conf_pillar,
        "technical_relevance": tech_pillar,
        "professionalism": prof_pillar,
    }

    available_pillars = {k: v for k, v in pillar_scores.items() if v is not None}
    coverage = round(sum(PILLAR_WEIGHTS[k] for k in available_pillars), 4)
    effective_weights = {
        k: (round(PILLAR_WEIGHTS[k] / coverage, 4) if k in available_pillars else 0.0)
        for k in PILLAR_WEIGHTS
    }

    weighted_overall = round(
        sum(float(available_pillars[k]) * effective_weights[k] for k in available_pillars)
    )
    weighted_overall = max(0, min(100, weighted_overall))
    is_complete = len(available_pillars) == len(PILLAR_WEIGHTS)

    if is_complete:
        completeness = "complete"
        calc_method = (
            "Weighted sum across all 4 pillars: "
            "(Communication x 0.30) + (Confidence x 0.25) + "
            "(Technical Relevance x 0.30) + (Professionalism x 0.15)."
        )
    else:
        completeness = "partial_written_only" if conf_pillar is None else "incomplete_monitoring"
        terms = " + ".join(
            f"({k.replace('_', ' ').title()} x {effective_weights[k]:.2f})"
            for k in available_pillars
        )
        calc_method = (
            f"Incomplete assessment ({int(coverage * 100)}% nominal weight coverage). "
            "Confidence unavailable without audio/video observations; "
            f"renormalized over available pillars: {terms}."
        )

    rating_label = get_rating_label(weighted_overall)

    result["overall_score"] = weighted_overall
    result["rating_label"] = rating_label
    result["technical_proficiency"] = tech_pillar
    result["communication_and_clarity"] = comm_pillar
    result["relevance_and_depth"] = m2_rel
    result["pillar_scores"] = pillar_scores
    result["question_evaluations"] = q_evals
    result["scoring_breakdown"] = {
        "nominal_weights": dict(PILLAR_WEIGHTS),
        "effective_weights": effective_weights,
        "available_weight_coverage": coverage,
        "is_complete_assessment": is_complete,
        "assessment_completeness": completeness,
        "calculation_method": calc_method,
        "components": {
            "communication": comm_detail,
            "confidence": conf_detail,
            "technical_relevance": {
                "status": "completed",
                "technical_proficiency": m2_tech,
                "relevance_and_depth": m2_rel,
                "method": "0.60 * technical_proficiency + 0.40 * relevance_and_depth",
            },
            "professionalism": prof_detail,
        },
    }
    result["monitoring_feedback"] = _build_grounded_monitoring_feedback(
        pillar_scores=pillar_scores,
        speech_metrics=speech_metrics,
        vision_metrics=vision_metrics,
        comm_detail=comm_detail,
    )
    return result
