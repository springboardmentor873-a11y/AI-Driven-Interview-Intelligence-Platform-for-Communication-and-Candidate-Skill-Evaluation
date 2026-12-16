"""Judged competencies: scored against behavioural anchors, with evidence or abstention.

LLM path: the model scores each competency against its anchors, quoting the candidate. The run is repeated
(default twice, low temperature). Quotes that cannot be found in the transcript are discarded; a level with
no verifiable quote becomes "insufficient evidence". If the runs disagree by more than one level the result
is marked low confidence and sent for human review.

Rules path (no model available): deterministic heuristics that also cite spans, so the product behaves the
same way with zero API keys.
"""
from __future__ import annotations

import json
import time
from typing import Any

from ..config import settings
from ..services.llm import llm
from ..services.resume_parser import SKILL_TAXONOMY
from ..services.text_utils import cosine_similarity, stem
from .evidence import TextIndex, norm
from .rubric import LEVEL_TO_SCORE

FAIRNESS_RULE = (
    "Fairness rules you must follow: judge only the content and structure of what was said. Never consider or "
    "mention accent, pronunciation style, how native the speaker sounds, appearance, facial expression, age, "
    "gender, ethnicity, disability or any other personal trait. Transcription errors are not the candidate's "
    "fault: if a phrase looks garbled, ignore it rather than penalise it."
)
MIN_WORDS = 8
REASONING = ["because", "therefore", "trade off", "tradeoff", "trade-off", "approach", "first", "then",
             "complexity", "for example", "for instance", "which means", "alternatively", "the reason",
             "so that", "depends", "assume", "assuming", "step", "instead", "compared"]
DOMAIN_TERMS = sorted({t for terms in SKILL_TAXONOMY.values() for t in terms if " " not in t or len(t) > 6})


def _keyword_spans(ix: TextIndex, keywords: list[str]) -> tuple[list[dict], list[str], list[str]]:
    spans, hit, miss = [], [], []
    stems = [stem(t) for t in ix.tokens]
    for kw in keywords:
        alts = [a.strip().lower() for a in kw.split("|") if a.strip()]
        found = None
        for alt in alts:
            if " " in alt or any(c in alt for c in "+#."):
                f = ix.find_all(alt)
                if f:
                    found = f[0]
            else:
                s = stem(norm(alt))
                for i, st in enumerate(stems):
                    if st == s or ix.tokens[i] == norm(alt):
                        found = (i, i)
                        break
            if found:
                break
        label = alts[0] if alts else kw
        if found:
            hit.append(label)
            spans.append({**ix.span(found[0], found[1], pad=3), "label": "keyword", "text": label})
        else:
            miss.append(label)
    return spans, hit, miss


def _level(value: float, cuts: tuple[float, float, float, float]) -> int:
    lvl = 1
    for c in cuts:
        if value >= c:
            lvl += 1
    return lvl


def _sentence_of(ix: TextIndex, i: int) -> dict:
    for a, b in ix.sentence_spans():
        if a <= i <= b:
            return ix.span(a, b, max_words=30)
    return ix.span(i, i, pad=6)


def _best_sentence(ix: TextIndex, reference: str, label: str) -> list[dict]:
    """The sentence closest to a reference answer, used as evidence when no key term was matched."""
    best, best_span = -1.0, None
    for a, b in ix.sentence_spans():
        sent = " ".join(w["w"] for w in ix.words[a : b + 1])
        sim = cosine_similarity(sent, reference)
        if sim > best:
            best, best_span = sim, (a, b)
    if best_span is None:
        return []
    return [{**ix.span(best_span[0], best_span[1], max_words=30), "label": label, "text": f"closest match {best:.2f}"}]


