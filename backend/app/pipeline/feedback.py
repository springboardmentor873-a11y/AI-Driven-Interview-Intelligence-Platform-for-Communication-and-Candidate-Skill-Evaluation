"""Feedback that cites evidence. A point without a transcript span is not written."""
from __future__ import annotations

import json
from typing import Any

from ..services.feedback import RESOURCES, SUGGESTIONS
from ..services.llm import llm
from .evidence import TextIndex
from .scoring import CATEGORY_LABELS, PARAMETER_LABELS

STRONG, WEAK = 75.0, 60.0


def _cite(span: dict, item: dict) -> dict:
    return {"question_id": item["question_id"], "question_order": item["order"], "start": span.get("start"),
            "end": span.get("end"), "quote": span.get("quote", "")}


def answer_feedback(question, scores: dict, judged: dict, star: dict | None) -> dict:
    tips = []
    flat = []
    for cat, c in scores.get("categories", {}).items():
        for k, p in c.get("parameters", {}).items():
            if p.get("score") is not None and p.get("evidence"):
                flat.append((p["score"], cat, k, p))
    for score, _cat, k, p in sorted(flat, key=lambda x: x[0])[:3]:
        if score < 70:
            tips.append({"text": f"{PARAMETER_LABELS[k]}: {SUGGESTIONS.get(k, p['reason'])}", "parameter": k,
                         "evidence": p["evidence"][:2]})
    if star and question.category == "behavioral":
        for g in star["gaps"][:2]:
            tips.append({"text": g["message"], "parameter": "star", "evidence": [g["evidence"]] if g.get("evidence") else []})
    if judged.get("keywords_missed"):
        tips.append({"text": "Points a strong answer would also cover: " + ", ".join(judged["keywords_missed"][:5]) + ".",
                     "parameter": "keyword_relevance", "evidence": []})
    if judged.get("ai_feedback"):
        tips.insert(0, {"text": judged["ai_feedback"], "parameter": "overall", "evidence": []})
    return {"tips": tips[:5], "model_answer": judged.get("model_answer") or question.ideal_answer, "star": star}


def _best_evidence(items: list[dict], cat: str, key: str, highest: bool) -> tuple[dict | None, dict | None]:
    cands = []
    for it in items:
        p = (it.get("scores") or {}).get("categories", {}).get(cat, {}).get("parameters", {}).get(key)
        if p and p.get("score") is not None and p.get("evidence"):
            cands.append((p["score"], it, p))
    if not cands:
        return None, None
    s, it, p = (max if highest else min)(cands, key=lambda x: x[0])
    return it, p


def rules_session_feedback(agg: dict, items: list[dict], session) -> dict:
    subs = [(c, k, v) for c, d in agg.get("sub_scores", {}).items() for k, v in d.items()]
    strengths: list[dict[str, Any]] = []
    weaknesses: list[dict[str, Any]] = []
    suggestions: list[dict[str, Any]] = []
    for cat, key, val in sorted(subs, key=lambda x: -x[2]):
        if val < STRONG or len(strengths) >= 4:
            continue
        it, p = _best_evidence(items, cat, key, True)
        if it and p:
            strengths.append({"text": f"{PARAMETER_LABELS[key]} {val:.0f}. {p['reason']}", "parameter": key,
                              "evidence": [_cite(e, it) for e in p["evidence"][:2]]})
    for cat, key, val in sorted(subs, key=lambda x: x[2]):
        if val >= WEAK or len(weaknesses) >= 4:
            continue
        it, p = _best_evidence(items, cat, key, False)
        if it and p:
            ev = [_cite(e, it) for e in p["evidence"][:2]]
            weaknesses.append({"text": f"{PARAMETER_LABELS[key]} {val:.0f}. {p['reason']}", "parameter": key, "evidence": ev})
            if key in SUGGESTIONS:
                suggestions.append({"text": SUGGESTIONS[key], "parameter": key, "evidence": ev[:1]})
    for it in items:
        star = it.get("star")
        if star and star.get("missing") and len(suggestions) < 6:
            g = star["gaps"][0]
            suggestions.append({"text": f"Question {it['order']}: {g['message']}", "parameter": "star",
                                "evidence": [_cite(g["evidence"], it)] if g.get("evidence") else []})
    by_cat: dict[str, list[float]] = {}
    for it in items:
        t = (it.get("scores") or {}).get("categories", {}).get("technical", {}).get("score")
        if t is not None:
            by_cat.setdefault(it["category"], []).append(t)
    practice = []
    for c, v in sorted(((c, sum(v) / len(v)) for c, v in by_cat.items()), key=lambda x: x[1]):
        if v < 70:
            practice.append(f"Run another {c} round at {session.difficulty} difficulty; your content score there was {v:.0f}/100.")
    if (agg.get("confidence") or 100) < 65:
        practice.append("Do two short camera-on sessions focused only on starting within two seconds and looking at the lens.")
    if (agg.get("communication") or 100) < 65:
        practice.append("Record three 90-second answers and aim for under 3 filler words per 100 words.")
    if not practice:
        nxt = {"easy": "medium", "medium": "hard"}.get(session.difficulty)
        practice.append(f"Step up to a {nxt} {session.interview_type} round." if nxt else "Keep the level with a weekly hard round in a new domain.")
    keys = [k for _c, k, v in subs if v < WEAK]
    res_keys = [c for c in ("communication", "confidence") if agg.get(c) is not None and agg[c] < WEAK]
    res_keys += [c for c in by_cat if c in ("behavioral", "hr", "aptitude") and sum(by_cat[c]) / len(by_cat[c]) < 75]
    res_keys += sorted({str(it["skill"]) for it in items if it["category"] == "technical" and it.get("skill") in RESOURCES})
    seen, resources = set(), []
    for k in res_keys or ["communication"]:
        for r in RESOURCES.get(k or "", []):
            if r["name"] not in seen:
                seen.add(r["name"])
                resources.append(r)
    cats: dict[str, float] = {k: float(agg[k]) for k in CATEGORY_LABELS if agg.get(k) is not None}
    if agg.get("overall") is None:
        missing = ", ".join(CATEGORY_LABELS[c].lower() for c in agg.get("missing_categories", []))
        headline = f"Too little evidence for an overall score. {missing[:1].upper() + missing[1:]} couldn't be assessed; the categories below still stand."
    else:
        headline = _headline(float(agg["overall"]), cats, bool(agg.get("partial")))
    return {"headline": headline, "strengths": strengths, "weaknesses": weaknesses, "suggestions": suggestions[:6],
            "practice_recommendations": practice, "learning_resources": resources[:6], "generated_by": "rules",
            "unused_keys": keys}


