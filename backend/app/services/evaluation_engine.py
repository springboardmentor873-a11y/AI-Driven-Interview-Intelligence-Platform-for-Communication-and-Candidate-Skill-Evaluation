import re
from typing import Dict, Any, List, Optional, Tuple

from app.services.filler_word_service import FillerWordDetectionService


DEFAULT_EVALUATION_WEIGHTS: Dict[str, float] = {
    "answer_relevance": 0.25,
    "keyword_skill_match": 0.20,
    "answer_completeness": 0.20,
    "communication_clarity": 0.15,
    "speech_pace": 0.10,
    "filler_word_control": 0.10,
}

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "have", "are",
    "was", "were", "will", "would", "could", "should", "about", "into", "when",
    "what", "where", "which", "how", "why", "can", "you", "they", "their", "them",
    "our", "had", "has", "been", "being", "than", "then", "also", "some", "more",
    "most", "very", "just", "over", "under", "time", "tell", "describe", "explain",
    "walk", "give", "example", "share", "experience", "role", "work", "working",
}

STAR_INDICATORS = {
    "situation": ["situation", "context", "background", "at my", "previous", "challenge", "problem", "incident", "project", "when we"],
    "task": ["task", "responsibility", "goal", "objective", "needed to", "required", "assigned", "owned", "my role"],
    "action": ["implemented", "designed", "built", "led", "refactored", "created", "developed", "optimized", "analyzed", "collaborated", "migrated", "introduced", "deployed"],
    "result": ["result", "outcome", "reduced", "increased", "improved", "saved", "delivered", "achieved", "impact", "percent", "%", "faster", "latency", "revenue", "uptime"],
}


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return round(max(lo, min(hi, float(val))), 1)


def _tokenize_content_words(text: str) -> List[str]:
    words = re.findall(r"\b[a-zA-Z0-9_+#.-]{2,}\b", (text or "").lower())
    return [w for w in words if w not in STOPWORDS and len(w) >= 3]