def rules_judge(question, ix: TextIndex, measured: dict, star: dict | None, competencies) -> dict:
    n = len(ix)
    out: dict = {}
    kw_spans, hit, miss = _keyword_spans(ix, question.expected_keywords or [])
    coverage = len(hit) / len(question.expected_keywords) if question.expected_keywords else None
    text = " ".join(w["w"] for w in ix.words)
    for c in competencies:
        key = c.key
        if n < MIN_WORDS:
            out[key] = {"level": None, "status": "insufficient", "evidence": [],
                        "rationale": f"Only {n} words were transcribed; not enough to judge."}
            continue
        ev: list[dict] = []
        if key == "technical_accuracy":
            sim = cosine_similarity(text, question.ideal_answer or question.text)
            value = 0.6 * min(1.0, sim / 0.35) + 0.4 * (coverage if coverage is not None else min(1.0, sim / 0.35))
            lvl = _level(value, (0.2, 0.4, 0.6, 0.8))
            ev = kw_spans[:3] or _best_sentence(ix, question.ideal_answer or question.text, "closest to a strong answer")
            why = f"Content overlap with a strong answer {sim:.2f}; covered {len(hit)} of {len(hit) + len(miss)} key points."
        elif key == "problem_solving":
            rmarks = [(i0, p) for p in REASONING for i0, _ in ix.find_all(p)]
            parts = len(star["present"]) if star else 0
            value = min(1.0, len(rmarks) / 5) if question.category != "behavioral" else 0.5 * min(1.0, len(rmarks) / 4) + 0.5 * parts / 4
            lvl = _level(value, (0.15, 0.4, 0.65, 0.85))
            seen: set[int] = set()
            if not rmarks:
                ev = [{**ix.span(0, min(n - 1, 20)), "label": "reasoning", "text": "no reasoning signals found"}]
            for i0, p in sorted(rmarks)[:6]:
                s = _sentence_of(ix, i0)
                if s["i0"] not in seen:
                    seen.add(s["i0"])
                    ev.append({**s, "label": "reasoning", "text": p})
                if len(ev) >= 3:
                    break
            why = f"{len(rmarks)} reasoning signal(s)" + (f"; STAR parts present: {', '.join(star['present']) or 'none'}" if star else "") + "."
        elif key == "domain_knowledge":
            terms = []
            for t in DOMAIN_TERMS:
                for i0, i1 in ix.find_all(t):
                    terms.append((i0, i1, t))
            value = min(1.0, (len({t for _, _, t in terms}) * 0.12) + (coverage or 0) * 0.5)
            lvl = _level(value, (0.15, 0.35, 0.6, 0.85))
            ev = ([{**ix.span(a, b, pad=4), "label": "domain term", "text": t} for a, b, t in terms[:3]] or kw_spans[:2]
                  or _best_sentence(ix, question.ideal_answer or question.text, "most domain-specific sentence"))
            why = f"{len({t for _, _, t in terms})} distinct domain term(s) used in context."
        elif key == "answer_completeness":
            lo = {"technical": 80, "behavioral": 120, "hr": 60, "aptitude": 12}.get(question.category, 60)
            length_part = min(1.0, n / lo)
            closes = bool(ix.regex_spans(r"\b(as a result|so the|in the end|overall|which led to|the answer is|that is why|resulted)\b"))
            value = 0.6 * length_part + 0.25 * (1 if closes else 0) + 0.15 * (coverage if coverage is not None else 0.5)
            lvl = _level(value, (0.25, 0.45, 0.65, 0.85))
            last = ix.span(max(0, n - 15), n - 1)
            ev = [{**last, "label": "closing", "text": "how the answer ends"}]
            why = f"{n} words against a target of {lo}+; " + ("ends with a conclusion." if closes else "no explicit conclusion.")
        elif key == "response_organization":
            marks = measured.get("structure_markers") or []
            parts = len(star["present"]) if star else 0
            value = min(1.0, len(marks) / 4) if question.category != "behavioral" else 0.5 * min(1.0, len(marks) / 3) + 0.5 * parts / 4
            lvl = _level(value, (0.15, 0.35, 0.6, 0.85))
            ev = [dict(m) for m in marks[:3]] or [{**ix.span(0, min(n - 1, 14)), "label": "opening", "text": "no signposting found"}]
            why = f"{len(marks)} signposting phrase(s)" + (f"; STAR {parts}/4" if star else "") + "."
        else:  # professional_communication
            slang = measured.get("slang") or []
            lvl = 4 if not slang else 3 if len(slang) == 1 else 2
            ev = [dict(s) for s in slang[:3]] or [{**ix.span(0, min(n - 1, 14)), "label": "sample", "text": "register sample"}]
            why = "No slang or casual phrasing detected." if not slang else f"{len(slang)} casual or slang term(s)."
        out[key] = {"level": lvl, "score": LEVEL_TO_SCORE[lvl], "status": "ok", "evidence": ev, "rationale": why}
    return {"competencies": out, "keywords_hit": hit, "keywords_missed": miss, "keyword_evidence": kw_spans,
            "coverage": coverage, "runs": 1, "method": "rules", "low_confidence": False,
            "provider": {"stage": "score", "provider": "rules", "model": "rule-engine", "latency_ms": 0}}


def _prompt(question, transcript: str, competencies) -> tuple[str, str]:
    rubric = [{"key": c.key, "name": c.name, "what_it_measures": c.description, "levels": c.anchors} for c in competencies]
    system = ("You are a strict, fair interview assessor. Score each competency against its behavioural anchors, "
              "not against an overall impression. " + FAIRNESS_RULE)
    user = (
        f"Question ({question.category}, {question.difficulty}): {question.text}\n"
        f"What a strong answer covers: {question.ideal_answer or 'not provided'}\n\n"
        f"Candidate answer (speech transcript):\n\"\"\"{transcript[:6000]}\"\"\"\n\n"
        f"Rubric:\n{json.dumps(rubric, indent=1)}\n\n"
        "For every competency return its level 1 to 5 and 1 to 3 short quotes copied word for word from the "
        "transcript that justify the level. If the transcript does not contain enough evidence for a competency, "
        "set level to null and insufficient_evidence to true. Do not paraphrase quotes.\n"
        'Return JSON: {"competencies": [{"key": str, "level": int|null, "insufficient_evidence": bool, '
        '"quotes": [str], "rationale": "one sentence citing the anchor"}], '
        '"model_answer": "4-sentence strong answer", "one_line_feedback": str}'
    )
    return system, user


