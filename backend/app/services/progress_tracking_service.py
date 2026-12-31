import json
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.interview import InterviewSession, QuestionAnswerEvaluation


def _jload(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _round1(val: float) -> float:
    return round(max(0.0, min(100.0, float(val))), 1)


def _pct_change(first: float, latest: float) -> Optional[float]:
    if first <= 0:
        return None
    return round(((latest - first) / first) * 100.0, 1)


class InterviewProgressTrackingService:
    """
    Compares ONLY completed mock interviews that have real QuestionAnswerEvaluation records.
    Never creates sample historical interviews or fabricates improvement percentages.
    """

    @classmethod
    def build_progress_report(cls, db: Session, user_id: str) -> Dict[str, Any]:
        completed_sessions = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.user_id == user_id,
                InterviewSession.status == "completed",
            )
            .order_by(InterviewSession.created_at.asc())
            .all()
        )

        # Keep only sessions with actual evaluated answer records
        valid_snapshots: List[Dict[str, Any]] = []
        topic_history: Dict[str, List[float]] = defaultdict(list)
        mistake_counter: Counter = Counter()
        incorrect_topic_counter: Counter = Counter()

        for s in completed_sessions:
            q_evals = (
                db.query(QuestionAnswerEvaluation)
                .filter(QuestionAnswerEvaluation.session_id == s.id)
                .order_by(QuestionAnswerEvaluation.question_index.asc())
                .all()
            )
            if not q_evals:
                continue

            tech_vals, comm_vals, ps_vals, rel_vals, overall_vals = [], [], [], [], []
            session_mistakes_seen = set()
            session_incorrect_seen = set()

            for qe in q_evals:
                cs = _jload(qe.criteria_scores, {})
                tech_vals.append((float(cs.get("technical_correctness", 0.0)) * 0.6 + float(cs.get("conceptual_understanding", 0.0)) * 0.4) * 10.0)
                comm_vals.append(float(cs.get("explanation_quality", 0.0)) * 10.0)
                ps_vals.append((float(cs.get("problem_solving", 0.0)) * 0.65 + float(cs.get("completeness", 0.0)) * 0.35) * 10.0)
                rel_vals.append(float(cs.get("answer_relevance", 0.0)) * 10.0)
                overall_vals.append(float(qe.score_out_of_10) * 10.0)

                topic = (qe.related_skill or qe.category or "General").strip()
                topic_history[topic].append(_round1(float(qe.score_out_of_10) * 10.0))

                for m in _jload(qe.technical_mistakes, []):
                    norm_m = str(m).strip()
                    if norm_m and norm_m not in session_mistakes_seen:
                        session_mistakes_seen.add(norm_m)
                        mistake_counter[norm_m] += 1

                if qe.evaluation_status in ("Incorrect", "Unanswered"):
                    if topic not in session_incorrect_seen:
                        session_incorrect_seen.add(topic)
                        incorrect_topic_counter[topic] += 1

            idx = len(valid_snapshots) + 1
            dt_iso = s.completed_at.isoformat() if s.completed_at else (s.created_at.isoformat() if s.created_at else None)
            valid_snapshots.append({
                "interview_number": idx,
                "label": f"Interview {idx}",
                "session_id": s.id,
                "date": dt_iso,
                "role_title": s.role_title,
                "category": s.interview_type,
                "difficulty": s.difficulty,
                "overall_score": _round1(sum(overall_vals) / len(overall_vals)),
                "technical_knowledge": _round1(sum(tech_vals) / len(tech_vals)),
                "communication": _round1(sum(comm_vals) / len(comm_vals)),
                "problem_solving": _round1(sum(ps_vals) / len(ps_vals)),
                "answer_relevance": _round1(sum(rel_vals) / len(rel_vals)),
            })

        count = len(valid_snapshots)
        if count < 2:
            return {
                "comparison_available": False,
                "valid_interviews_count": count,
                "status_message": (
                    "Complete at least 2 evaluated mock interviews to track progress and improvement percentages."
                    if count == 0
                    else "Only 1 evaluated mock interview found. Complete a second mock interview to compare your progress."
                ),
                "trend_series": valid_snapshots,
                "improvements": None,
                "improved_skills": [],
                "declined_skills": [],
                "weak_topics_improved": [],
                "topics_remaining_weak": [],
                "repeated_mistakes": [],
                "repeated_incorrect_answers": [],
                "recommended_next_topics": [],
            }

        first = valid_snapshots[0]
        latest = valid_snapshots[-1]

        def _metric_delta(key: str) -> Dict[str, Any]:
            delta = round(latest[key] - first[key], 1)
            return {
                "first": first[key],
                "latest": latest[key],
                "delta_points": delta,
                "improvement_percentage": _pct_change(first[key], latest[key]),
            }

        improvements = {
            "overall": _metric_delta("overall_score"),
            "technical_knowledge": _metric_delta("technical_knowledge"),
            "communication": _metric_delta("communication"),
            "problem_solving": _metric_delta("problem_solving"),
            "answer_relevance": _metric_delta("answer_relevance"),
        }

        improved_skills: List[Dict[str, Any]] = []
        declined_skills: List[Dict[str, Any]] = []
        weak_topics_improved: List[Dict[str, Any]] = []
        topics_remaining_weak: List[Dict[str, Any]] = []

        # Pillar changes
        pillar_names = {
            "technical_knowledge": "Technical Knowledge",
            "communication": "Communication",
            "problem_solving": "Problem Solving",
            "answer_relevance": "Answer Relevance",
        }
        for key, label in pillar_names.items():
            d = improvements[key]["delta_points"]
            if d >= 5.0:
                improved_skills.append({"name": label, "first": first[key], "latest": latest[key], "delta_points": d})
            elif d <= -5.0:
                declined_skills.append({"name": label, "first": first[key], "latest": latest[key], "delta_points": d})

        # Topic-level history
        for topic, scores in topic_history.items():
            if len(scores) >= 2:
                delta = round(scores[-1] - scores[0], 1)
                if scores[0] < 60.0 and delta >= 5.0:
                    weak_topics_improved.append({"topic": topic, "first": scores[0], "latest": scores[-1], "delta_points": delta})
                elif delta <= -5.0:
                    declined_skills.append({"name": topic, "first": scores[0], "latest": scores[-1], "delta_points": delta})
            if scores[-1] < 60.0:
                topics_remaining_weak.append({"topic": topic, "latest_score": scores[-1]})

        repeated_mistakes = [
            {"mistake": m, "occurrences": cnt}
            for m, cnt in mistake_counter.most_common()
            if cnt >= 2
        ]
        repeated_incorrect_answers = [
            {"topic": t, "incorrect_sessions": cnt}
            for t, cnt in incorrect_topic_counter.most_common()
            if cnt >= 2
        ]

        # Build concrete next learning topics
        recommended_next_topics: List[str] = []
        for item in topics_remaining_weak:
            t = item["topic"]
            if t not in recommended_next_topics:
                recommended_next_topics.append(t)
        for item in repeated_incorrect_answers:
            t = item["topic"]
            if t not in recommended_next_topics:
                recommended_next_topics.append(t)
        for item in declined_skills:
            n = item["name"]
            if n not in recommended_next_topics:
                recommended_next_topics.append(n)

        return {
            "comparison_available": True,
            "valid_interviews_count": count,
            "status_message": f"Comparing {count} completed evaluated mock interviews ({first['label']} → {latest['label']}).",
            "trend_series": valid_snapshots,
            "improvements": improvements,
            "improved_skills": improved_skills,
            "declined_skills": declined_skills,
            "weak_topics_improved": weak_topics_improved,
            "topics_remaining_weak": topics_remaining_weak,
            "repeated_mistakes": repeated_mistakes,
            "repeated_incorrect_answers": repeated_incorrect_answers,
            "recommended_next_topics": recommended_next_topics[:6],
        }
