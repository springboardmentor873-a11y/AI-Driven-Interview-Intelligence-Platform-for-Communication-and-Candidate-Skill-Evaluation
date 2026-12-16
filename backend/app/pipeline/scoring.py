"""The spec's scoring model, exactly as written, with evidence-or-abstain.

Overall = Communication x 0.30 + Confidence x 0.25 + Technical Relevance x 0.30 + Professionalism x 0.15

Each category is the mean of its parameters that have evidence. A category needs at least two parameters
with evidence; otherwise it is "insufficient evidence". The overall needs at least three categories; missing
weight is redistributed proportionally and the result is labelled partial. Fewer than three: no overall.
Rating bands use the score rounded half-up to an integer.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .evidence import TextIndex
from .rubric import LEVEL_TO_SCORE

WEIGHTS = {"communication": 0.30, "confidence": 0.25, "technical": 0.30, "professionalism": 0.15}
CATEGORY_PARAMETERS = {
    "communication": ["speech_clarity", "grammar_quality", "filler_words", "speaking_pace", "response_completeness"],
    "confidence": ["eye_contact", "facial_engagement", "response_hesitation", "speaking_confidence", "attention_level"],
    "technical": ["technical_accuracy", "keyword_relevance", "problem_solving", "domain_knowledge", "answer_completeness"],
    "professionalism": ["time_management", "response_organization", "professional_communication", "interview_etiquette"],
}
PARAMETER_LABELS = {
    "speech_clarity": "Speech clarity", "grammar_quality": "Grammar quality", "filler_words": "Filler-word frequency",
    "speaking_pace": "Speaking pace", "response_completeness": "Response completeness",
    "eye_contact": "Eye-contact consistency", "facial_engagement": "Facial engagement",
    "response_hesitation": "Response hesitation", "speaking_confidence": "Speaking confidence",
    "attention_level": "Attention level", "technical_accuracy": "Technical accuracy",
    "keyword_relevance": "Keyword relevance", "problem_solving": "Problem-solving ability",
    "domain_knowledge": "Domain knowledge", "answer_completeness": "Answer completeness",
    "time_management": "Time management", "response_organization": "Response organisation",
    "professional_communication": "Professional communication", "interview_etiquette": "Interview etiquette",
}
CATEGORY_LABELS = {"communication": "Communication", "confidence": "Confidence",
                   "technical": "Technical relevance", "professionalism": "Professionalism"}
BANDS = [(90, "Excellent"), (75, "Good"), (60, "Average"), (40, "Needs Improvement")]
MIN_PARAMETERS = 2
MIN_CATEGORIES = 3
TARGET_WORDS = {"technical": (80, 220), "behavioral": (120, 300), "hr": (60, 200), "aptitude": (12, 90)}


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def round_half_up(v: float) -> int:
    return int(Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def rating_for(score: float | None) -> str | None:
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return None
    s = round_half_up(score)
    for floor, label in BANDS:
        if s >= floor:
            return label
    return "Poor"


def category_score(params: dict[str, dict]) -> float | None:
    vals = [p["score"] for p in params.values() if p.get("score") is not None]
    if len(vals) < MIN_PARAMETERS:
        return None
    return round(sum(vals) / len(vals), 1)


def overall_score(categories: dict[str, float | None], weights: dict[str, float] | None = None) -> dict:
    w = weights or WEIGHTS
    avail = {k: v for k, v in categories.items() if v is not None and k in w}
    if len(avail) < MIN_CATEGORIES:
        return {"overall": None, "partial": True, "weights_used": {}, "status": "insufficient",
                "missing": [k for k in w if k not in avail]}
    total_w = sum(w[k] for k in avail)
    used = {k: w[k] / total_w for k in avail}
    value = sum(avail[k] * used[k] for k in avail)
    return {"overall": round(value, 1), "partial": len(avail) < len(w), "weights_used": used,
            "status": "ok" if len(avail) == len(w) else "partial", "missing": [k for k in w if k not in avail]}


# ----- parameter builders -----------------------------------------------------

def _p(score: float | None, basis: str, reason: str, evidence: list[dict] | None = None, **extra) -> dict:
    return {"score": None if score is None else round(clamp(score), 1), "basis": basis,
            "status": "ok" if score is not None else "insufficient", "reason": reason,
            "evidence": evidence or [], **extra}


def _window(words: list[dict], label: str) -> list[dict]:
    if not words:
        return []
    return [{"start": words[0]["start"], "end": words[-1]["end"], "i0": 0, "i1": len(words) - 1,
             "quote": " ".join(w["w"] for w in words[:12]) + (" ..." if len(words) > 12 else ""), "label": label}]


def measured_parameters(question, words: list[dict], m: dict, vision: dict, duration: float) -> dict[str, dict]:
    ix = TextIndex(words)
    n = len(words)
    whole = _window(words, "whole answer")
    out: dict[str, dict] = {}
    # Communication
    probs = [(i, w["p"]) for i, w in enumerate(words) if w.get("p") is not None]
    if len(probs) >= 5:
        mean = sum(p for _, p in probs) / len(probs)
        worst = sorted(probs, key=lambda x: x[1])[:3]
        src = "Whisper word confidence" if m.get("word_level") else "browser recogniser confidence"
        out["speech_clarity"] = _p((mean - 0.5) / 0.45 * 100, "measured",
                                   f"Recognised with {mean * 100:.0f}% average confidence ({src}). Measures intelligibility, not accent.",
                                   [{**ix.span(i, i, pad=2), "label": "least clear words"} for i, _ in worst])
    else:
        out["speech_clarity"] = _p(None, "measured", "No recogniser confidence available for this answer.")
    if n >= 15:
        g = m.get("grammar_issues") or []
        per100 = len(g) / n * 100
        out["grammar_quality"] = _p(100 - per100 * 18 - len(g) * 4, "measured",
                                    f"{len(g)} grammar issue(s) in {n} words." if g else f"No common grammar errors in {n} words.",
                                    [dict(x) for x in g[:4]] or whole)
        fr = m.get("filler_rate") or 0.0
        fl = m.get("fillers") or []
        out["filler_words"] = _p(100 if fr <= 2 else 100 - (fr - 2) * 7, "measured",
                                 f"{len(fl)} filler word(s), {fr:.1f} per 100 words (target 2 or fewer).",
                                 [dict(x) for x in fl[:5]] or whole)
    else:
        out["grammar_quality"] = _p(None, "measured", f"Only {n} words; at least 15 are needed.")
        out["filler_words"] = _p(None, "measured", f"Only {n} words; at least 15 are needed.")
    typed = bool(m.get("typed"))
    wpm = m.get("wpm")
    lo, hi = m.get("wpm_target") or (130, 160)
    if typed:
        out["speaking_pace"] = _p(None, "measured", "The answer was typed, so there is no speech to time.")
    elif wpm:
        dist = 0 if lo <= wpm <= hi else (lo - wpm if wpm < lo else wpm - hi)
        out["speaking_pace"] = _p(100 - dist * 1.6, "measured",
                                  f"{wpm:.0f} wpm (target {lo} to {hi}), over {m.get('speaking_time_sec')} s of speech"
                                  + ("" if m.get("word_level") else ", timing estimated") + ".", whole)
    else:
        out["speaking_pace"] = _p(None, "measured", "Less than 3 seconds of speech; pace cannot be measured.")
    tlo, thi = TARGET_WORDS.get(question.category, (60, 220))
    if n:
        comp = 100 * n / tlo if n < tlo else 100 if n <= thi else clamp(100 - (n - thi) / thi * 30, 70)
        out["response_completeness"] = _p(comp, "measured", f"{n} words (target {tlo} to {thi} for {question.category} answers).",
                                          [{**ix.span(max(0, n - 12), n - 1), "label": "how the answer ends"}])
    else:
        out["response_completeness"] = _p(None, "measured", "No answer was transcribed.")
    # Confidence (camera signals are presence and orientation only; expression is never scored)
    frames = (vision or {}).get("frames", 0) or 0
    cam_win = whole or ([{"start": 0, "end": round(duration, 2), "i0": 0, "i1": 0, "quote": "", "label": "camera window"}] if duration else [])
    if frames >= 10:
        ec = vision.get("eye_contact_ratio", 0) or 0
        pres = vision.get("face_presence_ratio", 0) or 0
        fwd = vision.get("head_forward_ratio", 0) or 0
        look = vision.get("lookaway_ratio")
        out["eye_contact"] = _p(min(100, ec / 0.7 * 100), "measured", f"Looked at the screen {ec * 100:.0f}% of the time the face was visible (target 70%).", cam_win)
        eng = (1 - look) if look is not None else pres
        out["facial_engagement"] = _p(eng * 100, "measured",
                                      f"Face visible and turned to the screen {eng * 100:.0f}% of the answer. Based on presence and orientation, never on expression.",
                                      cam_win)
        out["attention_level"] = _p(fwd * pres * 100, "measured", f"Facing the screen {fwd * 100:.0f}% of the time, on camera {pres * 100:.0f}%.", cam_win)
    else:
        for k in ("eye_contact", "facial_engagement", "attention_level"):
            out[k] = _p(None, "measured", "Camera analysis was off or the face was not visible.")
    latency = m.get("first_speech_sec")
    if latency is None:
        latency = (vision or {}).get("first_speech_latency_sec")
    longp = m.get("long_pauses") or []
    if typed:
        out["response_hesitation"] = _p(None, "measured", "The answer was typed, so speech start and pauses were not measured.")
    elif n and latency is not None:
        hes = 100 if latency <= 2 else clamp(100 - (latency - 2) * 9, 30)
        hes -= min(30, len(longp) * 8)
        first = [{**ix.span(0, min(n - 1, 5)), "label": "first words"}] if n else []
        out["response_hesitation"] = _p(hes, "measured",
                                        f"Started speaking after {latency:.1f} s; {len(longp)} pause(s) of 2 s or more.",
                                        [dict(p, quote="(silence)") for p in longp[:3]] + first)
    else:
        out["response_hesitation"] = _p(None, "measured", "Start time of speech was not measured.")
    if n >= 15:
        hedges = m.get("hedges") or []
        out["speaking_confidence"] = _p(100 - len(hedges) * 9 - max(0, (m.get("filler_rate") or 0) - 3) * 3, "measured",
                                        f"{len(hedges)} hedging phrase(s) such as 'I think' or 'maybe'." if hedges else "Assertive language, no hedging phrases.",
                                        [dict(h) for h in hedges[:4]] or whole)
    else:
        out["speaking_confidence"] = _p(None, "measured", f"Only {n} words; at least 15 are needed.")
    # Professionalism (measured parts)
    limit = question.time_limit_sec or 120
    if duration > 0:
        r = duration / limit
        tm = (100 if r <= 0.9 else 90) if 0.25 <= r <= 1.02 else (max(30, r / 0.25 * 100) if r < 0.25 else 60)
        out["time_management"] = _p(tm, "measured", f"Used {duration:.0f} s of {limit} s ({r * 100:.0f}%).", cam_win)
    else:
        out["time_management"] = _p(None, "measured", "Answer duration was not recorded.")
    if n or frames:
        pres = (vision or {}).get("face_presence_ratio") if frames >= 10 else None
        et = (100 if n >= 5 else 25) if pres is None else (pres * 100 if n >= 5 else 25)
        out["interview_etiquette"] = _p(et, "measured",
                                        ("Answered the question" if n >= 5 else "Question effectively skipped")
                                        + (f" and stayed on camera {pres * 100:.0f}% of the time." if pres is not None else "."), cam_win)
    else:
        out["interview_etiquette"] = _p(None, "measured", "No answer recorded.")
    return out


def aptitude_accuracy(question, words: list[dict]) -> dict:
    from ..services.text_utils import numbers_in

    ix = TextIndex(words)
    text = " ".join(w["w"] for w in words)
    if not words:
        return _p(None, "measured", "No answer was transcribed.")
    try:
        target = float(question.correct_answer)
    except (TypeError, ValueError):
        return _p(None, "measured", "This question has no numeric answer key.")
    correct = any(abs(x - target) < 1e-6 for x in numbers_in(text))
    ev = []
    for i in range(len(words) - 1, -1, -1):
        if numbers_in(words[i]["w"]) or words[i]["w"].lower().strip(".,") in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"):
            ev = [{**ix.span(i, i, pad=5), "label": "final number"}]
            break
    return _p(100 if correct else 0, "measured",
              f"Correct final answer ({question.correct_answer})." if correct else f"Expected {question.correct_answer}; it was not stated.",
              ev or [{**ix.span(max(0, len(words) - 10), len(words) - 1), "label": "how the answer ends"}])


def judged_parameter(j: dict, anchors: dict | None) -> dict:
    lvl = j.get("level")
    score = j.get("score") if lvl is not None else None
    anchor = None
    if lvl is not None and anchors:
        anchor = anchors.get(str(int(round(lvl))))
    p = _p(score, "judged", j.get("rationale") or "", j.get("evidence"), level=lvl, anchor=anchor,
           run_levels=j.get("run_levels"))
    if j.get("status") == "unverified":
        p.update(status="unverified", score=None, claimed_level=j.get("claimed_level"),
                 unmatched_quotes=j.get("unmatched_quotes") or [])
    if j.get("status") == "low_confidence" and score is not None:
        p["status"] = "low_confidence"
    return p


def build_answer_scores(question, words: list[dict], measured: dict, vision: dict, duration: float,
                        judged: dict, competencies) -> dict:
    params = measured_parameters(question, words, measured, vision, duration)
    anchors = {c.key: c.anchors for c in competencies}
    jc = judged.get("competencies", {})
    for key in ("technical_accuracy", "problem_solving", "domain_knowledge", "answer_completeness",
                "response_organization", "professional_communication"):
        if key in jc:
            params[key] = judged_parameter(jc[key], anchors.get(key))
        elif key == "technical_accuracy" and question.category == "aptitude":
            params[key] = aptitude_accuracy(question, words)
        else:
            params[key] = _p(None, "judged", f"Not assessed for {question.category} questions.", status="not_applicable")
            params[key]["status"] = "not_applicable"
    if judged.get("keywords_hit") is not None and (question.expected_keywords or []):
        cov = judged.get("coverage") or 0
        params["keyword_relevance"] = _p(cov * 100, "measured",
                                         f"Covered {len(judged['keywords_hit'])} of {len(question.expected_keywords)} key points."
                                         + (f" Missed: {', '.join(judged['keywords_missed'][:4])}." if judged.get("keywords_missed") else ""),
                                         judged.get("keyword_evidence") or _window(words, "whole answer"))
    else:
        params["keyword_relevance"] = _p(None, "measured", "This question has no expected key points.")
    cats: dict[str, dict[str, Any]] = {}
    for cat, keys in CATEGORY_PARAMETERS.items():
        cp = {k: params[k] for k in keys}
        cats[cat] = {"score": category_score(cp), "parameters": cp}
    ov = overall_score({k: v["score"] for k, v in cats.items()})
    return {"categories": cats, "overall": ov["overall"], "overall_status": ov["status"],
            "rating": rating_for(ov["overall"])}


def apply_overrides(scores: dict, overrides: list) -> dict:
    """Answer-level overrides replace a parameter score and the category is recomputed."""
    if not overrides:
        return scores
    latest: dict[str, Any] = {}
    for o in sorted(overrides, key=lambda o: o.version):
        latest[o.target] = o
    cats = scores.get("categories", {})
    for target, o in latest.items():
        cat, _, param = target.partition(".")
        p = cats.get(cat, {}).get("parameters", {}).get(param)
        if p is not None:
            p.update(score=round(clamp(o.new_value), 1), status="overridden",
                     override={"by": o.user_id, "reason_code": o.reason_code, "note": o.note, "version": o.version,
                               "previous": o.old_value})
    for c in cats.values():
        c["score"] = category_score(c["parameters"])
    ov = overall_score({k: v["score"] for k, v in cats.items()})
    scores.update(overall=ov["overall"], overall_status=ov["status"], rating=rating_for(ov["overall"]))
    return scores


def aggregate(answer_items: list[dict], weights: dict[str, float] | None = None,
              category_overrides: dict[str, float] | None = None) -> dict:
    """Session roll-up. Follow-up answers count half. Category overrides from recruiters replace the result."""
    sums: dict[str, float] = dict.fromkeys(WEIGHTS, 0.0)
    ws: dict[str, float] = dict.fromkeys(WEIGHTS, 0.0)
    param_vals: dict[str, dict[str, list[float]]] = {c: {} for c in WEIGHTS}
    for item in answer_items:
        w = 0.5 if item.get("is_followup") else 1.0
        for cat, c in (item.get("scores") or {}).get("categories", {}).items():
            if cat not in WEIGHTS:
                continue
            if c.get("score") is not None:
                sums[cat] += c["score"] * w
                ws[cat] += w
            for k, p in c.get("parameters", {}).items():
                if p.get("score") is not None:
                    param_vals[cat].setdefault(k, []).append(p["score"])
    cats: dict[str, float | None] = {c: (round(sums[c] / ws[c], 1) if ws[c] else None) for c in WEIGHTS}
    overridden = {}
    for cat, val in (category_overrides or {}).items():
        if cat in cats:
            overridden[cat] = {"ai": cats[cat], "human": val}
            cats[cat] = round(clamp(val), 1)
    ov = overall_score(cats, weights)
    return {
        **cats,
        "overall": ov["overall"], "overall_status": ov["status"], "partial": ov["partial"],
        "weights_used": ov["weights_used"], "missing_categories": ov["missing"],
        "rating": rating_for(ov["overall"]),
        "sub_scores": {c: {k: round(sum(v) / len(v), 1) for k, v in d.items()} for c, d in param_vals.items()},
        "overridden": overridden,
    }


def level_to_score(level: float) -> float:
    lo, hi = math.floor(level), math.ceil(level)
    if lo == hi:
        return LEVEL_TO_SCORE[int(lo)]
    return LEVEL_TO_SCORE[lo] + (level - lo) * (LEVEL_TO_SCORE[hi] - LEVEL_TO_SCORE[lo])
