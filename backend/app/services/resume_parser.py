"""Resume parsing: text extraction, skill/technology detection, education and experience parsing."""
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .llm import llm

SKILL_TAXONOMY: dict[str, list[str]] = {
    "Programming Languages": [
        "python", "java", "javascript", "typescript", "c++", "c#", "golang", "rust", "kotlin", "swift",
        "php", "ruby", "scala", "matlab", "sql", "bash", "dart", "perl",
    ],
    "Frontend": [
        "react", "react.js", "next.js", "angular", "vue", "vue.js", "html", "css", "tailwind", "redux",
        "bootstrap", "sass", "webpack", "vite", "jquery", "figma",
    ],
    "Backend & Frameworks": [
        "django", "flask", "fastapi", "node.js", "express", "spring", "spring boot", "hibernate", ".net",
        "asp.net", "laravel", "rails", "graphql", "rest api", "microservices", "grpc", "streamlit",
    ],
    "Databases": [
        "postgresql", "mysql", "mongodb", "redis", "sqlite", "oracle", "dynamodb", "cassandra",
        "elasticsearch", "firebase", "snowflake", "bigquery",
    ],
    "Cloud & DevOps": [
        "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "terraform", "jenkins", "github actions",
        "ci/cd", "linux", "nginx", "ansible", "ec2", "s3", "lambda", "vercel",
    ],
    "Data & AI/ML": [
        "machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn", "pandas", "numpy",
        "nlp", "computer vision", "opencv", "keras", "llm", "generative ai", "data analysis", "data science",
        "statistics", "spark", "hadoop", "mediapipe", "or-tools", "power bi", "tableau",
    ],
    "Tools": ["git", "jira", "postman", "excel", "advanced excel", "vba", "playwright", "selenium", "notion", "sap"],
    "Business & Management": [
        "digital marketing", "seo", "sem", "google analytics", "market research", "branding", "sales",
        "b2b", "b2c", "crm", "salesforce", "hubspot", "lead generation", "business development",
        "category management", "supply chain", "logistics", "operations management", "vendor management",
        "procurement", "inventory management", "financial modeling", "budgeting", "forecasting", "p&l",
        "project management", "product management", "agile", "scrum", "six sigma", "negotiation",
        "recruitment", "talent acquisition", "compliance", "customer success", "go-to-market", "growth",
    ],
    "Soft Skills": [
        "leadership", "communication", "teamwork", "problem solving", "stakeholder management",
        "presentation", "mentoring", "time management", "critical thinking", "people management",
        "team management", "decision making", "public speaking",
    ],
}

# Maps detected skills to question-bank domains
SKILL_TO_DOMAIN = {
    "python": "python", "django": "python", "flask": "python", "fastapi": "python", "pandas": "python",
    "javascript": "javascript", "typescript": "javascript", "node.js": "javascript", "express": "javascript",
    "react": "react", "react.js": "react", "next.js": "react", "redux": "react",
    "java": "java", "spring": "java", "spring boot": "java", "hibernate": "java", "kotlin": "java",
    "sql": "sql", "postgresql": "sql", "mysql": "sql", "oracle": "sql", "sqlite": "sql",
    "machine learning": "machine_learning", "deep learning": "machine_learning", "tensorflow": "machine_learning",
    "pytorch": "machine_learning", "scikit-learn": "machine_learning", "nlp": "machine_learning",
    "computer vision": "machine_learning", "data science": "machine_learning", "llm": "machine_learning",
    "aws": "cloud", "azure": "cloud", "gcp": "cloud", "google cloud": "cloud", "ec2": "cloud", "s3": "cloud",
    "docker": "devops", "kubernetes": "devops", "terraform": "devops", "jenkins": "devops",
    "github actions": "devops", "ci/cd": "devops", "linux": "devops",
    "microservices": "system_design", "redis": "system_design", "rest api": "system_design",
    "digital marketing": "marketing", "seo": "marketing", "sem": "marketing", "google analytics": "marketing",
    "branding": "marketing", "market research": "marketing",
    "sales": "sales", "b2b": "sales", "crm": "sales", "salesforce": "sales", "lead generation": "sales",
    "business development": "sales", "hubspot": "sales",
    "supply chain": "operations", "logistics": "operations", "operations management": "operations",
    "vendor management": "operations", "procurement": "operations", "inventory management": "operations",
    "category management": "operations", "six sigma": "operations",
    "financial modeling": "finance", "budgeting": "finance", "forecasting": "finance", "p&l": "finance",
    "product management": "product_management", "go-to-market": "product_management", "agile": "product_management",
    "data analysis": "data_analytics", "power bi": "data_analytics", "tableau": "data_analytics",
    "excel": "data_analytics", "advanced excel": "data_analytics", "statistics": "data_analytics",
}