PHRASE = {"communication": "clear communication", "confidence": "steady delivery",
          "technical": "technical substance", "professionalism": "professional polish"}


def _headline(overall: float, cats: dict[str, float], partial: bool) -> str:
    """A verdict a recruiter would write: how the round went, what carried it, where the next points are."""
    opener = ("A strong round." if overall >= 89.5 else "A solid round." if overall >= 74.5 else
              "A fair round with clear gaps." if overall >= 59.5 else "A rough round, but fixable." if overall >= 39.5
              else "This one didn't land.")
    if partial:
        opener = opener[:-1] + ", on fewer than four categories."
    if len(cats) < 2:
        return opener
    best = max(cats, key=lambda c: cats[c])
    worst = min(cats, key=lambda c: cats[c])
    if cats[best] - cats[worst] < 6:
        return f"{opener} Even across the board."
    lead = PHRASE.get(best, best)
    return f"{opener} {lead[:1].upper() + lead[1:]} carried it; {PHRASE.get(worst, worst)} is where the next points are."


def session_feedback(agg: dict, items: list[dict], session) -> dict:
    fb = rules_session_feedback(agg, items, session)
    if not llm.available or not items:
        return fb
    qa = [{"question_order": it["order"], "question": it["question"], "transcript": it["transcript"][:900]} for it in items[:8]]
    data, meta = llm.complete_json_meta(
        "You are an interview coach writing honest, specific feedback. Every point must quote the candidate word for "
        "word. Never comment on accent, appearance, expression or personal traits.",
        f"Scores: {json.dumps({k: agg.get(k) for k in ('communication', 'confidence', 'technical', 'professionalism', 'overall')})}\n"
        f"Answers: {json.dumps(qa)}\n"
        'Return JSON {"headline": "2 sentences", "strengths": [{"text": str, "question_order": int, "quote": str}], '
        '"weaknesses": [{"text": str, "question_order": int, "quote": str}]} with 2 to 3 items each.',
        1200, 0.3,
    )
    if not data:
        return fb
    indexes = {it["order"]: (it, TextIndex(it.get("words") or [])) for it in items}

    def validated(points) -> list[dict]:
        out = []
        for pt in points or []:
            if not isinstance(pt, dict):
                continue
            pair = indexes.get(pt.get("question_order"))
            if not pair:
                continue
            it, ix = pair
            loc = ix.locate_quote(str(pt.get("quote") or ""))
            if loc:
                out.append({"text": str(pt.get("text"))[:400], "parameter": "llm", "evidence": [_cite(ix.span(*loc), it)]})
        return out

    s, w = validated(data.get("strengths")), validated(data.get("weaknesses"))
    if s:
        fb["strengths"] = s
    if w:
        fb["weaknesses"] = w
    if data.get("headline") and (s or w):
        fb["headline"] = str(data["headline"])[:500]
    fb["generated_by"] = meta.provider if (s or w) else "rules"
    fb["provider"] = meta.as_dict()
    return fb


def recommendation(agg: dict) -> dict:
    """A recommendation for the recruiter. It is never applied automatically."""
    o = agg.get("overall")
    if o is None:
        return {"label": "Review manually", "detail": "Not enough evidence for an overall score."}
    if o >= 75:
        return {"label": "Recommend next round", "detail": f"Overall {o:.0f}/100 meets the Good band."}
    if o >= 60:
        return {"label": "Review carefully", "detail": f"Overall {o:.0f}/100 is in the Average band; check the weak areas and evidence."}
    return {"label": "Below the usual bar", "detail": f"Overall {o:.0f}/100. A recruiter must review the evidence before any decision."}
