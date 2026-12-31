"""AI scoring engine. Parameter names/weights/rating come from rubric.py (PDF section 7).
Measurable parameters are computed from actual evidence; judgement parameters come from Ollama when reachable.
Typed answers never receive speech scores; parameters without data remain None and are never invented."""
import json
from statistics import mean
from pydantic import BaseModel, Field, ValidationError
from . import nlp, providers
from .models import aware
from .rubric import PARAMS, WEIGHTS, combine

LLM_PARAMS = [
    "technical_accuracy",
    "problem_solving_ability",
    "domain_knowledge",
    "speech_clarity_llm",
    "response_organization",
    "professional_communication",
    "interview_etiquette",
]

RESOURCES = {
    "filler_word_frequency": ("Pause silently instead of using fillers; record and replay answers.", "Toastmasters: Public Speaking Tips", "https://www.toastmasters.org/resources/public-speaking-tips"),
    "speaking_pace": ("Aim for 120-160 words per minute; practise with a timer.", "Toastmasters: Vocal Variety & Pace", "https://www.toastmasters.org/resources/public-speaking-tips"),
    "response_completeness": ("Structure answers (e.g. STAR) and reach the expected depth.", "The Muse: STAR Interview Method Guide", "https://www.themuse.com/advice/star-interview-method"),
    "answer_completeness": ("Cover definition, example and trade-offs in each answer.", "System Design & Technical Depth Primer", "https://github.com/donnemartin/system-design-primer"),
    "keyword_relevance": ("Use the precise domain terminology the question calls for.", "Developer Roadmaps & Core Concepts", "https://roadmap.sh/"),
    "eye_contact_consistency": ("Look at the camera lens while speaking; place notes near it.", "Toastmasters: Video Conferencing Tips", "https://www.toastmasters.org/resources/video-conferencing-tips"),
    "response_hesitation": ("Take 2-3 seconds to structure thoughts, then begin.", "HBR: Sounding Confident in Meetings", "https://hbr.org/2021/11/how-to-sound-confident-in-a-meeting"),
    "speaking_confidence": ("Replace hedges ('I think', 'maybe') with direct statements where you know the answer.", "HBR: Speaking with Confidence", "https://hbr.org/2021/11/how-to-sound-confident-in-a-meeting"),
    "time_management": ("Practise answering within time limits; finish interviews within the allotted time.", "MindTools: Time Management Skills", "https://www.mindtools.com/arb6j5a/time-management-skills"),
    "grammar_quality": ("Review common grammar errors flagged in your transcripts.", "Purdue OWL: Grammar & Mechanics", "https://owl.purdue.edu/owl/general_writing/grammar/index.html"),
    "technical_accuracy": ("Revisit fundamentals for the domain and explain with correct detail.", "Developer Roadmaps & Fundamentals", "https://roadmap.sh/"),
    "problem_solving_ability": ("Think aloud: clarify, plan, solve, verify.", "System Design Primer: Problem Solving", "https://github.com/donnemartin/system-design-primer"),
}

AI_ASSESSED_SET = {
    "technical_accuracy", "problem_solving_ability", "domain_knowledge",
    "response_organization", "professional_communication", "interview_etiquette",
}
SPOKEN_ONLY_SET = {"filler_word_frequency", "speaking_pace", "speaking_confidence", "speech_clarity"}


class TurnJudgeOut(BaseModel):
    technical_accuracy: float = Field(ge=0, le=100)
    problem_solving_ability: float = Field(ge=0, le=100)
    domain_knowledge: float = Field(ge=0, le=100)
    speech_clarity_llm: float = Field(ge=0, le=100)
    response_organization: float = Field(ge=0, le=100)
    professional_communication: float = Field(ge=0, le=100)
    interview_etiquette: float = Field(ge=0, le=100)
    evidence: str = ""
    improved_answer_example: str = ""


