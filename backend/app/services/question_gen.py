"""Interview question generation (LLM first, curated bank fallback) and adaptive follow-ups."""
import json
import random

from . import question_bank as qb
from .llm import llm
from .resume_parser import SKILL_TO_DOMAIN, pretty

DIFF_ORDER = ["easy", "medium", "hard"]
TIME_LIMITS = {"hr": 120, "behavioral": 180, "technical": 180, "aptitude": 90}

MIX_PLAN = {
    "hr": ["hr"],
    "behavioral": ["behavioral"],
    "technical": ["technical"],
    "aptitude": ["aptitude"],
    "mixed": ["hr", "technical", "behavioral", "technical", "aptitude", "behavioral", "technical", "hr"],
}


def _pick(pool: list, difficulty: str, n: int, rng: random.Random, used: set) -> list:
    """Prefer requested difficulty, then neighbours."""
    target = DIFF_ORDER.index(difficulty) if difficulty in DIFF_ORDER else 1
    ranked = sorted(pool, key=lambda q: (abs(DIFF_ORDER.index(q[0]) - target), rng.random()))
    out = []
    for q in ranked:
        if q[1] in used:
            continue
        out.append(q)
        used.add(q[1])
        if len(out) >= n:
            break
    return out


def _resume_domains(resume) -> list[str]:
    if not resume:
        return []
    doms = []
    for terms in (resume.skills or {}).values():
        for t in terms:
            d = SKILL_TO_DOMAIN.get(t)
            if d and d not in doms:
                doms.append(d)
    return doms


def _resume_skill_question(resume, rng: random.Random) -> dict | None:
    if not resume:
        return None
    techs = [t for t in (resume.technologies or []) if len(t) > 2]
    business = (resume.skills or {}).get("Business & Management", [])
    pool = techs or business
    if not pool:
        return None
    skill = rng.choice(pool[:6])
    label = pretty(skill)
    return {
        "text": f"Your resume mentions {label}. Walk me through a real situation where you used {label}: "
        f"the problem, the choices you made, and the measurable outcome.",
        "category": "technical" if skill in techs else "behavioral",
        "skill": skill,
        "difficulty": "medium",
        "expected_keywords": [skill, "problem|challenge", "approach|decided|designed|built|implemented", "result|outcome|impact", "learn|learned"],
        "ideal_answer": f"A specific project using {label}, the constraint you faced, why you chose your approach over alternatives, and a quantified result.",
        "correct_answer": None,
        "personalized": True,
    }


def _offline_questions(interview_type, domain, difficulty, n, resume, seed=None) -> list[dict]:
    rng = random.Random(seed)
    plan = MIX_PLAN.get(interview_type, MIX_PLAN["mixed"])
    used: set = set()
    out: list[dict] = []

    tech_domains = [domain] if domain and domain != "general" and domain in qb.TECHNICAL else []
    for d in _resume_domains(resume):
        if d not in tech_domains:
            tech_domains.append(d)
    if not tech_domains:
        tech_domains = ["dsa", "system_design"]

    personal = _resume_skill_question(resume, rng) if interview_type in ("mixed", "technical", "behavioral") else None

    tech_i = 0
    i = 0
    while len(out) < n and i < n * 4:
        cat = plan[i % len(plan)]
        i += 1
        if personal and len(out) == 1:
            out.append(personal)
            personal = None
            continue
        if cat == "technical":
            d = tech_domains[tech_i % len(tech_domains)]
            tech_i += 1
            picked = _pick(qb.TECHNICAL[d], difficulty, 1, rng, used)
            for diff, text, kw, ideal in picked:
                out.append({"text": text, "category": "technical", "skill": d, "difficulty": diff,
                            "expected_keywords": kw, "ideal_answer": ideal, "correct_answer": None})
        elif cat == "aptitude":
            for diff, text, ans, kw, ideal in _pick(qb.APTITUDE, difficulty, 1, rng, used):
                out.append({"text": text, "category": "aptitude", "skill": "quantitative", "difficulty": diff,
                            "expected_keywords": kw, "ideal_answer": ideal, "correct_answer": ans})
        else:
            pool = qb.HR if cat == "hr" else qb.BEHAVIORAL
            for diff, text, kw, ideal in _pick(pool, difficulty, 1, rng, used):
                out.append({"text": text, "category": cat, "skill": cat, "difficulty": diff,
                            "expected_keywords": kw, "ideal_answer": ideal, "correct_answer": None})
    return out[:n]


