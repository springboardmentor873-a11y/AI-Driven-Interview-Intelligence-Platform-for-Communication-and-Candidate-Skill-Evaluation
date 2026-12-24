"""PostgreSQL-backed candidate analytics aggregation and evidence-based recommendations."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.candidate.models import InterviewSession, Resume
from app.candidate.scoring_engine import PILLAR_WEIGHTS
from app.core.clock import utcnow

PILLAR_LABELS: dict[str, str] = {
    "communication": "Communication",
    "confidence": "Confidence",
    "technical_relevance": "Technical Relevance",
    "professionalism": "Professionalism",
}


def _safe_avg(values: list[float | int]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 1)


def _normalize_category_label(category: str | None) -> str:
    val = (category or "Technical").strip()
    if val.lower() == "behavioural":
        return "Behavioral"
    return val


async def compute_candidate_analytics(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    days: int | None = None,
    category: str | None = None,
    difficulty: str | None = None,
) -> dict[str, Any]:
    """Compute candidate analytics strictly from PostgreSQL interview & resume records."""
    # SQL aggregate query for resumes
    resume_stmt = select(Resume.status, func.count()).where(Resume.user_id == user_id).group_by(
        Resume.status
    )
    resume_rows = (await db.execute(resume_stmt)).all()
    resumes_uploaded = sum(cnt for _status, cnt in resume_rows)
    parsed_resumes = sum(cnt for st, cnt in resume_rows if st == "parsed")

    # Fetch sessions chronologically for trend series & JSONB pillar breakdown
    sessions_stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id)
        .order_by(InterviewSession.created_at.asc())
    )
    if days is not None:
        cutoff = utcnow() - timedelta(days=days)
        sessions_stmt = sessions_stmt.where(InterviewSession.created_at >= cutoff)
    if category:
        cat_norm = category.strip().lower()
        if cat_norm in {"behavioral", "behavioural"}:
            sessions_stmt = sessions_stmt.where(
                func.lower(InterviewSession.category).in_(["behavioral", "behavioural"])
            )
        else:
            sessions_stmt = sessions_stmt.where(func.lower(InterviewSession.category) == cat_norm)
    if difficulty:
        sessions_stmt = sessions_stmt.where(
            func.lower(InterviewSession.difficulty) == difficulty.strip().lower()
        )

    sessions = list((await db.execute(sessions_stmt)).scalars())

    completed_sessions = [s for s in sessions if s.status == "completed"]
    in_progress_sessions = [s for s in sessions if s.status == "in_progress"]
    evaluated_sessions = [
        s
        for s in completed_sessions
        if s.evaluation_status == "completed" and s.score is not None
    ]
    unevaluated_completed = len(completed_sessions) - len(evaluated_sessions)

    total_practice_seconds = sum(s.duration_seconds or 0 for s in completed_sessions)
    avg_duration_seconds = (
        round(total_practice_seconds / len(completed_sessions)) if completed_sessions else 0
    )

    total_questions_presented = 0
    total_questions_answered = 0
    for s in sessions:
        total_questions_presented += s.question_count or 0
        for r in s.responses or []:
            if isinstance(r, dict) and (
                (r.get("answer") or "").strip() or (r.get("audio_transcript") or "").strip()
            ):
                total_questions_answered += 1

    eval_scores = [int(s.score) for s in evaluated_sessions if s.score is not None]
    average_score = _safe_avg(eval_scores)
    best_score = max(eval_scores) if eval_scores else None
    latest_score = eval_scores[-1] if eval_scores else None
    score_delta = (eval_scores[-1] - eval_scores[-2]) if len(eval_scores) >= 2 else None

    # Performance trends, competency pillars, and weight coverage
    performance_trends: list[dict[str, Any]] = []
    pillar_values: dict[str, list[int]] = {k: [] for k in PILLAR_WEIGHTS}
    pillar_latest: dict[str, int | None] = {k: None for k in PILLAR_WEIGHTS}
    pillar_unavailable_counts: dict[str, int] = {k: 0 for k in PILLAR_WEIGHTS}
    coverage_values: list[float] = []
    complete_assessments_count = 0
    partial_assessments_count = 0

    skill_stats: dict[str, dict[str, Any]] = {}

    for s in evaluated_sessions:
        ev = s.evaluation if isinstance(s.evaluation, dict) else {}
        raw_bd = ev.get("scoring_breakdown")
        breakdown = raw_bd if isinstance(raw_bd, dict) else {}
        raw_p = ev.get("pillar_scores")
        raw_pillars = raw_p if isinstance(raw_p, dict) else {}

        # Derive pillar scores cleanly (keep missing confidence as None, never 0)
        resolved_pillars = {
            "communication": raw_pillars.get(
                "communication", ev.get("communication_and_clarity")
            ),
            "confidence": raw_pillars.get("confidence"),
            "technical_relevance": raw_pillars.get(
                "technical_relevance", ev.get("technical_proficiency")
            ),
            "professionalism": raw_pillars.get(
                "professionalism", ev.get("relevance_and_depth")
            ),
        }

        for p_key in PILLAR_WEIGHTS:
            val = resolved_pillars.get(p_key)
            if val is not None:
                int_val = int(round(float(val)))
                pillar_values[p_key].append(int_val)
                pillar_latest[p_key] = int_val
            else:
                pillar_unavailable_counts[p_key] += 1

        is_complete = breakdown.get("is_complete_assessment")
        if is_complete is None:
            is_complete = all(resolved_pillars[k] is not None for k in PILLAR_WEIGHTS)
        coverage = breakdown.get("available_weight_coverage")
        if coverage is None:
            coverage = round(
                sum(w for k, w in PILLAR_WEIGHTS.items() if resolved_pillars[k] is not None), 4
            )
        coverage_values.append(float(coverage))

        if is_complete:
            complete_assessments_count += 1
        else:
            partial_assessments_count += 1

        dt = s.submitted_at or s.created_at
        performance_trends.append(
            {
                "session_id": s.id,
                "date": dt.isoformat(),
                "job_role": s.job_role or "Software Engineer",
                "category": _normalize_category_label(s.category),
                "difficulty": s.difficulty,
                "overall_score": s.score,
                "pillar_scores": resolved_pillars,
                "is_complete_assessment": bool(is_complete),
                "available_weight_coverage": float(coverage),
                "duration_seconds": s.duration_seconds or 0,
            }
        )

        # Skill/topic breakdown across answered questions
        questions = s.questions or []
        q_evals = ev.get("question_evaluations") or []
        for idx, qe in enumerate(q_evals):
            if not isinstance(qe, dict) or qe.get("status") != "answered":
                continue
            q_score = qe.get("score")
            if q_score is None:
                continue
            orig_q = (
                questions[idx]
                if idx < len(questions) and isinstance(questions[idx], dict)
                else {}
            )
            topic = (
                qe.get("related_skill_or_topic")
                or orig_q.get("related_skill_or_topic")
                or s.job_role
                or "General"
            ).strip()
            entry = skill_stats.setdefault(topic, {"scores": [], "latest": None})
            s_val = float(q_score)
            entry["scores"].append(s_val)
            entry["latest"] = round(s_val, 1)

    avg_coverage = (
        round(sum(coverage_values) / len(coverage_values), 4) if coverage_values else None
    )

    competency_breakdown = []
    for key, nominal_weight in PILLAR_WEIGHTS.items():
        vals = pillar_values[key]
        competency_breakdown.append(
            {
                "key": key,
                "label": PILLAR_LABELS[key],
                "nominal_weight": nominal_weight,
                "average_score": _safe_avg(vals),
                "best_score": max(vals) if vals else None,
                "latest_score": pillar_latest[key],
                "evaluated_count": len(vals),
                "unavailable_count": pillar_unavailable_counts[key],
                "status": "available" if vals else "unavailable",
            }
        )

    skill_performance = [
        {
            "topic": topic,
            "attempts": len(data["scores"]),
            "average_score_10": round(sum(data["scores"]) / len(data["scores"]), 1),
            "average_score_pct": round((sum(data["scores"]) / len(data["scores"])) * 10, 1),
            "latest_score_10": data["latest"],
        }
        for topic, data in sorted(
            skill_stats.items(),
            key=lambda kv: (-len(kv[1]["scores"]), kv[0].lower()),
        )
    ]

    # Category & Difficulty breakdown (over all sessions, scores averaged strictly over evaluated)
    def _group_breakdown(attr: str, normalize_fn=None) -> list[dict[str, Any]]:
        buckets: dict[str, dict[str, Any]] = {}
        for s in sessions:
            raw_val = getattr(s, attr, None) or "Unknown"
            name = normalize_fn(raw_val) if normalize_fn else str(raw_val)
            b = buckets.setdefault(
                name,
                {"total_sessions": 0, "completed_sessions": 0, "scores": []},
            )
            b["total_sessions"] += 1
            if s.status == "completed":
                b["completed_sessions"] += 1
            if (
                s.status == "completed"
                and s.evaluation_status == "completed"
                and s.score is not None
            ):
                b["scores"].append(int(s.score))
        return [
            {
                "name": name,
                "total_sessions": b["total_sessions"],
                "completed_sessions": b["completed_sessions"],
                "evaluated_sessions": len(b["scores"]),
                "average_score": _safe_avg(b["scores"]),
                "best_score": max(b["scores"]) if b["scores"] else None,
            }
            for name, b in sorted(buckets.items(), key=lambda kv: (-kv[1]["total_sessions"], kv[0]))
        ]

    category_breakdown = _group_breakdown("category", _normalize_category_label)
    difficulty_breakdown = _group_breakdown("difficulty")

    # Speaking pace and filler-word trends (where speech measurements actually exist)
    speech_timeline: list[dict[str, Any]] = []
    wpm_list: list[float] = []
    filler_rates: list[float] = []
    total_spoken_words = 0
    total_fillers = 0

    for s in completed_sessions:
        sm = s.speech_metrics if isinstance(s.speech_metrics, dict) else None
        if (
            not sm
            or sm.get("status") != "completed"
            or (sm.get("transcribed_question_count") or 0) <= 0
        ):
            continue

        words = int(sm.get("total_spoken_words") or 0)
        fillers = int(sm.get("total_fillers") or 0)
        total_spoken_words += words
        total_fillers += fillers

        wpm = sm.get("average_wpm")
        if wpm is not None:
            wpm_list.append(float(wpm))
        f_rate = sm.get("filler_rate_percent")
        if f_rate is not None:
            filler_rates.append(float(f_rate))

        dt = s.submitted_at or s.created_at
        speech_timeline.append(
            {
                "session_id": s.id,
                "date": dt.isoformat(),
                "job_role": s.job_role or "Software Engineer",
                "average_wpm": float(wpm) if wpm is not None else None,
                "filler_rate_percent": float(f_rate) if f_rate is not None else 0.0,
                "total_fillers": fillers,
                "total_spoken_words": words,
                "average_clarity_score": sm.get("average_clarity_score"),
                "average_grammar_score": sm.get("average_grammar_score"),
                "average_completeness_score": sm.get("average_completeness_score"),
            }
        )

    speech_trends = {
        "sessions_with_speech_count": len(speech_timeline),
        "total_spoken_words": total_spoken_words,
        "total_fillers": total_fillers,
        "average_filler_rate_percent": (
            round((total_fillers / total_spoken_words) * 100, 2)
            if total_spoken_words > 0
            else None
        ),
        "average_wpm": _safe_avg(wpm_list),
        "min_wpm": round(min(wpm_list), 1) if wpm_list else None,
        "max_wpm": round(max(wpm_list), 1) if wpm_list else None,
        "pronunciation_status": "unavailable",
        "timeline": speech_timeline,
    }

    # Evidence-based improvement recommendations derived strictly from observed metrics
    recommendations: list[dict[str, str]] = []
    if not evaluated_sessions:
        if resumes_uploaded == 0:
            recommendations.append(
                {
                    "priority": "high",
                    "area": "Preparation Foundation",
                    "title": "Upload your resume before starting mock interviews",
                    "detail": (
                        "Uploading a PDF or DOCX resume grounds interview questions in your "
                        "documented skills and project work."
                    ),
                    "evidence": "0 resumes uploaded.",
                }
            )
        if in_progress_sessions:
            recommendations.append(
                {
                    "priority": "high",
                    "area": "Session Completion",
                    "title": "Complete your active mock interview session",
                    "detail": (
                        "Submit your saved responses in the active session to receive "
                        "competency scores and question-level feedback."
                    ),
                    "evidence": f"{len(in_progress_sessions)} session(s) currently in progress.",
                }
            )
        else:
            recommendations.append(
                {
                    "priority": "medium",
                    "area": "Baseline Practice",
                    "title": "Complete your first evaluated mock interview",
                    "detail": (
                        "Complete a short 3-question mock session to establish baseline scores "
                        "across technical relevance, communication, and professionalism."
                    ),
                    "evidence": "0 evaluated interview sessions recorded yet.",
                }
            )
    else:
        available_comps = [c for c in competency_breakdown if c["average_score"] is not None]
        if available_comps:
            weakest = min(available_comps, key=lambda c: float(c["average_score"]))
            if float(weakest["average_score"]) < 75.0:
                recommendations.append(
                    {
                        "priority": "high",
                        "area": weakest["label"],
                        "title": f"Strengthen {weakest['label']} across practice responses",
                        "detail": (
                            f"Your average {weakest['label']} score is "
                            f"{weakest['average_score']}%, which is currently your lowest "
                            "evaluated pillar."
                        ),
                        "evidence": (
                            f"Averaged across {weakest['evaluated_count']} evaluated session(s)."
                        ),
                    }
                )

        weak_skills = [sk for sk in skill_performance if sk["average_score_10"] < 7.0]
        if weak_skills:
            target = min(weak_skills, key=lambda sk: sk["average_score_10"])
            recommendations.append(
                {
                    "priority": "high",
                    "area": "Skill Focus",
                    "title": f"Review fundamentals and trade-offs for {target['topic']}",
                    "detail": (
                        f"Practise structured explanations covering edge cases, scaling, and "
                        f"real-world examples for {target['topic']}."
                    ),
                    "evidence": (
                        f"Average score {target['average_score_10']}/10 across "
                        f"{target['attempts']} answered prompt(s)."
                    ),
                }
            )

        if speech_trends["sessions_with_speech_count"] == 0:
            recommendations.append(
                {
                    "priority": "medium",
                    "area": "Multimodal Delivery",
                    "title": "Try a consented spoken-response session",
                    "detail": (
                        "Recording spoken answers enables speaking pace (WPM), hesitation-filler "
                        "tracking, and spoken clarity measurements."
                    ),
                    "evidence": (
                        f"{partial_assessments_count} assessment(s) completed without speech "
                        "metrics."
                    ),
                }
            )
        else:
            avg_fr = speech_trends["average_filler_rate_percent"]
            if avg_fr is not None and avg_fr > 4.0:
                recommendations.append(
                    {
                        "priority": "medium",
                        "area": "Speech Delivery",
                        "title": "Replace hesitation fillers with brief silent pauses",
                        "detail": (
                            "Pausing silently for 1–2 seconds while organizing thoughts reduces "
                            "filler frequency without hurting clarity."
                        ),
                        "evidence": (
                            f"Measured {avg_fr}% filler rate ({total_fillers} fillers in "
                            f"{total_spoken_words} words)."
                        ),
                    }
                )
            avg_wpm = speech_trends["average_wpm"]
            if avg_wpm is not None and (avg_wpm < 100 or avg_wpm > 170):
                pace_note = "too slow" if avg_wpm < 100 else "slightly rushed"
                recommendations.append(
                    {
                        "priority": "medium",
                        "area": "Speaking Pace",
                        "title": "Calibrate spoken pace toward 115–155 WPM",
                        "detail": (
                            f"Your recent speaking pace appears {pace_note}; aiming for "
                            "115–155 WPM improves interviewer comprehension."
                        ),
                        "evidence": f"Measured average speaking pace: {avg_wpm} WPM.",
                    }
                )

        if total_questions_presented > 0:
            completion_ratio = total_questions_answered / total_questions_presented
            if completion_ratio < 0.8:
                recommendations.append(
                    {
                        "priority": "medium",
                        "area": "Question Coverage",
                        "title": "Answer all prompts before submitting your session",
                        "detail": (
                            "Unanswered prompts receive 0 points in technical evaluation. "
                            "Even concise initial reasoning improves your assessment."
                        ),
                        "evidence": (
                            f"Answered {total_questions_answered} of {total_questions_presented} "
                            "total questions."
                        ),
                    }
                )

    return {
        "summary": {
            "total_interviews": len(sessions),
            "completed_interviews": len(completed_sessions),
            "in_progress_interviews": len(in_progress_sessions),
            "evaluated_interviews": len(evaluated_sessions),
            "unevaluated_completed_interviews": unevaluated_completed,
            "resumes_uploaded": resumes_uploaded,
            "parsed_resumes": parsed_resumes,
            "total_practice_time_seconds": total_practice_seconds,
            "average_session_duration_seconds": avg_duration_seconds,
            "total_questions_answered": total_questions_answered,
            "total_questions_presented": total_questions_presented,
            "average_score": average_score,
            "best_score": best_score,
            "latest_score": latest_score,
            "score_delta_from_previous": score_delta,
            "complete_assessments_count": complete_assessments_count,
            "partial_assessments_count": partial_assessments_count,
            "average_weight_coverage": avg_coverage,
        },
        "pillar_weights": dict(PILLAR_WEIGHTS),
        "performance_trends": performance_trends,
        "competency_breakdown": competency_breakdown,
        "skill_performance": skill_performance,
        "category_breakdown": category_breakdown,
        "difficulty_breakdown": difficulty_breakdown,
        "speech_trends": speech_trends,
        "recommendations": recommendations,
    }