def normalize_weights(custom_weights: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """
    Validates and normalizes scoring weights so they always sum to 1.0.
    Strictly ignores non-scoring signals like eye_contact or emotion estimates.
    """
    allowed = set(DEFAULT_EVALUATION_WEIGHTS.keys())
    if not custom_weights:
        return dict(DEFAULT_EVALUATION_WEIGHTS)

    merged = dict(DEFAULT_EVALUATION_WEIGHTS)
    for k, v in custom_weights.items():
        if k in allowed and isinstance(v, (int, float)) and v >= 0:
            merged[k] = float(v)

    total = sum(merged.values())
    if total <= 0:
        return dict(DEFAULT_EVALUATION_WEIGHTS)

    return {k: round(v / total, 4) for k, v in merged.items()}


class InterviewEvaluationEngine:
    """
    Deterministic, transparent, and configurable AI Interview Evaluation Engine.

    Evaluates real candidate transcripts and Milestone 3 analysis metrics:
      1. Answer Relevance (25%)
      2. Keyword & Skill Matching (20%)
      3. Answer Completeness & STAR Coverage (20%)
      4. Communication Clarity (15%)
      5. Speech Pace / WPM (10%)
      6. Filler-Word Control (10%)

    NOTE: Eye-contact and vocal emotion estimates carry 0% weight and are NEVER
    used to independently determine candidate performance.
    """

    @staticmethod
    def get_criteria_info() -> Dict[str, Any]:
        return {
            "weights": DEFAULT_EVALUATION_WEIGHTS,
            "excluded_from_score": [
                "eye_contact_percentage",
                "vocal_emotion_estimates",
            ],
            "note": (
                "Eye-contact tracking and vocal emotion indicators are optional self-coaching "
                "context only (0% score weight) and never independently determine candidate performance."
            ),
            "categories": {
                "answer_relevance": "Measures lexical/topic alignment between the question prompt and the candidate's response.",
                "keyword_skill_match": "Matches required role skills and core technical/domain concepts referenced in the answer.",
                "answer_completeness": "Evaluates depth, word count adequacy, STAR structure coverage, and quantifiable outcomes.",
                "communication_clarity": "Evaluates sentence structure, pacing readability, and concise articulation.",
                "speech_pace": "Scores speaking cadence (WPM) relative to the optimal 115–160 WPM interview range.",
                "filler_word_control": "Derived directly from FillerWordDetectionService filler-word percentage.",
            },
        }

    @classmethod
    def score_single_answer(
        cls,
        question_text: str,
        transcript: str,
        category: str = "General",
        related_skill: str = "",
        required_skills: Optional[List[str]] = None,
        expected_answer_points: Optional[List[str]] = None,
        duration_seconds: float = 60.0,
        weights: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        active_weights = normalize_weights(weights)
        text = (transcript or "").strip()
        text_lower = text.lower()

        words = re.findall(r"\b[A-Za-z0-9'-]+\b", text)
        word_count = len(words)

        if word_count == 0:
            zero_cats = {k: 0.0 for k in DEFAULT_EVALUATION_WEIGHTS}
            return {
                "overall_score": 0.0,
                "category_scores": zero_cats,
                "matched_skills": [],
                "missing_skills": list(required_skills or []),
                "word_count": 0,
                "wpm": 0.0,
                "filler_percentage": 0.0,
                "filler_count": 0,
                "feedback": "No answer content provided for evaluation.",
            }

        # 1. Answer Relevance (question prompt + expected points overlap)
        q_tokens = set(_tokenize_content_words(question_text))
        for pt in (expected_answer_points or []):
            q_tokens.update(_tokenize_content_words(pt))
        a_tokens = set(_tokenize_content_words(text))

        if q_tokens:
            overlap = q_tokens.intersection(a_tokens)
            # Soft curve: matching >= 25% of prompt/rubric tokens is strong relevance
            raw_rel = (len(overlap) / max(len(q_tokens), 1)) * 185.0
            relevance = _clamp(max(25.0, raw_rel + (18.0 if word_count >= 30 else 0.0)))
        else:
            relevance = _clamp(60.0 if word_count >= 25 else 35.0)

        # 2. Keyword & Skill Matching
        target_skills: List[str] = []
        if related_skill and related_skill.lower() not in ("general", "all", "core competency"):
            target_skills.append(related_skill)
        for sk in (required_skills or []):
            if sk and sk not in target_skills:
                target_skills.append(sk)

        matched_skills: List[str] = []
        missing_skills: List[str] = []
        for sk in target_skills:
            sk_clean = sk.strip().lower()
            if not sk_clean:
                continue
            if sk_clean in text_lower or any(tok in text_lower for tok in sk_clean.split() if len(tok) >= 4):
                matched_skills.append(sk)
            else:
                missing_skills.append(sk)

        if target_skills:
            ratio = len(matched_skills) / len(target_skills)
            skill_score = _clamp(35.0 + ratio * 65.0)
        else:
            # Domain technical/action keyword density fallback
            domain_hits = sum(1 for k in STAR_INDICATORS["action"] + STAR_INDICATORS["result"] if k in text_lower)
            skill_score = _clamp(45.0 + min(50.0, domain_hits * 9.0))

        # 3. Answer Completeness (depth + STAR coverage + metrics)
        if word_count < 15:
            depth_score = 22.0
        elif word_count < 35:
            depth_score = 45.0
        elif word_count < 65:
            depth_score = 68.0
        elif word_count <= 280:
            depth_score = 88.0
        else:
            depth_score = 78.0  # Very long answers risk rambling

        star_hits = 0
        for pillar_kws in STAR_INDICATORS.values():
            if any(kw in text_lower for kw in pillar_kws):
                star_hits += 1
        star_bonus = star_hits * 4.0  # up to +16
        has_metric = bool(re.search(r"\b\d+(\.\d+)?\s*(%|x|ms|s|sec|min|hr|k|m|\$)?\b", text_lower))
        metric_bonus = 6.0 if has_metric else 0.0
        completeness = _clamp(depth_score * 0.8 + star_bonus + metric_bonus)

        # 4. Communication Clarity (sentence structure & readability)
        sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
        num_sentences = max(1, len(sentences))
        avg_sent_len = word_count / num_sentences
        if 10 <= avg_sent_len <= 24:
            clarity = 90.0
        elif 6 <= avg_sent_len < 10 or 24 < avg_sent_len <= 32:
            clarity = 76.0
        else:
            clarity = 58.0
        if num_sentences >= 2 and word_count >= 25:
            clarity = min(96.0, clarity + 4.0)
        clarity = _clamp(clarity)

        # 5. Speech Pace (WPM)
        eff_dur = max(10.0, float(duration_seconds or 60.0))
        wpm = round((word_count / eff_dur) * 60.0, 1)
        if 115 <= wpm <= 160:
            pace = 94.0
        elif 95 <= wpm < 115 or 160 < wpm <= 180:
            pace = 80.0
        elif 70 <= wpm < 95 or 180 < wpm <= 205:
            pace = 66.0
        else:
            pace = 52.0
        pace = _clamp(pace)

        # 6. Filler-Word Control (from Milestone 3 FillerWordDetectionService)
        fw_res = FillerWordDetectionService.analyze_text(text, eff_dur)
        filler_pct = float(fw_res["filler_percentage"])
        filler_count = int(fw_res["total_filler_words"])
        if filler_pct <= 1.0:
            filler_control = 96.0
        elif filler_pct <= 2.5:
            filler_control = 86.0
        elif filler_pct <= 4.5:
            filler_control = 72.0
        elif filler_pct <= 7.0:
            filler_control = 56.0
        else:
            filler_control = max(25.0, 56.0 - (filler_pct - 7.0) * 4.5)
        filler_control = _clamp(filler_control)

        category_scores = {
            "answer_relevance": relevance,
            "keyword_skill_match": skill_score,
            "answer_completeness": completeness,
            "communication_clarity": clarity,
            "speech_pace": pace,
            "filler_word_control": filler_control,
        }

        weighted_overall = sum(category_scores[k] * active_weights[k] for k in active_weights)
        weighted_overall = _clamp(weighted_overall)

        # Construct targeted per-question feedback
        notes = []
        if relevance >= 75:
            notes.append("Directly addressed the prompt.")
        else:
            notes.append("Tie your response more explicitly to the specific question asked.")
        if matched_skills:
            notes.append(f"Referenced relevant skills ({', '.join(matched_skills[:3])}).")
        elif missing_skills:
            notes.append(f"Consider mentioning key skills such as {', '.join(missing_skills[:2])}.")
        if filler_count >= 3:
            notes.append(f"Reduce filler words ({filler_count} detected, {filler_pct}%).")
        if has_metric:
            notes.append("Strong use of quantifiable results.")

        return {
            "overall_score": weighted_overall,
            "category_scores": category_scores,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "word_count": word_count,
            "wpm": wpm,
            "filler_percentage": filler_pct,
            "filler_count": filler_count,
            "feedback": " ".join(notes),
        }

    @classmethod
    def evaluate_session(
        cls,
        answers: List[Dict[str, Any]],
        required_skills: Optional[List[str]] = None,
        generated_questions: Optional[List[Dict[str, Any]]] = None,
        custom_weights: Optional[Dict[str, float]] = None,
        optional_context_notes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        active_weights = normalize_weights(custom_weights)

        if not answers:
            return {
                "overall_score": 0.0,
                "performance_tier": "Needs Practice",
                "scoring_weights": active_weights,
                "category_scores": {k: 0.0 for k in DEFAULT_EVALUATION_WEIGHTS},
                "question_evaluations": [],
                "strengths": [],
                "weaknesses": ["No answered interview questions found to evaluate."],
                "recommendations": ["Complete at least one interview question to generate a comprehensive evaluation."],
                "ai_feedback": "No submitted answers were available for evaluation.",
                "optional_context_notes": optional_context_notes or [],
            }

        # Map question metadata by id/text for rubric enrichment
        q_lookup_by_id: Dict[str, Dict[str, Any]] = {}
        q_lookup_by_text: Dict[str, Dict[str, Any]] = {}
        for gq in (generated_questions or []):
            if gq.get("id"):
                q_lookup_by_id[gq["id"]] = gq
            if gq.get("question_text"):
                q_lookup_by_text[gq["question_text"].strip().lower()] = gq

        q_evals: List[Dict[str, Any]] = []
        all_matched: List[str] = []
        all_missing: List[str] = []

        for ans in answers:
            q_text = ans.get("question_text", "")
            meta = q_lookup_by_id.get(ans.get("question_id") or "") or q_lookup_by_text.get(q_text.strip().lower()) or {}
            res = cls.score_single_answer(
                question_text=q_text,
                transcript=ans.get("transcript", ""),
                category=ans.get("category", meta.get("category", "General")),
                related_skill=meta.get("related_skill", ""),
                required_skills=required_skills,
                expected_answer_points=meta.get("expected_answer_points", []),
                duration_seconds=float(ans.get("duration_seconds") or 60.0),
                weights=active_weights,
            )
            res["question_text"] = q_text
            res["category"] = ans.get("category", meta.get("category", "General"))
            res["transcript"] = ans.get("transcript", "")
            res["answer_id"] = ans.get("id")
            q_evals.append(res)
            all_matched.extend(res["matched_skills"])
            all_missing.extend(res["missing_skills"])

        n = len(q_evals)
        agg_cats: Dict[str, float] = {}
        for k in DEFAULT_EVALUATION_WEIGHTS:
            agg_cats[k] = _clamp(sum(q["category_scores"][k] for q in q_evals) / n)

        overall_score = _clamp(sum(agg_cats[k] * active_weights[k] for k in active_weights))
        tier = cls._classify_tier(overall_score)

        strengths, weaknesses, recommendations = cls._build_insights(
            agg_cats=agg_cats,
            unique_matched=sorted(set(all_matched)),
            unique_missing=sorted(set(all_missing) - set(all_matched)),
            overall_score=overall_score,
        )

        top_cat = max(agg_cats.items(), key=lambda x: x[1])
        low_cat = min(agg_cats.items(), key=lambda x: x[1])
        label_map = {
            "answer_relevance": "Answer Relevance",
            "keyword_skill_match": "Keyword & Skill Matching",
            "answer_completeness": "Answer Completeness",
            "communication_clarity": "Communication Clarity",
            "speech_pace": "Speech Pace",
            "filler_word_control": "Filler-Word Control",
        }
        ai_feedback = (
            f"Evaluated {n} interview answer{'s' if n != 1 else ''} using transparent weighted criteria, "
            f"achieving an overall score of {overall_score}/100 ({tier}). "
            f"Your strongest dimension was {label_map[top_cat[0]]} ({top_cat[1]}/100), "
            f"while {label_map[low_cat[0]]} ({low_cat[1]}/100) offers the highest opportunity for improvement."
        )

        return {
            "overall_score": overall_score,
            "performance_tier": tier,
            "scoring_weights": active_weights,
            "category_scores": agg_cats,
            "question_evaluations": q_evals,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendations": recommendations,
            "ai_feedback": ai_feedback,
            "optional_context_notes": optional_context_notes or [],
        }

    @staticmethod
    def _classify_tier(score: float) -> str:
        if score >= 88:
            return "Exceptional"
        if score >= 76:
            return "Strong"
        if score >= 62:
            return "Proficient"
        if score >= 45:
            return "Developing"
        return "Needs Practice"

    @staticmethod
    def _build_insights(
        agg_cats: Dict[str, float],
        unique_matched: List[str],
        unique_missing: List[str],
        overall_score: float,
    ) -> Tuple[List[str], List[str], List[str]]:
        strengths: List[str] = []
        weaknesses: List[str] = []
        recommendations: List[str] = []

        if agg_cats["answer_relevance"] >= 75:
            strengths.append(f"Strong answer relevance ({agg_cats['answer_relevance']}/100)—responses stayed focused on the prompt.")
        else:
            weaknesses.append(f"Answer relevance can improve ({agg_cats['answer_relevance']}/100)—some responses drifted from the core question.")
            recommendations.append("Start each answer with a 1-sentence headline directly answering the prompt before diving into details.")

        if agg_cats["keyword_skill_match"] >= 72:
            matched_str = f" ({', '.join(unique_matched[:4])})" if unique_matched else ""
            strengths.append(f"Good domain and skill alignment ({agg_cats['keyword_skill_match']}/100){matched_str}.")
        else:
            weaknesses.append(f"Limited target skill coverage ({agg_cats['keyword_skill_match']}/100).")
            if unique_missing:
                recommendations.append(f"Explicitly discuss experience with key role skills such as {', '.join(unique_missing[:3])}.")
            else:
                recommendations.append("Weave specific tools, frameworks, and architectural trade-offs into technical answers.")

        if agg_cats["answer_completeness"] >= 75:
            strengths.append(f"Comprehensive answers ({agg_cats['answer_completeness']}/100) with solid structure and depth.")
        else:
            weaknesses.append(f"Answers lacked full depth or measurable outcomes ({agg_cats['answer_completeness']}/100).")
            recommendations.append("Use the STAR framework (Situation, Task, Action, Result) and quantify at least one impact metric per story.")

        if agg_cats["communication_clarity"] >= 75:
            strengths.append(f"Clear, well-structured communication ({agg_cats['communication_clarity']}/100).")
        else:
            weaknesses.append(f"Sentence structure/clarity can be tightened ({agg_cats['communication_clarity']}/100).")
            recommendations.append("Break long explanations into crisp 15–20 word sentences with clear transitions.")

        if agg_cats["speech_pace"] >= 80:
            strengths.append(f"Well-measured speaking pace ({agg_cats['speech_pace']}/100).")
        else:
            weaknesses.append(f"Speaking pace was outside the ideal 115–160 WPM window ({agg_cats['speech_pace']}/100).")
            recommendations.append("Practice answering timed questions at a steady 120–150 WPM cadence.")

        if agg_cats["filler_word_control"] >= 80:
            strengths.append(f"Crisp verbal fluency with minimal filler words ({agg_cats['filler_word_control']}/100).")
        else:
            weaknesses.append(f"Frequent filler words reduced polish ({agg_cats['filler_word_control']}/100).")
            recommendations.append("Replace 'um', 'uh', 'like', and 'basically' with brief 1-second silent pauses.")

        if not strengths:
            strengths.append("Completed interview evaluation baseline—ready for targeted iteration.")
        if not weaknesses:
            weaknesses.append("No major weaknesses detected; focus on advanced edge-case depth.")
        if not recommendations:
            recommendations.append("Practice harder system design prompts to push past 90+ overall performance.")

        return strengths, weaknesses, recommendations