def _llm_questions(interview_type, domain, difficulty, n, resume) -> list[dict] | None:
    if not llm.available:
        return None
    resume_ctx = ""
    if resume:
        resume_ctx = (
            f"Candidate summary: {resume.summary}\nSkills: {json.dumps(resume.skills)}\n"
            f"Experience: {json.dumps(resume.experience)[:1500]}\nYears: {resume.experience_years}"
        )
    prompt = f"""Create {n} interview questions.
Interview type: {interview_type} (for 'mixed' blend hr, technical, behavioral and one aptitude question)
Domain: {qb.DOMAIN_LABELS.get(domain, domain)}
Difficulty: {difficulty}
{resume_ctx}

Rules: personalise at least two questions to the resume when provided, avoid generic textbook questions,
one question per item, spoken-interview friendly. Aptitude questions must have a single numeric answer.
Return JSON: {{"questions": [{{"text": str, "category": "hr|technical|behavioral|aptitude", "skill": str,
"difficulty": "easy|medium|hard", "expected_keywords": [5 to 7 short keywords],
"ideal_answer": "2 to 3 sentence outline of a strong answer", "correct_answer": "number for aptitude else null"}}]}}"""
    data = llm.complete_json("You are a senior interviewer at a top company designing a realistic interview.", prompt, 2500)
    if not data or not isinstance(data.get("questions"), list):
        return None
    out = []
    for q in data["questions"][:n]:
        if not isinstance(q, dict) or not q.get("text"):
            continue
        cat = q.get("category", "technical")
        if cat not in TIME_LIMITS:
            cat = "technical"
        out.append({
            "text": str(q["text"]).strip(),
            "category": cat,
            "skill": str(q.get("skill") or domain)[:60],
            "difficulty": q.get("difficulty") if q.get("difficulty") in DIFF_ORDER else difficulty,
            "expected_keywords": [str(k) for k in (q.get("expected_keywords") or [])][:8],
            "ideal_answer": str(q.get("ideal_answer") or ""),
            "correct_answer": str(q["correct_answer"]) if cat == "aptitude" and q.get("correct_answer") not in (None, "", "null") else None,
        })
    return out if len(out) >= max(1, n // 2) else None


def generate_questions(interview_type: str, domain: str, difficulty: str, n: int, resume=None,
                       custom: list | None = None, time_per_question: int | None = None) -> tuple[list[dict], str]:
    questions: list[dict] = []
    for c in custom or []:
        text = c.get("text") if isinstance(c, dict) else str(c)
        if text:
            questions.append({
                "text": text, "category": (c.get("category") if isinstance(c, dict) else None) or "technical",
                "skill": domain, "difficulty": difficulty,
                "expected_keywords": (c.get("expected_keywords") if isinstance(c, dict) else None) or [],
                "ideal_answer": (c.get("ideal_answer") if isinstance(c, dict) else "") or "", "correct_answer": None,
            })
    remaining = max(0, n - len(questions))
    source = "template"
    if remaining:
        generated = _llm_questions(interview_type, domain, difficulty, remaining, resume)
        source = llm.provider() if generated else "question-bank"
        if not generated:
            generated = _offline_questions(interview_type, domain, difficulty, remaining, resume)
        questions.extend(generated)
    for q in questions:
        q["time_limit_sec"] = time_per_question or TIME_LIMITS.get(q["category"], 150)
    return questions, source


def generate_followup(question, transcript: str, missing_keywords: list[str], star_missing: list[str]) -> dict | None:
    """Adaptive probing question when an answer is thin. Returns None when no follow-up is needed."""
    if llm.available:
        data = llm.complete_json(
            "You are a sharp but fair interviewer asking one follow-up question.",
            f"Original question: {question.text}\nCandidate answer: {transcript[:2500]}\n"
            f"Gaps detected: missing {missing_keywords[:4]}; STAR parts missing {star_missing}.\n"
            'Return JSON {"text": "one short follow-up question", "expected_keywords": [3 to 5 keywords]}',
            400,
        )
        if data and data.get("text"):
            return {"text": data["text"], "expected_keywords": data.get("expected_keywords") or missing_keywords[:4]}
    if question.category == "behavioral" and star_missing:
        return {"text": qb.STAR_FOLLOWUP, "expected_keywords": ["result|outcome", "learn|learned", "differently|improve", "impact"]}
    if missing_keywords:
        missing = " and ".join(m.split("|")[0] for m in missing_keywords[:2])
        tpl = random.choice(qb.FOLLOWUP_TEMPLATES)
        return {"text": tpl.format(missing=missing), "expected_keywords": missing_keywords[:4]}
    return None
