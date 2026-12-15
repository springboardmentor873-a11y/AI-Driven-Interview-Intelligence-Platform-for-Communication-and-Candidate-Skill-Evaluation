"""Measurable communication/behaviour metrics + layout-aware, generalized resume parsing."""
import re
from datetime import date
import fitz  # PyMuPDF

FILLERS = ["um", "uh", "er", "erm", "hmm", "you know", "i mean", "basically", "actually", "sort of", "kind of", "like"]
HEDGES = ["maybe", "i think", "i guess", "probably", "not sure", "i suppose", "perhaps"]
MIN_WORDS = {"easy": 40, "medium": 60, "hard": 80}
NOT_MENTIONED = "Not mentioned in resume."


def _count(text: str, phrases: list[str]) -> int:
    t = text.lower()
    return sum(len(re.findall(rf"\b{re.escape(p)}\b", t)) for p in phrases)


def clamp(x: float, lo=0.0, hi=100.0) -> float:
    return max(lo, min(hi, x))


def analyze_grammar(transcript: str) -> dict:
    """Lightweight deterministic grammar & sentence-structure analyzer (CPU/zero-Java)."""
    text = (transcript or "").strip()
    words = re.findall(r"[A-Za-z']+", text)
    n = len(words)
    if n < 5:
        return {
            "grammar_score": None,
            "grammar_issue_count": 0,
            "grammar_issues": [],
            "grammar_method": "insufficient_evidence",
        }

    issues: list[str] = []
    low = text.lower()

    # 1. Repeated consecutive words ("the the", "is is")
    for m in re.finditer(r"\b([a-z]{2,})\s+\1\b", low):
        issues.append(f"Repeated word: '{m.group(1)}'")

    # 2. Article mismatches ("a apple", "an book") with standard phonetic exceptions
    a_exc = ("user", "unit", "unique", "universal", "university", "one", "once", "use", "useful", "usage")
    for m in re.finditer(r"\ba\s+([aeiou][a-z]{2,})\b", low):
        if not m.group(1).startswith(a_exc):
            issues.append(f"Article mismatch: 'a {m.group(1)}'")

    an_exc = ("hour", "honest", "honor", "heir", "html", "http", "https", "sql", "ml", "nlp", "llm", "hr")
    for m in re.finditer(r"\ban\s+([bcdfghjklmnpqrstvwxyz][a-z]{1,})\b", low):
        if not m.group(1).startswith(an_exc):
            issues.append(f"Article mismatch: 'an {m.group(1)}'")

    # 3. Common subject-verb agreement errors
    sv_patterns = [
        (r"\b(he|she|it)\s+(don't|were|are|have)\b", "Subject-verb agreement"),
        (r"\b(they|we)\s+(is|was|has)\b", "Subject-verb agreement"),
        (r"\bi\s+(is|are|has)\b", "Subject-verb agreement"),
        (r"\bthere\s+is\s+(many|several|multiple|lots)\b", "Plural agreement"),
    ]
    for pat, label in sv_patterns:
        for m in re.finditer(pat, low):
            issues.append(f"{label}: '{m.group(0)}'")

    # 4. Sentence structure: run-on (>50 words without terminal punctuation) or missing capitalization
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    for s in sentences:
        sw = re.findall(r"[A-Za-z']+", s)
        if len(sw) > 55:
            issues.append("Run-on sentence (>55 words without terminal punctuation)")
        elif len(sw) >= 5 and s[0].islower() and len(sentences) > 1:
            issues.append(f"Lowercase sentence start: '{sw[0]}'")

    issue_count = len(issues)
    # Normalize against max(12, n) so short 10-word answers aren't over-penalized by 1 minor slip
    score = round(clamp(100.0 - (issue_count / max(12, n)) * 400.0), 1)
    return {
        "grammar_score": score,
        "grammar_issue_count": issue_count,
        "grammar_issues": issues[:8],
        "grammar_method": "structural_nlp",
    }


