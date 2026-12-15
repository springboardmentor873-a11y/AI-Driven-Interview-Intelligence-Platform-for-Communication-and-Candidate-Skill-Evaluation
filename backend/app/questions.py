"""Question generation: LLM first (resume/domain/difficulty aware), template bank fallback (labelled)."""
from . import providers

TYPES = ["technical", "hr", "behavioral", "aptitude"]
LEVELS = ["easy", "medium", "hard"]

BANK = {
    "hr": {
        "easy": [("Tell me about yourself and why you are interested in this role.", ["experience", "role", "interest", "skills"]),
                 ("What are your greatest strengths?", ["strength", "example", "team"])],
        "medium": [("Where do you see yourself in five years and how does this role fit?", ["goal", "growth", "learn", "career"]),
                   ("Describe a weakness you are actively working to improve.", ["weakness", "improve", "feedback"])],
        "hard": [("Why should we hire you over other equally qualified candidates?", ["value", "impact", "result", "unique"])],
    },
    "behavioral": {
        "easy": [("Describe a time you worked well in a team.", ["team", "role", "result"])],
        "medium": [("Tell me about a conflict with a colleague and how you resolved it.", ["situation", "action", "result", "listen"]),
                   ("Describe a time you missed a deadline. What did you do?", ["deadline", "communicate", "learn", "prioritize"])],
        "hard": [("Tell me about the toughest decision you made with incomplete information.", ["decision", "risk", "trade-off", "outcome"])],
    },
    "aptitude": {
        "easy": [("If 5 machines make 5 items in 5 minutes, how long do 100 machines take to make 100 items? Explain.", ["5 minutes", "rate", "same"])],
        "medium": [("A train 150m long passes a pole in 15s. How long to cross a 300m platform? Walk through it.", ["speed", "10", "450", "45"])],
        "hard": [("You have 8 balls, one heavier, and a balance scale. Minimum weighings to find it? Explain.", ["two", "groups", "three", "weigh"])],
    },
    "technical": {
        "easy": [("Explain the difference between a list and a dictionary in your main language.", ["ordered", "key", "index", "lookup"]),
                 ("What is a REST API and what are common HTTP methods?", ["get", "post", "stateless", "resource"])],
        "medium": [("How would you design indexing for a slow database query?", ["index", "query", "explain", "performance"]),
                   ("Explain how you would debug a production memory leak.", ["profile", "heap", "logs", "reproduce"])],
        "hard": [("Design a rate limiter for an API used by millions of users.", ["token bucket", "redis", "distributed", "latency"])],
    },
}


def _resume_context(resume: dict | None) -> str:
    if not resume:
        return ""
    bits: list[str] = []
    if resume.get("professional_summary") or resume.get("summary"):
        bits.append(f"Profile: {(resume.get('professional_summary') or resume.get('summary'))[:400]}")
    if resume.get("skills"):
        bits.append(f"Skills: {', '.join(resume['skills'][:15])}.")
    if resume.get("projects"):
        proj_strs = [
            f"{p.get('name')} ({', '.join(p.get('technologies', [])[:4])})"
            for p in resume["projects"][:3] if p.get("name")
        ]
        if proj_strs:
            bits.append(f"Projects: {'; '.join(proj_strs)}.")
    if resume.get("work_experience"):
        exp_strs = [
            f"{e.get('designation')} at {e.get('company')}"
            for e in resume["work_experience"][:2] if e.get("designation")
        ]
        if exp_strs:
            bits.append(f"Experience: {'; '.join(exp_strs)}.")
    if resume.get("interview_focus_areas"):
        areas = [a for a in resume["interview_focus_areas"] if a != "Not mentioned in resume."][:4]
        if areas:
            bits.append(f"Focus areas: {'; '.join(areas)}.")
    return " ".join(bits)


