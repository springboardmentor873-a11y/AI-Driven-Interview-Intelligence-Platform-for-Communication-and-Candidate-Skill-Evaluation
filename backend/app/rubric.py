"""Scoring rubric. Source of truth: SmartHire AI spec PDF, section 7 (pp. 5-7).
Overall = Comm*30% + Conf*25% + Tech*30% + Prof*15%.
Rating: 90-100 Excellent | 75-89 Good | 60-74 Average | 40-59 Needs Improvement | <40 Poor."""

WEIGHTS = {"communication": 30, "confidence": 25, "technical_relevance": 30, "professionalism": 15}
PARAMS = {
    "communication": ["speech_clarity", "grammar_quality", "filler_word_frequency", "speaking_pace", "response_completeness"],
    "confidence": ["eye_contact_consistency", "facial_engagement", "response_hesitation", "speaking_confidence", "attention_level"],
    "technical_relevance": ["technical_accuracy", "keyword_relevance", "problem_solving_ability", "domain_knowledge", "answer_completeness"],
    "professionalism": ["time_management", "response_organization", "professional_communication", "interview_etiquette"],
}
assert sum(WEIGHTS.values()) == 100


def rating(score: float) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Average"
    if score >= 40:
        return "Needs Improvement"
    return "Poor"


def combine(category_scores: dict[str, float | None]) -> dict:
    """Weighted overall. If a category has no data it is excluded and the remaining weights are
    renormalised; `complete`/`coverage` report this so partial scores are never presented as full."""
    avail = {k: v for k, v in category_scores.items() if v is not None}
    w = sum(WEIGHTS[k] for k in avail)
    if not avail:
        return {"overall": None, "rating": None, "coverage": 0.0, "complete": False}
    overall = round(sum(v * WEIGHTS[k] for k, v in avail.items()) / w, 1)
    return {"overall": overall, "rating": rating(overall), "coverage": w / 100, "complete": w == 100}