def text_metrics(
    transcript: str,
    duration_s: float,
    input_mode: str = "typed",
    pause_count: int | None = None,
) -> dict:
    words = re.findall(r"[A-Za-z']+", transcript)
    n = len(words)
    is_spoken = input_mode == "spoken"
    fillers = _count(transcript, FILLERS) if is_spoken else None
    gram = analyze_grammar(transcript)
    return {
        "input_mode": input_mode,
        "words": n,
        "filler_count": fillers,
        "filler_rate": (fillers / n if n else 0.0) if fillers is not None else None,
        "hedge_count": _count(transcript, HEDGES),
        "wpm": (n / (duration_s / 60) if duration_s >= 3 and n else None) if is_spoken else None,
        "pause_count": pause_count if is_spoken else None,
        "grammar_score": gram["grammar_score"],
        "grammar_issue_count": gram["grammar_issue_count"],
        "grammar_issues": gram["grammar_issues"],
        "grammar_method": gram["grammar_method"],
    }


def score_filler(rate: float) -> float: return clamp(100 - rate * 1000)


def score_pace(wpm: float | None) -> float | None:
    if wpm is None: return None
    if 120 <= wpm <= 160: return 100.0
    return clamp(100 * (wpm - 60) / 60) if wpm < 120 else clamp(100 * (220 - wpm) / 60)


def score_completeness(words: int, difficulty: str) -> float:
    return clamp(100 * words / MIN_WORDS.get(difficulty, 60))


def score_hesitation(latency_s: float | None) -> float | None:
    if latency_s is None: return None
    return clamp(100 * (10 - latency_s) / 8)


def score_speaking_confidence(hedges: int, words: int) -> float | None:
    return clamp(100 - (hedges / words) * 1500) if words else None


