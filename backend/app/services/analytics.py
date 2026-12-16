"""Candidate analytics: trends, skill-wise performance, and weak-area prediction."""
from typing import Any

from sqlalchemy.orm import Session

from ..models import Answer, InterviewSession, Question
from .feedback import SUB_LABELS

CATS = ["communication", "confidence", "technical", "professionalism"]


def _slope(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    xs = list(range(n))
    mx, my = sum(xs) / n, sum(values) / n
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, values)) / den if den else 0.0


def candidate_analytics(db: Session, user_id: int) -> dict:
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id, InterviewSession.status == "completed")
        .order_by(InterviewSession.completed_at.asc())
        .all()
    )
    pending = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id, InterviewSession.status.in_(["created", "scheduled", "in_progress"]))
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
    trend = [
        {
            "session_id": s.id,
            "date": s.completed_at.isoformat() if s.completed_at else None,
            "title": s.title,
            "type": s.interview_type,
            "overall": s.overall_score,
            **{c: getattr(s, f"{c}_score") for c in CATS},
        }
        for s in sessions
    ]
    def _mean(key: str) -> float | None:
        vals = [t[key] for t in trend if t[key] is not None]
        return round(sum(vals) / len(vals), 1) if vals else None

    averages = {c: _mean(c) for c in CATS + ["overall"]}

    # skill-wise: average technical score per question skill/category
    skill_rows = (
        db.query(Question.skill, Question.category, Answer.scores)
        .join(Answer, Answer.question_id == Question.id)
        .join(InterviewSession, InterviewSession.id == Question.session_id)
        .filter(InterviewSession.user_id == user_id, InterviewSession.status == "completed")
        .all()
    )
    skills: dict[str, list[float]] = {}
    type_scores: dict[str, list[float]] = {}
    for skill, cat, scores in skill_rows:
        t = (scores or {}).get("categories", {}).get("technical", {}).get("score")
        if t is None:
            continue
        skills.setdefault(skill or cat, []).append(t)
        type_scores.setdefault(cat, []).append(t)
    rows: list[dict[str, Any]] = [{"skill": k, "score": round(sum(v) / len(v), 1), "answers": len(v)} for k, v in skills.items()]
    skill_wise = sorted(rows, key=lambda x: float(x["score"]))

    # weak-area prediction: low recent average and/or declining trend in sub-skills
    series: dict[str, list[float]] = {}
    for s in sessions[-8:]:
        for _c, subs in (s.breakdown or {}).get("sub_scores", {}).items():
            for k, v in subs.items():
                series.setdefault(k, []).append(v)
    predictions: list[dict[str, Any]] = []
    for k, vals in series.items():
        recent = vals[-3:]
        avg = sum(recent) / len(recent)
        slope = _slope(vals)
        projected = max(0.0, min(100.0, vals[-1] + slope))
        risk = (70 - avg) + max(0, -slope) * 2
        if risk > 0:
            predictions.append({
                "area": SUB_LABELS.get(k, k), "key": k, "recent_average": round(avg, 1),
                "trend": "declining" if slope < -2 else "improving" if slope > 2 else "flat",
                "projected_next": round(projected, 1), "risk": round(risk, 1),
            })
    predictions.sort(key=lambda x: -float(x["risk"]))

    improvement = None
    if len(trend) >= 2 and trend[0]["overall"] is not None:
        scored = [t["overall"] for t in trend if t["overall"] is not None]
        improvement = round(scored[-1] - scored[0], 1) if len(scored) >= 2 else None

    return {
        "total_sessions": len(sessions),
        "pending_sessions": [
            {"id": s.id, "title": s.title, "status": s.status,
             "scheduled_at": s.scheduled_at.isoformat() if s.scheduled_at else None,
             "created_at": s.created_at.isoformat() if s.created_at else None,
             "answered": sum(1 for q in s.questions if q.answer is not None), "total": len(s.questions)} for s in pending
        ],
        "averages": averages,
        "best_score": max((t["overall"] for t in trend if t["overall"] is not None), default=None),
        "improvement": improvement,
        "trend": trend,
        "skill_wise": skill_wise,
        "by_type": {k: round(sum(v) / len(v), 1) for k, v in type_scores.items()},
        "weak_area_prediction": predictions[:5],
    }