_DEGREE_RE = re.compile(
    r"\b(ph\.?\s?d|m\.?\s?tech|b\.?\s?tech|m\.?\s?b\.?\s?a|mba|pgdm|pgp|m\.?\s?sc|b\.?\s?sc|mca|bca|"
    r"b\.?\s?com|m\.?\s?com|b\.?\s?e\b|m\.?\s?e\b|b\.?\s?a\.?\s?ll\.?\s?b|ll\.?\s?m|llb|bachelor[a-z]*|master[a-z]*|"
    r"diploma|class\s?xii|class\s?x|12th|10th|hsc|ssc|cbse|icse)\b",
    re.IGNORECASE,
)
_DEGREE_RANK = [
    ("ph", 7), ("mba", 6), ("pgdm", 6), ("pgp", 6), ("m.tech", 6), ("mtech", 6), ("ll.m", 6), ("llm", 6),
    ("mca", 6), ("m.sc", 6), ("msc", 6), ("master", 6), ("m.com", 6), ("b.tech", 5), ("btech", 5),
    ("b.e", 5), ("bca", 5), ("b.sc", 5), ("bsc", 5), ("b.com", 5), ("llb", 5), ("bachelor", 5),
    ("diploma", 4), ("12th", 3), ("xii", 3), ("hsc", 3), ("10th", 2), ("ssc", 2),
]
_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_RANGE_RE = re.compile(
    rf"(?:({_MONTHS})[a-z]*\.?\s*)?((?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*(?:({_MONTHS})[a-z]*\.?\s*)?((?:19|20)\d{{2}}|present|current|now|till date|date)",
    re.IGNORECASE,
)
_ROLE_WORDS = re.compile(
    r"\b(engineer|developer|manager|intern|analyst|consultant|lead|associate|trainee|executive|specialist|"
    r"head|director|officer|architect|scientist|designer|founder|coordinator|administrator|general manager)\b",
    re.IGNORECASE,
)
_MONTH_NUM = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def extract_text(path: str) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(p))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if suffix == ".docx":
        try:
            import docx  # python-docx, optional

            return "\n".join(par.text for par in docx.Document(str(p)).paragraphs)
        except ImportError:
            raise ValueError("DOCX support needs python-docx installed; please upload a PDF") from None
    return p.read_text(errors="ignore")


DISPLAY = {
    "aws": "AWS", "gcp": "GCP", "sql": "SQL", "nlp": "NLP", "llm": "LLM", "seo": "SEO", "sem": "SEM", "crm": "CRM",
    "sap": "SAP", "b2b": "B2B", "b2c": "B2C", "p&l": "P&L", "ci/cd": "CI/CD", "html": "HTML", "css": "CSS",
    "fastapi": "FastAPI", "postgresql": "PostgreSQL", "mysql": "MySQL", "mongodb": "MongoDB", "javascript": "JavaScript",
    "typescript": "TypeScript", "node.js": "Node.js", "next.js": "Next.js", "react.js": "React", "vue.js": "Vue",
    "github actions": "GitHub Actions", "pytorch": "PyTorch", "tensorflow": "TensorFlow", "scikit-learn": "scikit-learn",
    "opencv": "OpenCV", "mediapipe": "MediaPipe", "or-tools": "OR-Tools", "power bi": "Power BI", "graphql": "GraphQL",
    "rest api": "REST API", "dynamodb": "DynamoDB", "bigquery": "BigQuery", "vba": "VBA", "hubspot": "HubSpot",
    "c++": "C++", "c#": "C#", ".net": ".NET", "asp.net": "ASP.NET", "ec2": "EC2", "s3": "S3", "numpy": "NumPy",
}