def _stem_token(tok: str) -> str:
    t = tok.lower().strip(".,;:!?\"'()")
    for suf in ("ations", "ation", "ments", "ment", "ness", "ities", "ity", "ing", "ies", "ied", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def keyword_relevance(transcript: str, keywords: list[str]) -> float | None:
    if not keywords: return None
    t = transcript.lower()
    stems = {_stem_token(w) for w in re.findall(r"[A-Za-z0-9_+#.-]+", t)}
    hits = 0
    for k in keywords:
        kl = k.lower()
        if kl in t:
            hits += 1
        else:
            k_tokens = [_stem_token(w) for w in re.findall(r"[A-Za-z0-9_+#.-]+", kl)]
            if k_tokens and all(kt in stems for kt in k_tokens):
                hits += 1
    return round(100 * hits / len(keywords), 1)


# ---------- Layout-aware PDF extraction ----------
def extract_pdf_content(pdf_bytes: bytes) -> tuple[str, list[str], str]:
    """Extract reading-order text (supporting single & two-column layouts) and embedded hyperlinks."""
    pages_text: list[str] = []
    links: list[str] = []
    seen_links: set[str] = set()
    detected_layout = "single-column"

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            for link in page.get_links():
                uri = (link.get("uri") or "").strip()
                if uri and uri.startswith(("http://", "https://", "mailto:")) and uri not in seen_links:
                    seen_links.add(uri)
                    links.append(uri)

            pw = page.rect.width or 612.0
            raw_blocks = [b for b in page.get_text("blocks") if b[6] == 0 and (b[4] or "").strip()]
            if not raw_blocks:
                continue

            left_blocks = [b for b in raw_blocks if b[2] <= pw * 0.52]
            right_blocks = [b for b in raw_blocks if b[0] >= pw * 0.44]
            # Two-column if both left & right columns have non-overlapping blocks and minimal spanning blocks
            spanning = [b for b in raw_blocks if b[0] < pw * 0.44 and b[2] > pw * 0.52]
            if left_blocks and right_blocks and max(b[2] for b in left_blocks) <= min(b[0] for b in right_blocks) and len(spanning) <= 2:
                detected_layout = "two-column"
                spanning.sort(key=lambda b: (round(b[1] / 6), b[0]))
                left_blocks.sort(key=lambda b: (round(b[1] / 6), b[0]))
                right_blocks.sort(key=lambda b: (round(b[1] / 6), b[0]))
                ordered = spanning + left_blocks + right_blocks
            else:
                raw_blocks.sort(key=lambda b: (round(b[1] / 6), b[0]))
                ordered = raw_blocks

            page_chunks = [b[4].strip() for b in ordered if b[4].strip()]
            pages_text.append("\n".join(page_chunks))

    return "\n".join(pages_text), links, detected_layout


def ocr_pdf_bytes(pdf_bytes: bytes) -> str:
    """Free local OCR fallback for scanned/image-only PDFs using PyMuPDF pixmap + Tesseract."""
    try:
        import io
        from PIL import Image
        import pytesseract
    except ImportError:
        return ""

    ocr_pages: list[str] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc[:5]:  # cap at 5 pages to bound CPU/RAM on laptop hardware
            pix = page.get_pixmap(dpi=180)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            txt = pytesseract.image_to_string(img)
            if txt.strip():
                ocr_pages.append(txt.strip())
    return "\n".join(ocr_pages)


# ---------- Generalized resume parsing ----------
SKILLS = {
    "programming_languages": [
        "python", "java", "javascript", "typescript", "c++", "c#", "c", "go", "golang", "rust",
        "kotlin", "swift", "php", "ruby", "sql", "r", "scala", "dart", "bash", "powershell",
    ],
    "frameworks": [
        "react", "angular", "vue", "django", "fastapi", "flask", "spring", "spring boot",
        "node.js", "express", "next.js", "tailwind", ".net", "redux", "graphql", "pandas",
        "streamlit", "svelte", "nest.js",
    ],
    "databases": [
        "postgresql", "postgres", "mysql", "mongodb", "redis", "sqlite", "oracle",
        "elasticsearch", "dynamodb", "firebase", "cassandra", "snowflake", "bigquery",
    ],
    "ai_ml_technologies": [
        "machine learning", "deep learning", "nlp", "natural language processing", "tensorflow",
        "pytorch", "scikit-learn", "opencv", "langchain", "hugging face", "llm", "rag",
        "computer vision", "transformers", "numpy", "spark", "tableau", "power bi", "xgboost",
    ],
    "development_tools": [
        "git", "github", "gitlab", "jira", "postman", "figma", "excel", "agile", "scrum",
        "vs code", "pytest", "playwright", "jest", "webpack", "vite", "linux", "vitest",
    ],
    "cloud_technologies": [
        "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "terraform",
        "jenkins", "github actions", "ci/cd", "ec2", "s3", "lambda", "nginx",
    ],
}

# Full degree phrases (case-insensitive, word-bounded)
_FULL_DEGREES = (
    r"\b(?:"
    r"ph\.?\s*d\.?"
    r"|doctor(?:ate)?(?:\s+of\s+[a-z][a-z &/]{2,40})?"
    r"|bachelor(?:'s)?(?:\s+(?:of|in)\s+[a-z][a-z &/]{2,45})?"
    r"|master(?:'s)?(?:\s+(?:of|in)\s+[a-z][a-z &/]{2,45})?"
    r"|associate(?:'s)?(?:\s+(?:of|in|degree)(?:\s+[a-z][a-z &/]{2,35})?)?"
    r"|post[- ]?graduate\s+(?:diploma|certificate)(?:\s+(?:in|of)\s+[a-z][a-z &/]{2,40})?"
    r"|diploma(?:\s+in\s+[a-z][a-z &/]{2,40})?"
    r")\b"
)
# Dotted or multi-char abbreviations (case-insensitive, strict boundaries)
_ABBR_DEGREES_CI = (
    r"(?<![A-Za-z])(?:"
    r"b\.?\s*tech|m\.?\s*tech|b\.?\s*sc\.?|m\.?\s*sc\.?|b\.?\s*com\.?|m\.?\s*com\.?"
    r"|m\.?\s*phil\.?|m\.?b\.?a\.?|b\.?b\.?a\.?|b\.?c\.?a\.?|m\.?c\.?a\.?|pgdm"
    r"|b\.e\.|m\.e\.|b\.a\.|m\.a\.|b\.s\.|m\.s\.|ll\.b\.?|ll\.m\.?"
    r")(?![A-Za-z])"
)
# Undotted 2-letter abbreviations: MUST be uppercase (prevents matching 'Ma', 'ma', 'me', 'be', 'ba')
_SHORT_ABBR_CS = r"(?<![A-Za-z])(?:BE|ME|BA|MA|BS|MS)(?![A-Za-z.])"

_FULL_DEG_RE = re.compile(_FULL_DEGREES, re.I)
_ABBR_DEG_CI_RE = re.compile(_ABBR_DEGREES_CI, re.I)
_SHORT_DEG_CS_RE = re.compile(_SHORT_ABBR_CS)


def _find_degree(text: str) -> re.Match | None:
    for pat in (_FULL_DEG_RE, _ABBR_DEG_CI_RE, _SHORT_DEG_CS_RE):
        m = pat.search(text)
        if m:
            return m
    return None


def _find_all_degrees(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for pat in (_FULL_DEG_RE, _ABBR_DEG_CI_RE, _SHORT_DEG_CS_RE):
        for m in pat.finditer(text):
            val = re.sub(r"\s+", " ", m.group(0)).strip()
            if val.lower() not in seen:
                seen.add(val.lower())
                found.append(val.lower())
    return found


INSTITUTION_CUE = re.compile(
    r"\b(university|institute|college|school|academy|polytechnic|iit|nit|iiit|mit|stanford|harvard)\b",
    re.I,
)
DATE_RANGE_RE = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}|(?:0?[1-9]|1[0-2])/\d{4}|\d{4})"
    r"\s*(?:-|–|—|to)+\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}|(?:0?[1-9]|1[0-2])/\d{4}|\d{4}|present|current|ongoing)",
    re.I,
)
GRAD_DATE_RE = re.compile(
    r"(?:expected\s+)?(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?(?:19|20)\d{2}",
    re.I,
)
GPA_RE = re.compile(
    r"(?:cgpa|gpa|grade|score|percentage|marks)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?(?:\s*/\s*[0-9]+(?:\.[0-9]+)?)?%?)",
    re.I,
)
IMPACT_CUE = re.compile(
    r"(\d+%|\$\d+|built|improved|reduced|increased|designed|launched|led|implemented|automated|delivered|managed|saved|optimized)",
    re.I,
)