class ConversationFeedbackOut(BaseModel):
    overall_summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    practice_recommendations: list[str] = Field(default_factory=list)
    action_plan: list[str] = Field(default_factory=list)


def _calibrate_score(val: float, word_count: int) -> float:
    """Prevent unsubstantiated extreme 0 or 100 scores when substantive text exists."""
    v = nlp.clamp(float(val))
    if word_count >= 15 and v == 0:
        return 15.0
    if word_count < 8 and v > 65:
        return 45.0
    return round(v, 1)


def _judge(llm, interview, question: str, answer: str, word_count: int) -> dict | None:
    prompt = (
        f"Interview Type: {interview.type} | Domain: {interview.domain} | Difficulty: {interview.difficulty}\n"
        f"Question: {question}\n"
        f"Candidate Answer: {answer[:1200]}\n\n"
        "Score each criterion independently from 0 to 100 based on actual answer quality:\n"
        "90-100 = accurate, thorough, well-reasoned; 70-89 = solid with minor gaps; "
        "50-69 = partial/surface-level; 25-49 = weak/incomplete; 0-24 = wrong or irrelevant.\n"
        "Support alternative valid approaches and cite specific evidence from the Candidate Answer.\n"
        "Return a valid JSON object with these exact keys:\n"
        "- technical_accuracy (number 0-100)\n"
        "- problem_solving_ability (number 0-100)\n"
        "- domain_knowledge (number 0-100)\n"
        "- speech_clarity_llm (number 0-100)\n"
        "- response_organization (number 0-100)\n"
        "- professional_communication (number 0-100)\n"
        "- interview_etiquette (number 0-100)\n"
        "- evidence (1-2 sentences citing what the candidate actually wrote)\n"
        "- improved_answer_example (concise stronger answer preserving candidate's original facts; mark any new hypothetical details as [Suggested addition])"
    )
    d = providers.extract_json(
        llm.generate(prompt, "You are a strict, fair interview evaluator. Output valid JSON only.", json_mode=True, num_predict=380)
    )
    if not isinstance(d, dict):
        return None
    try:
        parsed = TurnJudgeOut.model_validate(d)
    except ValidationError:
        return None
    out = {k: _calibrate_score(getattr(parsed, k), word_count) for k in LLM_PARAMS}
    out["evidence"] = parsed.evidence.strip()
    out["improved_answer_example"] = parsed.improved_answer_example.strip()
    return out


def _avg(vals):
    vals = [v for v in vals if v is not None]
    return mean(vals) if vals else None