def _validate_run(data: dict, ix: TextIndex, keys: set[str]) -> dict:
    out: dict[str, dict[str, Any]] = {}
    for item in data.get("competencies") or []:
        if not isinstance(item, dict) or item.get("key") not in keys:
            continue
        level = item.get("level")
        ev = []
        for q in (item.get("quotes") or [])[:3]:
            loc = ix.locate_quote(str(q))
            if loc:
                ev.append({**ix.span(loc[0], loc[1]), "label": "quote", "text": str(q)[:200]})
        if not isinstance(level, int) or not 1 <= level <= 5 or item.get("insufficient_evidence"):
            out[item["key"]] = {"level": None, "evidence": ev, "rationale": str(item.get("rationale") or ""),
                                "reason": "model reported insufficient evidence"}
        elif not ev:
            # Unverified: the model claimed a level but none of its quotes occur in the transcript. The claim is
            # kept for transparency and shown as "Unverified"; it never contributes to any score.
            out[item["key"]] = {"level": None, "evidence": [], "rationale": str(item.get("rationale") or ""),
                                "reason": "model quotes could not be found in the transcript",
                                "claimed_level": level, "unmatched_quotes": [str(q)[:200] for q in (item.get("quotes") or [])[:3]]}
        else:
            out[item["key"]] = {"level": level, "evidence": ev, "rationale": str(item.get("rationale") or "")}
    return out


def combine_runs(runs: list[dict], keys: list[str]) -> tuple[dict, bool]:
    """Merge independent runs. Disagreement greater than one level, or one run abstaining, is low confidence."""
    merged, low_any = {}, False
    for k in keys:
        items: list[dict] = [r[k] for r in runs if r.get(k)]
        levels = [i["level"] for i in items if i.get("level") is not None]
        evidence: list[dict] = []
        seen = set()
        for i in items:
            for e in i.get("evidence") or []:
                if (e["i0"], e["i1"]) not in seen:
                    seen.add((e["i0"], e["i1"]))
                    evidence.append(e)
        if not levels:
            reason = next((i.get("reason") for i in items if i.get("reason")), "no run produced verifiable evidence")
            claimed = [i["claimed_level"] for i in items if i.get("claimed_level") is not None]
            if claimed and settings.feature_receipts:
                merged[k] = {"level": None, "status": "unverified", "evidence": [], "rationale": reason, "run_levels": [],
                             "claimed_level": round(sum(claimed) / len(claimed), 2),
                             "unmatched_quotes": list(dict.fromkeys(q for i in items for q in i.get("unmatched_quotes", [])))[:3]}
            else:
                merged[k] = {"level": None, "status": "insufficient", "evidence": evidence, "rationale": reason, "run_levels": []}
            continue
        low = (max(levels) - min(levels) > 1) or (len(levels) < len(runs))
        low_any = low_any or low
        mean = sum(levels) / len(levels)
        score = round(sum(LEVEL_TO_SCORE[lv] for lv in levels) / len(levels), 1)
        merged[k] = {"level": round(mean, 2), "score": score, "status": "low_confidence" if low else "ok",
                     "evidence": evidence[:4], "rationale": next((i["rationale"] for i in items if i.get("rationale")), ""),
                     "run_levels": [i.get("level") for i in items]}
    return merged, low_any


def judge(question, ix: TextIndex, measured: dict, star: dict | None, competencies, use_llm: bool = True) -> dict:
    base = rules_judge(question, ix, measured, star, competencies)
    if not use_llm or not llm.available or len(ix) < MIN_WORDS or not competencies:
        return base
    system, user = _prompt(question, " ".join(w["w"] for w in ix.words), competencies)
    keys = [c.key for c in competencies]
    runs: list[dict] = []
    metas: list[dict] = []
    extras: dict[str, Any] = {}
    fallback: list[str] = []
    t0 = time.perf_counter()
    for _ in range(max(1, settings.llm_judge_runs)):
        data, meta = llm.complete_json_meta(system, user, 1600, settings.llm_judge_temperature)
        if not data:
            fallback = meta.fallback_from
            break
        runs.append(_validate_run(data, ix, set(keys)))
        metas.append(meta.as_dict())
        extras = extras or {k: data.get(k) for k in ("model_answer", "one_line_feedback")}
    if not runs:
        base["provider"]["fallback_from"] = fallback or ["llm"]
        return base
    merged, low = combine_runs(runs, keys)
    return {**base, "competencies": merged, "runs": len(runs), "method": "llm", "low_confidence": low,
            "model_answer": extras.get("model_answer"), "ai_feedback": extras.get("one_line_feedback"),
            "provider": {"stage": "score", "provider": metas[0]["provider"], "model": metas[0]["model"],
                         "latency_ms": int((time.perf_counter() - t0) * 1000), "runs": metas,
                         "temperature": settings.llm_judge_temperature}}