SECTION_KEYWORDS = {
    "summary": ("summary", "profile", "objective", "about me", "career overview", "executive summary"),
    "skills": ("skill", "competenc", "tech stack", "technologies", "proficienc", "tools &"),
    "experience": ("experience", "employment", "work history", "career history", "internship", "positions held"),
    "projects": ("project", "initiatives", "portfolio", "research work", "publications & projects"),
    "education": ("education", "academic", "qualification", "credentials", "scholastic"),
    "certifications": ("certification", "certificate", "license", "accreditation"),
    "achievements": ("achievement", "award", "honor", "honour", "accomplishment", "leadership", "extracurricular", "hackathon", "highlights"),
}


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*[•●▪○‣◦\-\*\u2022>]+\s*", "", line).strip()


def _is_bullet(raw: str) -> bool:
    return bool(re.match(r"^\s*[•●▪○‣◦\-\*\u2022>]\s+", raw))


def _detect_skills(text: str) -> tuple[dict[str, list[str]], list[str]]:
    low = text.lower()
    found: dict[str, list[str]] = {}
    for cat, items in SKILLS.items():
        hits = [s for s in items if re.search(rf"(?<![\w+#.]){re.escape(s)}(?![\w+#])", low)]
        found[cat] = hits
    all_skills = sorted({s for v in found.values() for s in v})
    return found, all_skills


def _extract_domain_skills(skills_lines: list[str], known: set[str]) -> list[str]:
    extra: list[str] = []
    seen = set(known)
    for raw in skills_lines:
        clean = _clean_line(raw)
        if ":" in clean:
            clean = clean.split(":", 1)[1]
        for token in re.split(r"[,;|/•]+", clean):
            t = token.strip().strip(".")
            tl = t.lower()
            if 2 <= len(t) <= 40 and tl not in seen and not re.search(r"\d{4}", t):
                seen.add(tl)
                extra.append(t)
    return extra[:20]


def _match_heading(line: str) -> str | None:
    if any(sep in line for sep in (" - ", " | ", " @ ", ", ", "(", ")")):
        return None
    stripped = re.sub(r"^[\d.)\s]+", "", line).strip()
    stripped = re.sub(r"[:\-_=|]+$", "", stripped).strip()
    if not stripped or len(stripped) > 45 or len(stripped.split()) > 5 or re.search(r"\d{4}", stripped):
        return None
    low = stripped.lower()
    for sec, kws in SECTION_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}", low) for kw in kws):
            return sec
    return None


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched = _match_heading(line)
        if matched and not _is_bullet(raw_line):
            current = matched
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(raw_line.rstrip())
    return sections