def evaluate(interview, turns) -> dict:
    llm = providers.get_llm()
    llm_ok = llm.available()
    per_turn = []
    turn_evals = []

    for t in turns:
        m, s = t.metrics or {}, t.signals or {}
        is_spoken = m.get("input_mode") == "spoken"
        words = m.get("words", 0)
        judged = _judge(llm, interview, t.question, t.transcript, words) if llm_ok and t.transcript.strip() else None
        judged = judged or {}

        kw_rel = nlp.keyword_relevance(t.transcript, t.keywords)
        clarity_inputs = []
        if is_spoken:
            if m.get("asr_confidence") is not None:
                clarity_inputs.append(nlp.clamp(m["asr_confidence"] * 100))
            if judged.get("speech_clarity_llm") is not None:
                clarity_inputs.append(judged["speech_clarity_llm"])

        row = {
            "speech_clarity": _avg(clarity_inputs),
            "grammar_quality": m.get("grammar_score"),
            "filler_word_frequency": nlp.score_filler(m["filler_rate"]) if (is_spoken and words and m.get("filler_rate") is not None) else None,
            "speaking_pace": nlp.score_pace(m.get("wpm")) if is_spoken else None,
            "response_completeness": nlp.score_completeness(words, interview.difficulty),
            "eye_contact_consistency": round(s["eye_contact_ratio"] * 100, 1) if "eye_contact_ratio" in s else None,
            "facial_engagement": round(s["engagement"] * 100, 1) if "engagement" in s else None,
            "response_hesitation": nlp.score_hesitation(s.get("hesitation_latency_seconds")),
            "speaking_confidence": nlp.score_speaking_confidence(m.get("hedge_count", 0), words),
            "attention_level": round(s["attention"] * 100, 1) if "attention" in s else None,
            "technical_accuracy": judged.get("technical_accuracy"),
            "keyword_relevance": round(kw_rel, 1) if kw_rel is not None else None,
            "problem_solving_ability": judged.get("problem_solving_ability"),
            "domain_knowledge": judged.get("domain_knowledge"),
            "answer_completeness": nlp.score_completeness(words, interview.difficulty),
            "response_organization": judged.get("response_organization"),
            "professional_communication": judged.get("professional_communication"),
            "interview_etiquette": judged.get("interview_etiquette"),
        }
        per_turn.append(row)

        evidence = judged.get("evidence") or (
            f"Word count: {words}; keyword relevance: {row['keyword_relevance'] if row['keyword_relevance'] is not None else 'n/a'}%."
        )
        turn_evals.append({
            "idx": t.idx,
            "question": t.question,
            "question_source": t.question_source,
            "answer_preview": (t.transcript[:300] + "...") if len(t.transcript) > 300 else t.transcript,
            "input_mode": m.get("input_mode", "typed"),
            "words": words,
            "wpm": round(m["wpm"], 1) if m.get("wpm") is not None else None,
            "filler_count": m.get("filler_count"),
            "pause_count": m.get("pause_count"),
            "keyword_relevance": row["keyword_relevance"],
            "technical_accuracy": row["technical_accuracy"],
            "problem_solving_ability": row["problem_solving_ability"],
            "evidence": evidence,
            "improved_answer_example": judged.get("improved_answer_example", ""),
            "evaluation_source": "llm" if judged else "rule-based",
        })

    agg = {k: _avg([p[k] for p in per_turn]) for k in per_turn[0]} if per_turn else {}
    if interview.started_at and interview.completed_at:
        used = (aware(interview.completed_at) - aware(interview.started_at)).total_seconds()
        agg["time_management"] = nlp.clamp(100 - max(0, used / interview.duration_limit_seconds - 1) * 200)

    cats, out = {}, {}
    for cat, names in PARAMS.items():
        ps = {n: (round(agg[n], 1) if agg.get(n) is not None else None) for n in names}
        sc = _avg(list(ps.values()))
        cats[cat] = {
            "score": round(sc, 1) if sc is not None else None,
            "weight": WEIGHTS[cat],
            "params": ps,
            "missing": [n for n, v in ps.items() if v is None],
        }
        out[cat] = cats[cat]["score"]

    res = combine(out)
    total = sum(len(v) for v in PARAMS.values())
    missing_count = sum(len(c["missing"]) for c in cats.values())
    measured_count = total - missing_count
    param_cov = round(measured_count / total, 2) if total else 0.0
    # Strict completeness: only complete when all categories AND all 19 rubric criteria were measured
    res["complete"] = bool(res["complete"] and param_cov == 1.0)
    res["categories"] = cats

    any_spoken = any((t.metrics or {}).get("input_mode") == "spoken" for t in turns)
    any_insufficient_grammar = any((t.metrics or {}).get("grammar_method") == "insufficient_evidence" for t in turns)
    any_hesitation = any(getattr(t, "hesitation_latency_seconds", None) is not None or (t.signals or {}).get("hesitation_seconds") is not None for t in turns)
    criterion_status: dict[str, str] = {}
    for cat_data in cats.values():
        for pname, pval in cat_data["params"].items():
            if pval is not None:
                if pname == "speech_clarity":
                    criterion_status[pname] = "estimated"
                elif pname in AI_ASSESSED_SET:
                    criterion_status[pname] = "ai_assessed"
                else:
                    criterion_status[pname] = "measured"
            else:
                if not any_spoken and pname in SPOKEN_ONLY_SET:
                    criterion_status[pname] = "inapplicable"
                elif pname == "grammar_quality" and any_insufficient_grammar:
                    criterion_status[pname] = "insufficient_evidence"
                elif pname == "response_hesitation" and not any_hesitation:
                    criterion_status[pname] = "insufficient_evidence"
                else:
                    criterion_status[pname] = "unmeasured"

    res["feedback"] = feedback(cats, llm if llm_ok else None, interview, turns, turn_evals)
    res["feedback"]["criterion_status"] = criterion_status
    res["feedback"]["llm_available"] = llm_ok
    res["feedback"]["parameter_coverage"] = param_cov
    res["feedback"]["measured_count"] = measured_count
    res["feedback"]["total_count"] = total
    res["feedback"]["category_weight_coverage"] = res["coverage"]
    if param_cov < 1.0:
        inapplicable_n = sum(1 for v in criterion_status.values() if v == "inapplicable")
        extra = f" ({inapplicable_n} speech-only criteria inapplicable for typed mode)" if inapplicable_n else ""
        res["feedback"]["provisional_note"] = (
            f"Provisional evaluation: {measured_count}/{total} rubric criteria measured "
            f"({res['coverage']*100:.0f}% category weight coverage){extra}. Unmeasured criteria are excluded."
        )
    return res