def _fallback(type_: str, level: str, n: int, domain: str, resume: dict | None = None) -> list[dict]:
    custom: list[dict] = []
    if resume:
        for proj in resume.get("projects", [])[:2]:
            name = proj.get("name")
            if name and name != "Not mentioned in resume.":
                techs = proj.get("technologies") or resume.get("skills", [])[:3]
                custom.append({
                    "text": f"In your project '{name}', walk me through the architecture, the role of {', '.join(techs[:3]) or domain}, and key trade-offs you made.",
                    "keywords": [k.lower() for k in techs[:4]] + ["architecture", "trade-off"],
                    "source": "resume_template",
                })
        for exp in resume.get("work_experience", [])[:1]:
            role = exp.get("designation")
            comp = exp.get("company")
            if role and role != "Not mentioned in resume.":
                where = f" at {comp}" if comp and comp != "Not mentioned in resume." else ""
                custom.append({
                    "text": f"During your time as {role}{where}, what was the most challenging technical or delivery problem you solved and how did you measure its impact?",
                    "keywords": ["problem", "impact", "solution", "metrics"],
                    "source": "resume_template",
                })
        if resume.get("skills") and len(custom) < n:
            top_skills = resume["skills"][:4]
            custom.append({
                "text": f"Your resume highlights {', '.join(top_skills)}. How have you applied these in production or project work, and what limitations did you encounter?",
                "keywords": [s.lower() for s in top_skills] + ["limitation", "production"],
                "source": "resume_template",
            })

    pool = [q for lv in ([level] + [l for l in LEVELS if l != level]) for q in BANK[type_].get(lv, [])]
    out = custom + [{"text": t, "keywords": k, "source": "template"} for t, k in pool]
    if type_ == "technical" and domain and not custom:
        out.insert(0, {"text": f"Walk me through a project where you applied {domain}. What trade-offs did you make?",
                       "keywords": [w.lower() for w in domain.split()[:2]] + ["trade-off", "design"], "source": "template"})
    return out[:n]


def generate(type_: str, domain: str, level: str, n: int, resume: dict | None) -> list[dict]:
    llm = providers.get_llm()
    ctx = _resume_context(resume)
    prompt = (
        f"Generate {n} distinct, non-repetitive {level}-difficulty {type_} interview questions for the domain '{domain}'. "
        f"{ctx} "
        "Personalize questions to the candidate's actual projects, experience, and focus areas when provided, and avoid generic textbook phrasing. "
        'Respond ONLY with JSON: [{"text": "...", "keywords": ["5 expected answer keywords"]}]'
    )
    data = providers.extract_json(llm.generate(prompt, "You are a professional interviewer.")) if llm.available() else None
    qs = []
    seen = set()
    if isinstance(data, list):
        for d in data:
            if isinstance(d, dict) and isinstance(d.get("text"), str) and d["text"].strip():
                qt = d["text"].strip()
                if qt.lower() in seen:
                    continue
                seen.add(qt.lower())
                kws = [str(k) for k in d.get("keywords", []) if isinstance(k, (str, int))][:8]
                qs.append({"text": qt, "keywords": kws, "source": "llm"})
    return qs[:n] if len(qs) >= 1 else _fallback(type_, level, n, domain, resume)


def followup(
    question: str,
    answer: str,
    level: str,
    domain: str,
    history: list[dict] | None = None,
    resume: dict | None = None,
) -> dict | None:
    llm = providers.get_llm()
    if not llm.available():
        return None
    hist_lines = []
    for h in (history or [])[-3:]:
        hist_lines.append(f"Prev Q: {h.get('question', '')[:160]}\nPrev A: {h.get('transcript', '')[:220]}")
    hist_txt = ("\nPrior conversation:\n" + "\n".join(hist_lines)) if hist_lines else ""
    ctx = _resume_context(resume)
    prompt = (
        f"Interview domain: {domain}. Difficulty: {level}. {ctx}{hist_txt}\n"
        f"Latest Question: {question}\nCandidate Answer: {answer[:800]}\n"
        'Ask ONE natural, non-repetitive follow-up question probing deeper into their answer. JSON only: {"text": "...", "keywords": ["..."]}'
    )
    d = providers.extract_json(llm.generate(prompt, "You are a professional interviewer."))
    if isinstance(d, dict) and isinstance(d.get("text"), str) and d["text"].strip():
        return {"text": d["text"].strip(), "keywords": [str(k) for k in d.get("keywords", [])][:8], "source": "llm_followup"}
    return None


def adapt_level(level: str, relevance: float | None) -> str:
    i = LEVELS.index(level)
    if relevance is not None:
        if relevance >= 60: i = min(2, i + 1)
        elif relevance < 20: i = max(0, i - 1)
    return LEVELS[i]