def _extract_grad_date(text: str) -> str:
    dr = DATE_RANGE_RE.search(text)
    if dr:
        return re.sub(r"\s+", " ", dr.group(0)).strip()
    gd = GRAD_DATE_RE.findall(text)
    return gd[-1].strip() if gd else NOT_MENTIONED


def _parse_education(lines: list[str], full_text: str) -> tuple[list[str], list[dict]]:
    source_lines = lines if lines else [l.strip() for l in full_text.splitlines() if _find_degree(l)]
    edu_strings: list[str] = []
    details: list[dict] = []
    seen_deg: set[str] = set()
    seen_records: set[tuple[str, str, str]] = set()

    for raw in source_lines:
        clean = _clean_line(raw)
        if not clean:
            continue
        deg_m = _find_degree(clean)
        has_inst = bool(INSTITUTION_CUE.search(clean))
        gpa_m = GPA_RE.search(clean)
        grad_date = _extract_grad_date(clean)

        if deg_m:
            deg = re.sub(r"\s+", " ", deg_m.group(0)).strip()
            if deg.lower() not in seen_deg:
                seen_deg.add(deg.lower())
                edu_strings.append(deg.lower())
            after_deg = clean[deg_m.end():]
            spec_m = re.search(r"^(?:\s*(?:in|of|-|–|:)\s*)([A-Za-z0-9 &/]+?)(?:\s*[,|\-–(]|$)", after_deg, re.I)
            spec = spec_m.group(1).strip() if spec_m and not INSTITUTION_CUE.search(spec_m.group(1)) else NOT_MENTIONED
            inst = NOT_MENTIONED
            if has_inst:
                for seg in re.split(r"\s*[|•]\s*|,\s*", clean):
                    if INSTITUTION_CUE.search(seg) and not _find_degree(seg):
                        inst = re.sub(r"^(?:at|from)\s+", "", seg, flags=re.I).strip(" .-")
                        break
                if inst == NOT_MENTIONED:
                    # Handle "Degree from Institution" on same segment
                    inst_m = re.search(r"(?:at|from|,|\||-)\s*([A-Z][A-Za-z0-9 &.,'-]+)$", clean)
                    if inst_m and INSTITUTION_CUE.search(inst_m.group(1)):
                        inst = inst_m.group(1).strip(" .-")
            details.append({
                "degree": deg,
                "institution": inst,
                "specialization": spec,
                "academic_performance": gpa_m.group(1).strip() if gpa_m else NOT_MENTIONED,
                "graduation_year": grad_date,
            })
        elif details:
            last = details[-1]
            if has_inst and last["institution"] == NOT_MENTIONED:
                inst_part = re.split(r"\s*[|•]\s*", clean)[0].strip(" ,.-")
                if not GPA_RE.search(inst_part):
                    last["institution"] = inst_part
            if gpa_m and last["academic_performance"] == NOT_MENTIONED:
                last["academic_performance"] = gpa_m.group(1).strip()
            if grad_date != NOT_MENTIONED and last["graduation_year"] == NOT_MENTIONED:
                last["graduation_year"] = grad_date
        elif has_inst:
            details.append({
                "degree": NOT_MENTIONED,
                "institution": re.split(r"\s*[|•]\s*|,\s*", clean)[0].strip(" .-"),
                "specialization": NOT_MENTIONED,
                "academic_performance": gpa_m.group(1).strip() if gpa_m else NOT_MENTIONED,
                "graduation_year": grad_date,
            })

    deduped: list[dict] = []
    for d in details:
        key = (d["degree"].lower(), d["institution"].lower(), d["graduation_year"].lower())
        if key not in seen_records:
            seen_records.add(key)
            deduped.append(d)

    if not edu_strings:
        edu_strings = _find_all_degrees(full_text)
    return edu_strings, deduped