def feedback(cats, llm, interview, turns, turn_evals: list[dict]) -> dict:
    scored = [(n, v) for c in cats.values() for n, v in c["params"].items() if v is not None]
    strengths = [f"{n.replace('_', ' ').title()} ({v:.0f}/100)" for n, v in sorted(scored, key=lambda x: -x[1]) if v >= 75][:5]
    weak = sorted([(n, v) for n, v in scored if v < 60], key=lambda x: x[1])[:5]
    weaknesses = [f"{n.replace('_', ' ').title()} ({v:.0f}/100)" for n, v in weak]
    recs = [RESOURCES[n][0] for n, _ in weak if n in RESOURCES]
    res = [
        {"topic": n.replace("_", " ").title(), "suggestion": RESOURCES[n][1], "url": RESOURCES[n][2]}
        for n, _ in weak if n in RESOURCES
    ]
    missing = sorted({m for c in cats.values() for m in c["missing"]})
    practice = (
        [f"Re-attempt a {interview.difficulty} {interview.type} interview focusing on: {', '.join(n.replace('_', ' ') for n, _ in weak)}"]
        if weak
        else []
    )
    action_plan = recs[:3] if recs else ["Continue practising timed mock interviews at a higher difficulty level."]

    all_grammar_details = []
    pron_turns = []
    for t in turns:
        tm = t.metrics or {}
        for gd in tm.get("grammar_details") or []:
            if len(all_grammar_details) < 12:
                all_grammar_details.append({**gd, "question_idx": t.idx})
        pr = tm.get("pronunciation")
        if isinstance(pr, dict) and pr.get("status") == "measured":
            pron_turns.append(pr)

    pron_summary = None
    if pron_turns:
        prob_words = []
        seen_pw = set()
        for pt in pron_turns:
            for pw in pt.get("problematic_words") or []:
                w = pw.get("word")
                if w and w not in seen_pw:
                    seen_pw.add(w)
                    prob_words.append(pw)
        sugs = []
        for pt in pron_turns:
            for sg in pt.get("suggestions") or []:
                if sg not in sugs:
                    sugs.append(sg)
        pron_summary = {
            "status": "measured",
            "mode": pron_turns[0].get("mode", "spontaneous_interview"),
            "method": pron_turns[0].get("method", "whisper_word_acoustic"),
            "phoneme_alignment_available": any(pt.get("phoneme_alignment_available") for pt in pron_turns),
            "pronunciation_score": round(_avg([pt.get("pronunciation_score") for pt in pron_turns]) or 0.0, 1),
            "articulation_score": round(_avg([pt.get("articulation_score") for pt in pron_turns]) or 0.0, 1),
            "fluency_score": round(_avg([pt.get("fluency_score") for pt in pron_turns]) or 0.0, 1),
            "asr_confidence": round(_avg([pt.get("asr_confidence") for pt in pron_turns]), 3) if any(pt.get("asr_confidence") is not None for pt in pron_turns) else None,
            "problematic_words": prob_words[:8],
            "suggestions": sugs[:5],
            "accent_fairness_note": pron_turns[0].get("accent_fairness_note", ""),
            "uncertainty_note": next((pt.get("uncertainty_note") for pt in pron_turns if pt.get("uncertainty_note")), None),
        }
    else:
        pron_summary = {
            "status": "unmeasured",
            "method": "unmeasured",
            "phoneme_alignment_available": False,
            "pronunciation_score": None,
            "problematic_words": [],
            "suggestions": [],
            "uncertainty_note": "No spoken audio evidence available for pronunciation assessment.",
        }

    fb = {
        "overall_summary": "",
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvement_suggestions": recs,
        "practice_recommendations": practice,
        "action_plan": action_plan,
        "learning_resources": res,
        "question_evaluations": turn_evals,
        "grammar_details": all_grammar_details,
        "grammar_method": next(((t.metrics or {}).get("grammar_method") for t in turns if (t.metrics or {}).get("grammar_method")), "structural_nlp_fallback"),
        "pronunciation_summary": pron_summary,
        "not_measured": missing,
        "narrative": None,
        "limitations": (
            "Observable webcam/timing signals are limited practice indicators only — never measures of emotion, "
            "personality, competence, or hiring suitability. Speech metrics are only scored when spoken audio evidence is provided."
        ),
    }

    if llm and turns:
        convo = json.dumps(
            [{"q": t.question[:200], "a": t.transcript[:350], "mode": (t.metrics or {}).get("input_mode", "typed")} for t in turns[:8]],
            ensure_ascii=False,
        )
        prompt = (
            f"Interview: {interview.type} ({interview.domain}, {interview.difficulty}).\n"
            f"Conversation: {convo}\n"
            f"Measured strengths: {strengths}. Weaknesses: {weaknesses}.\n"
            "Generate constructive, evidence-based JSON feedback referencing actual answers:\n"
            '{"overall_summary":"3-4 sentences","strengths":["..."],"weaknesses":["..."],'
            '"improvement_suggestions":["..."],"practice_recommendations":["..."],"action_plan":["3 concrete steps"]}'
        )
        raw = providers.extract_json(
            llm.generate(prompt, "You are a supportive technical interview coach. Output valid JSON only.", json_mode=True, num_predict=400)
        )
        if isinstance(raw, dict):
            try:
                parsed = ConversationFeedbackOut.model_validate(raw)
                if parsed.overall_summary.strip():
                    fb["overall_summary"] = parsed.overall_summary.strip()
                    fb["narrative"] = parsed.overall_summary.strip()
                if parsed.strengths:
                    fb["strengths"] = [s.strip() for s in parsed.strengths if s.strip()][:5]
                if parsed.weaknesses:
                    fb["weaknesses"] = [w.strip() for w in parsed.weaknesses if w.strip()][:5]
                if parsed.improvement_suggestions:
                    fb["improvement_suggestions"] = [x.strip() for x in parsed.improvement_suggestions if x.strip()][:5]
                if parsed.practice_recommendations:
                    fb["practice_recommendations"] = [x.strip() for x in parsed.practice_recommendations if x.strip()][:4]
                if parsed.action_plan:
                    fb["action_plan"] = [x.strip() for x in parsed.action_plan if x.strip()][:4]
            except ValidationError:
                pass
    return fb