def pretty(term: str) -> str:
    return DISPLAY.get(term, term.title() if len(term) > 3 else term.upper())


def _term_pattern(term: str) -> re.Pattern:
    return re.compile(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", re.IGNORECASE)


def detect_skills(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for cat, terms in SKILL_TAXONOMY.items():
        hits = [t for t in terms if _term_pattern(t).search(text)]
        # collapse near-duplicates (react / react.js)
        dedup: list[str] = []
        for h in hits:
            base = h.replace(".js", "")
            if base not in [d.replace(".js", "") for d in dedup]:
                dedup.append(h)
        if dedup:
            found[cat] = dedup
    return found


def infer_domain(skills: dict[str, list[str]]) -> str | None:
    counts: dict[str, int] = {}
    for terms in skills.values():
        for t in terms:
            d = SKILL_TO_DOMAIN.get(t)
            if d:
                counts[d] = counts.get(d, 0) + 1
    return max(counts, key=lambda d: counts[d]) if counts else None


def parse_education(text: str) -> list[dict]:
    out, seen = [], set()
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 220:
            continue
        m = _DEGREE_RE.search(line)
        if not m:
            continue
        key = line.lower()[:60]
        if key in seen:
            continue
        seen.add(key)
        year = re.findall(r"(?:19|20)\d{2}", line)
        grade = re.search(r"(\d{1,2}(?:\.\d{1,2})?\s*%|cgpa[:\s]*\d(?:\.\d{1,2})?|\d\.\d{1,2}\s*/\s*10)", line, re.I)
        inst = None
        for seg in re.split(r"[,|;()\u2013\u2014]| - ", line):
            if re.search(r"University|Institute|College|School|IIT|IIM|NIT|Academy|Universit", seg):
                cleaned = re.sub(r"(?:19|20)\d{2}|cgpa.*$|\d+(?:\.\d+)?\s*%.*$", "", seg, flags=re.I)
                cleaned = _DEGREE_RE.sub("", cleaned).strip(" .:-")
                cleaned = re.sub(r"^(?:in\s+)?(?:computer science|engineering|commerce|arts|science)\s+", "", cleaned, flags=re.I)
                inst = cleaned or None
                break
        out.append(
            {
                "degree": m.group(0).strip(),
                "institution": inst,
                "year": year[-1] if year else None,
                "grade": grade.group(1) if grade else None,
                "line": line,
            }
        )
        if len(out) >= 8:
            break
    return out


def _degree_rank(degree: str) -> int:
    d = degree.lower().replace(" ", "")
    for key, rank in _DEGREE_RANK:
        if key in d:
            return rank
    return 1


def parse_experience(text: str) -> tuple[list[dict], float]:
    now = datetime.now()
    intervals, entries = [], []
    lines = [ln.strip() for ln in text.splitlines()]
    for idx, line in enumerate(lines):
        for m in _RANGE_RE.finditer(line):
            sm, sy, em, ey = m.groups()
            start = datetime(int(sy), _MONTH_NUM.get((sm or "jan")[:3].lower(), 1), 1)
            if ey.lower() in ("present", "current", "now", "till date", "date"):
                end = now
            else:
                end = datetime(int(ey), _MONTH_NUM.get((em or "dec")[:3].lower(), 12), 1)
            if end < start or (end - start).days > 365 * 45:
                continue
            context = " ".join(lines[max(0, idx - 1) : idx + 2])
            is_role = bool(_ROLE_WORDS.search(context)) and not _DEGREE_RE.search(line)
            if is_role:
                intervals.append((start, end))
                title_line = line if _ROLE_WORDS.search(line) else (lines[idx - 1] if idx else line)
                entries.append(
                    {
                        "title": _RANGE_RE.sub("", title_line).strip(" |,-–—")[:120],
                        "period": m.group(0),
                        "months": round((end - start).days / 30.4),
                    }
                )
    # merge overlapping intervals to avoid double counting
    intervals.sort()
    merged: list[list[datetime]] = []
    for s, e in intervals:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    years = sum((e - s).days for s, e in merged) / 365.25
    stated = re.findall(r"(\d{1,2}(?:\.\d)?)\+?\s*(?:years|yrs)\s+(?:of\s+)?(?:work\s+|professional\s+)?experience", text, re.I)
    if stated:
        years = max(years, max(float(s) for s in stated))
    return entries[:10], round(years, 1)


def guess_name(text: str) -> str | None:
    for line in text.splitlines()[:6]:
        line = line.strip()
        if 2 <= len(line.split()) <= 4 and re.fullmatch(r"[A-Za-z .'-]+", line) and not _DEGREE_RE.search(line):
            return line.title()
    return None


def build_summary(name, years, skills, education) -> str:
    top_cats = sorted(skills.items(), key=lambda kv: -len(kv[1]))[:3]
    top_skills = [pretty(s) for _, terms in top_cats for s in terms][:8]
    highest = max(education, key=lambda e: _degree_rank(e["degree"]), default=None)
    parts = [name or "The candidate"]
    if years:
        parts.append(f"brings about {years:g} years of experience")
    else:
        parts.append("is an early-career profile")
    if top_cats:
        parts.append("across " + ", ".join(c for c, _ in top_cats))
    s = " ".join(parts) + "."
    if top_skills:
        s += " Core skills: " + ", ".join(top_skills) + "."
    if highest:
        inst = f" from {highest['institution']}" if highest.get("institution") else ""
        s += f" Highest qualification: {highest['degree']}{inst}."
    return s


def parse_resume(path: str) -> dict:
    text = extract_text(path)
    if len(text.strip()) < 30:
        raise ValueError("Could not read text from this file. If it is a scanned image PDF, export it as a text PDF.")
    skills = detect_skills(text)
    education = parse_education(text)
    experience, years = parse_experience(text)
    name = guess_name(text)
    result: dict[str, Any] = {
        "text": text,
        "candidate_name": name,
        "skills": skills,
        "technologies": [t for c, ts in skills.items() if c not in ("Soft Skills", "Business & Management") for t in ts],
        "education": education,
        "experience": experience,
        "experience_years": years,
        "primary_domain": infer_domain(skills),
        "summary": build_summary(name, years, skills, education),
        "parser": "offline",
    }

    if llm.available:
        data = llm.complete_json(
            "You are an expert technical recruiter who parses resumes into structured JSON.",
            "Parse this resume. Return JSON with keys: summary (3 sentences, recruiter tone), "
            "additional_skills (list of skills not in this list: " + json.dumps(sum(skills.values(), [])) + "), "
            "experience (list of {title, company, period}), seniority (intern|junior|mid|senior|lead).\n\n"
            "RESUME:\n" + text[:12000],
        )
        if data:
            result["summary"] = data.get("summary") or result["summary"]
            extra = [s.lower() for s in data.get("additional_skills", []) if isinstance(s, str)][:20]
            if extra:
                result["skills"].setdefault("Other (AI-detected)", extra)
            if isinstance(data.get("experience"), list) and data["experience"]:
                result["experience"] = [
                    {"title": f"{e.get('title', '')} at {e.get('company', '')}".strip(" at"), "period": e.get("period", "")}
                    for e in data["experience"][:10]
                    if isinstance(e, dict)
                ]
            result["seniority"] = data.get("seniority")
            result["parser"] = llm.provider()
    return result