def _parse_experience(lines: list[str]) -> list[dict]:
    if not lines:
        return []
    entries: list[dict] = []
    cur: dict | None = None

    for raw in lines:
        bullet = _is_bullet(raw)
        clean = _clean_line(raw)
        if not clean:
            continue
        dr = DATE_RANGE_RE.search(clean)
        has_sep = any(sep in clean for sep in (" | ", " @ ", " at ", " — ", " – ", " - "))

        # Multi-line header continuation (e.g. line 1 was Role, line 2 has Company + Dates before any bullets)
        if not bullet and cur and not cur["responsibilities"] and not cur["contributions"] and dr and cur["duration"] == NOT_MENTIONED:
            cur["duration"] = dr.group(0).strip()
            rem = DATE_RANGE_RE.sub("", clean).strip(" ,|-–—()")
            if rem and cur["company"] == NOT_MENTIONED:
                cur["company"] = rem
            continue

        if not bullet and (dr or (has_sep and len(clean) < 110)):
            if cur:
                entries.append(cur)
            duration = dr.group(0).strip() if dr else NOT_MENTIONED
            head = DATE_RANGE_RE.sub("", clean).strip(" ,|-–—()")
            designation, company = NOT_MENTIONED, NOT_MENTIONED
            for sep in (" at ", " @ ", " | ", " — ", " – ", " - "):
                if sep in head:
                    p1, p2 = [p.strip() for p in head.split(sep, 1)]
                    designation = p1 or NOT_MENTIONED
                    company = p2 or NOT_MENTIONED
                    break
            if designation == NOT_MENTIONED and head:
                designation = head
            cur = {
                "company": company,
                "designation": designation,
                "duration": duration,
                "responsibilities": [],
                "contributions": [],
            }
        elif cur:
            if not bullet and (cur["responsibilities"] or cur["contributions"]):
                # Join wrapped continuation line onto the previous bullet
                target = cur["contributions"] if cur["contributions"] else cur["responsibilities"]
                target[-1] = f"{target[-1]} {clean}"
            elif IMPACT_CUE.search(clean):
                cur["contributions"].append(clean)
            else:
                cur["responsibilities"].append(clean)
        else:
            cur = {
                "company": NOT_MENTIONED,
                "designation": clean[:100],
                "duration": NOT_MENTIONED,
                "responsibilities": [],
                "contributions": [],
            }
    if cur:
        entries.append(cur)
    return entries


def _parse_projects(lines: list[str]) -> list[dict]:
    if not lines:
        return []
    projects: list[dict] = []
    cur: dict | None = None

    for raw in lines:
        bullet = _is_bullet(raw)
        clean = _clean_line(raw)
        if not clean:
            continue
        is_title = not bullet and len(clean) < 120 and (
            ":" in clean or "|" in clean or "—" in clean or " - " in clean or not cur
            or (cur and (cur["implementation_details"] != NOT_MENTIONED or cur["outcomes"] != NOT_MENTIONED))
        )
        if is_title:
            if cur:
                projects.append(cur)
            name_part = re.split(r"\s*[|:\-–—]\s*", clean, maxsplit=1)[0].strip()
            _, proj_skills = _detect_skills(clean)
            obj = clean.split(":", 1)[1].strip() if ":" in clean and clean.split(":", 1)[1].strip() else clean
            cur = {
                "name": name_part or clean,
                "objective": obj,
                "technologies": proj_skills,
                "implementation_details": NOT_MENTIONED,
                "outcomes": NOT_MENTIONED,
            }
        elif cur:
            _, more_skills = _detect_skills(clean)
            cur["technologies"] = sorted(set(cur["technologies"]) | set(more_skills))
            if re.search(r"(\d+%|accuracy|latency|users|reduced|improved|achieved|result|saved)", clean, re.I):
                cur["outcomes"] = clean if cur["outcomes"] == NOT_MENTIONED else f"{cur['outcomes']} {clean}"
            else:
                cur["implementation_details"] = (
                    clean if cur["implementation_details"] == NOT_MENTIONED else f"{cur['implementation_details']} {clean}"
                )
    if cur:
        projects.append(cur)
    return projects


def _parse_certifications(lines: list[str]) -> list[dict]:
    certs: list[dict] = []
    seen: set[str] = set()
    for raw in lines:
        clean = _clean_line(raw)
        if not clean or clean.lower() in seen:
            continue
        seen.add(clean.lower())
        name, issuer = clean, NOT_MENTIONED
        for sep in (" by ", " — ", " – ", " - ", " | "):
            if sep in clean:
                p1, p2 = clean.split(sep, 1)
                name, issuer = p1.strip(), p2.strip() or NOT_MENTIONED
                break
        if issuer == NOT_MENTIONED:
            m = re.search(r"^(.+?)\s*\(([^)]+)\)$", clean)
            if m:
                name, issuer = m.group(1).strip(), m.group(2).strip()
        certs.append({"name": name, "issuer": issuer})
    return certs


def _parse_achievements(lines: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in lines:
        c = _clean_line(raw)
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out


def _derive_strengths(parsed: dict) -> list[str]:
    strengths: list[str] = []
    ts = parsed.get("technical_skills", {})
    if ts.get("programming_languages"):
        strengths.append(f"Software development in {', '.join(ts['programming_languages'][:4])}")
    if ts.get("frameworks"):
        strengths.append(f"Application & API engineering with {', '.join(ts['frameworks'][:4])}")
    if ts.get("ai_ml_technologies"):
        strengths.append(f"Applied AI/ML & data modeling ({', '.join(ts['ai_ml_technologies'][:4])})")
    if ts.get("cloud_technologies") or ts.get("databases"):
        infra = (ts.get("cloud_technologies", []) + ts.get("databases", []))[:4]
        strengths.append(f"Data systems & cloud infrastructure ({', '.join(infra)})")
    if parsed.get("domain_skills"):
        strengths.append(f"Domain capabilities: {', '.join(parsed['domain_skills'][:4])}")
    if parsed.get("work_experience"):
        strengths.append(f"Professional delivery across {len(parsed['work_experience'])} role(s)")
    if parsed.get("projects"):
        strengths.append(f"End-to-end project execution ({len(parsed['projects'])} project(s))")
    if parsed.get("achievements"):
        strengths.append("Recognized awards, competitions, or leadership impact")
    return strengths or [NOT_MENTIONED]


def _derive_focus_areas(parsed: dict) -> list[str]:
    areas: list[str] = []
    for proj in parsed.get("projects", [])[:3]:
        techs = f" ({', '.join(proj['technologies'][:4])})" if proj.get("technologies") else ""
        areas.append(f"Project deep-dive: {proj['name']}{techs}")
    for exp in parsed.get("work_experience", [])[:2]:
        role = exp.get("designation") if exp.get("designation") != NOT_MENTIONED else "Role experience"
        comp = f" at {exp['company']}" if exp.get("company") != NOT_MENTIONED else ""
        areas.append(f"Architecture & measurable impact in {role}{comp}")
    ts = parsed.get("technical_skills", {})
    for cat, label in (
        ("ai_ml_technologies", "AI/ML modeling & evaluation"),
        ("frameworks", "Framework internals & API design"),
        ("databases", "Database schema, indexing & query optimization"),
        ("cloud_technologies", "Cloud deployment, containers & CI/CD"),
    ):
        if ts.get(cat):
            areas.append(f"{label}: {', '.join(ts[cat][:4])}")
    if parsed.get("domain_skills") and len(areas) < 4:
        areas.append(f"Domain problem-solving: {', '.join(parsed['domain_skills'][:4])}")
    return areas[:8] or [NOT_MENTIONED]


def parse_resume(text: str, links: list[str] | None = None, layout: str = "single-column") -> dict:
    low = text.lower()
    tech_skills, all_skills = _detect_skills(text)
    years = [int(y) for y in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", low)]
    ranges = DATE_RANGE_RE.findall(low)
    span = 0
    for a, b in ranges:
        ya = int(re.search(r"\d{4}", a).group(0))
        yb = date.today().year if b.lower() in ("present", "current", "ongoing") else int(re.search(r"\d{4}", b).group(0))
        span += max(0, yb - ya)

    sections = _split_sections(text)
    domain_skills = _extract_domain_skills(sections.get("skills", []), set(all_skills))
    edu_strings, edu_details = _parse_education(sections.get("education", []), text)
    work_exp = _parse_experience(sections.get("experience", []))
    projects = _parse_projects(sections.get("projects", []))
    certs = _parse_certifications(sections.get("certifications", []))
    achievements = _parse_achievements(sections.get("achievements", []))

    legacy_cats = {k: v for k, v in tech_skills.items() if v}

    parsed = {
        "skills": all_skills,
        "domain_skills": domain_skills,
        "technologies_by_category": legacy_cats,
        "technical_skills": tech_skills,
        "experience": {
            "stated_years": max(years) if years else None,
            "date_range_years": span or None,
            "date_ranges": [f"{a}-{b}" for a, b in ranges],
        },
        "education": edu_strings,
        "education_details": edu_details,
        "work_experience": work_exp,
        "projects": projects,
        "certifications": certs,
        "achievements": achievements,
        "links": links or [],
        "layout": layout,
    }
    parsed["core_strengths"] = _derive_strengths(parsed)
    parsed["interview_focus_areas"] = _derive_focus_areas(parsed)
    return parsed


def basic_summary(p: dict) -> str:
    """Comprehensive extractive summary synthesized from extracted resume facts when LLM is unavailable."""
    parts: list[str] = []
    exp_meta = p.get("experience", {})
    yrs = exp_meta.get("stated_years") or exp_meta.get("date_range_years")
    work = p.get("work_experience", [])
    edu = p.get("education_details", [])
    ts = p.get("technical_skills", {})
    projects = p.get("projects", [])
    certs = p.get("certifications", [])
    achievements = p.get("achievements", [])
    domain_skills = p.get("domain_skills", [])

    if work:
        roles = [
            f"{w['designation']}" + (f" at {w['company']}" if w.get("company") and w["company"] != NOT_MENTIONED else "")
            for w in work[:2] if w.get("designation") and w["designation"] != NOT_MENTIONED
        ]
        exp_phrase = f" with approximately {yrs} year(s) of experience" if yrs else ""
        if roles:
            parts.append(f"The candidate brings hands-on background{exp_phrase}, having worked as {', '.join(roles)}.")
        elif yrs:
            parts.append(f"The candidate indicates approximately {yrs} year(s) of professional experience.")
    elif yrs:
        parts.append(f"The candidate indicates approximately {yrs} year(s) of experience.")

    skill_clauses = []
    for key, label in (
        ("programming_languages", "programming languages"),
        ("frameworks", "frameworks"),
        ("databases", "databases"),
        ("ai_ml_technologies", "AI/ML technologies"),
        ("cloud_technologies", "cloud and DevOps tools"),
        ("development_tools", "development tools"),
    ):
        vals = ts.get(key) or []
        if vals:
            skill_clauses.append(f"{label} including {', '.join(vals[:5])}")
    if skill_clauses:
        parts.append("Their technical stack spans " + "; ".join(skill_clauses[:4]) + ".")
    elif domain_skills:
        parts.append("Core domain competencies include " + ", ".join(domain_skills[:8]) + ".")
    elif p.get("skills"):
        parts.append("Detected technical skills include " + ", ".join(p["skills"][:12]) + ".")

    if projects:
        proj_names = [pr["name"] for pr in projects[:3] if pr.get("name")]
        if proj_names:
            parts.append(f"Key documented projects include {', '.join(proj_names)}, demonstrating practical implementation and problem-solving.")

    if edu:
        first_edu = edu[0]
        deg = first_edu.get("degree", "")
        spec = f" in {first_edu['specialization']}" if first_edu.get("specialization") and first_edu["specialization"] != NOT_MENTIONED else ""
        inst = f" from {first_edu['institution']}" if first_edu.get("institution") and first_edu["institution"] != NOT_MENTIONED else ""
        if deg != NOT_MENTIONED or inst:
            parts.append(f"Academically, the candidate holds {deg if deg != NOT_MENTIONED else 'an academic qualification'}{spec}{inst}.")
    elif p.get("education"):
        parts.append("Academic qualifications include " + ", ".join(p["education"][:3]) + ".")

    if certs:
        parts.append(f"They also list {len(certs)} certification(s), including {certs[0]['name']}.")
    if achievements:
        parts.append(f"Notable accomplishments include {achievements[0]}.")

    return " ".join(parts) or "Not enough structured information detected in this resume."
