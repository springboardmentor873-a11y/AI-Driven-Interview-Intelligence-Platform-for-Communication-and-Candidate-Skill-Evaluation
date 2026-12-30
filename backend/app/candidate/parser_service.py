"""Heuristic & rule-based structured information extraction from resume text."""

import re
from typing import Any

# Curated catalog of technical skills by category
TECH_SKILL_CATALOG: dict[str, list[str]] = {
    "programming_languages": [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "C", "Go", "Golang",
        "Rust", "Ruby", "PHP", "Swift", "Kotlin", "SQL", "HTML", "CSS", "R", "Bash",
        "Shell", "Dart", "Scala", "Perl",
    ],
    "frameworks_and_libraries": [
        "React", "React.js", "Next.js", "Vue", "Vue.js", "Angular", "Node.js", "Express",
        "Express.js", "FastAPI", "Django", "Flask", "Spring", "Spring Boot", "ASP.NET",
        "NestJS", "Redux", "Tailwind CSS", "Tailwind", "Bootstrap", "GraphQL", "REST API",
        "RESTful APIs", "FastAPI",
    ],
    "databases": [
        "PostgreSQL", "MySQL", "MongoDB", "Redis", "SQLite", "Cassandra", "Oracle",
        "DynamoDB", "Elasticsearch", "Neo4j", "Firebase", "Firestore", "Supabase",
        "MariaDB", "Snowflake", "BigQuery",
    ],
    "cloud_and_devops": [
        "AWS", "Amazon Web Services", "Azure", "Microsoft Azure", "Google Cloud", "GCP",
        "Docker", "Kubernetes", "K8s", "CI/CD", "GitHub Actions", "Jenkins", "Terraform",
        "Ansible", "Linux", "Ubuntu", "Nginx", "Apache", "Serverless", "Cloudflare",
    ],
    "ai_ml_data": [
        "Machine Learning", "Deep Learning", "Artificial Intelligence", "AI/ML",
        "TensorFlow", "PyTorch", "Scikit-Learn", "sklearn", "Pandas", "NumPy",
        "Natural Language Processing", "NLP", "Computer Vision", "OpenCV", "Keras",
        "Hugging Face", "Transformers", "LLMs", "LangChain", "BERT", "GPT", "Data Science",
        "Data Analysis", "Matplotlib", "Seaborn",
    ],
    "tools_and_platforms": [
        "Git", "GitHub", "GitLab", "Jira", "Postman", "VS Code", "Visual Studio",
        "Figma", "Docker", "Webpack", "Vite", "Pytest", "Jest", "Swagger", "PostgreSQL",
    ],
}


DEGREE_PATTERNS = [
    r"\bB\.?Tech\b|\bBachelor of Technology\b",
    r"\bB\.?E\.?\b|\bBachelor of Engineering\b",
    r"\bB\.?S\.?c?\b|\bBachelor of Science\b",
    r"\bM\.?Tech\b|\bMaster of Technology\b",
    r"\bM\.?S\.?c?\b|\bMaster of Science\b",
    r"\bM\.?C\.?A\.?\b|\bB\.?C\.?A\.?\b",
    r"\bPh\.?D\.?\b|\bDoctor of Philosophy\b",
    r"\bDiploma\b",
    r"\bBachelor'?s degree\b|\bMaster'?s degree\b",
]


def extract_emails(text: str) -> list[str]:
    pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    matches = re.findall(pattern, text)
    # Deduplicate while preserving order
    seen = set()
    results = []
    for m in matches:
        clean = m.strip().lower()
        if clean not in seen:
            seen.add(clean)
            results.append(clean)
    return results


def extract_phone_numbers(text: str) -> list[str]:
    # Match standard US and international phone patterns
    pattern = r"(?:(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}|\+?\d{10,13})"
    matches = re.findall(pattern, text)
    cleaned = []
    for m in matches:
        num = re.sub(r"[^\d+]", "", m)
        if 10 <= len(num) <= 15 and num not in cleaned:
            cleaned.append(m.strip())
    return cleaned


def extract_links(text: str) -> dict[str, str | None]:
    linkedin_match = re.search(
        r"(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+", text, re.IGNORECASE
    )
    github_match = re.search(
        r"(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9_-]+", text, re.IGNORECASE
    )
    portfolio_match = re.search(
        r"(?:https?://)(?:[a-zA-Z0-9_-]+\.)+(?:com|dev|io|tech|me)(?:/[^\s]*)?",
        text,
        re.IGNORECASE,
    )

    return {
        "linkedin": linkedin_match.group(0) if linkedin_match else None,
        "github": github_match.group(0) if github_match else None,
        "portfolio": portfolio_match.group(0) if portfolio_match else None,
    }


def extract_skills(text: str) -> dict[str, list[str]]:
    """Scan resume text against standard technology catalogs."""
    lower_text = f" {text.lower()} "
    # Replace non-alphanumeric (except plus/hash) with spaces for word boundary matching
    normalized = re.sub(r"[^a-zA-Z0-9+#.]", " ", lower_text)

    categorized: dict[str, list[str]] = {cat: [] for cat in TECH_SKILL_CATALOG}
    all_flat: list[str] = []

    for cat, skills in TECH_SKILL_CATALOG.items():
        for skill in skills:
            # Word boundary regex checking
            escaped = re.escape(skill.lower())
            if skill.lower() in ("c", "r") or "+" in skill:
                pattern = rf"(?<=\s){escaped}(?=\s)"
            else:
                pattern = rf"\b{escaped}\b"

            if re.search(pattern, normalized, re.IGNORECASE) or re.search(
                pattern, lower_text, re.IGNORECASE
            ):
                if skill not in categorized[cat]:
                    categorized[cat].append(skill)
                if skill not in all_flat:
                    all_flat.append(skill)

    categorized["all_skills"] = all_flat
    return categorized


def extract_name(text: str, email: str | None = None) -> str:
    """Extract candidate name from header lines."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    skip_words = [
        "resume", "curriculum", "vitae", "page", "email", "phone", "contact", "http", "@",
    ]
    for line in lines[:8]:
        # Skip labels or emails or urls
        if any(w in line.lower() for w in skip_words):
            continue
        # Clean line
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.'-]+$", w) for w in words):
            return line.title()

    if email:
        username = email.split("@")[0]
        parts = re.split(r"[._-]", username)
        if len(parts) >= 2:
            return " ".join(p.title() for p in parts if p.isalpha())

    return "Candidate"


def extract_education(text: str) -> list[dict[str, Any]]:
    """Identify education entries like degree, institution, and years."""
    education_entries = []
    lines = text.split("\n")

    current_entry: dict[str, Any] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Check degree
        for deg_pat in DEGREE_PATTERNS:
            match = re.search(deg_pat, stripped, re.IGNORECASE)
            if match:
                deg_name = match.group(0)
                year_match = re.search(r"\b(19\d\d|20\d\d)\b", stripped)
                current_entry = {
                    "degree": deg_name,
                    "institution": stripped,
                    "graduation_year": year_match.group(0) if year_match else None,
                    "coursework": [],
                }
                education_entries.append(current_entry)
                break

    # If no regex matched, look for University or Institute
    if not education_entries:
        edu_terms = ["university", "institute", "college", "school of"]
        for line in lines:
            if any(term in line.lower() for term in edu_terms):
                year_match = re.search(r"\b(19\d\d|20\d\d)\b", line)
                education_entries.append({
                    "degree": "Higher Education",
                    "institution": line.strip(),
                    "graduation_year": year_match.group(0) if year_match else None,
                    "coursework": [],
                })
                break

    return education_entries


def extract_experience(text: str) -> list[dict[str, Any]]:
    """Identify professional experience blocks."""
    experience_entries = []
    lines = text.split("\n")

    exp_keywords = [
        "software engineer", "developer", "intern", "engineer", "analyst",
        "architect", "consultant", "lead", "specialist", "administrator",
    ]

    for line in lines:
        lower = line.lower()
        if any(role in lower for role in exp_keywords) and len(line.split()) < 12:
            year_match = re.search(
                r"\b(19\d\d|20\d\d)\s*(?:-|–|to)\s*(?:(19\d\d|20\d\d)|present|current)\b",
                line,
                re.IGNORECASE,
            )
            entry = {
                "job_title": line.strip(),
                "company": "Company",
                "duration": year_match.group(0) if year_match else "Experience Period",
                "responsibilities": [],
                "technologies": [],
            }
            experience_entries.append(entry)

    return experience_entries[:5]


def extract_projects(text: str) -> list[dict[str, Any]]:
    """Identify projects and their descriptions."""
    projects = []
    lines = text.split("\n")
    in_project_section = False

    for i, line in enumerate(lines):
        stripped = line.strip()
        lower = stripped.lower()

        project_headers = ["projects", "academic projects", "personal projects", "key projects"]
        section_breaks = [
            "experience", "education", "skills", "certifications", "achievements",
        ]
        if any(h == lower for h in project_headers):
            in_project_section = True
            continue
        elif in_project_section and any(h == lower for h in section_breaks):
            break

        if (
            in_project_section
            and stripped
            and len(stripped.split()) <= 8
            and not stripped.startswith("-")
            and not stripped.startswith("•")
        ):
            # Potential project title
            desc_lines = []
            for j in range(i + 1, min(i + 4, len(lines))):
                next_line = lines[j].strip()
                if next_line.startswith(("-", "•", "*")):
                    desc_lines.append(next_line.lstrip("-•* "))
                elif len(next_line.split()) > 8:
                    desc_lines.append(next_line)

            joined_desc = " ".join(desc_lines)
            tech_candidates = (
                TECH_SKILL_CATALOG["programming_languages"]
                + TECH_SKILL_CATALOG["frameworks_and_libraries"]
            )
            projects.append({
                "name": stripped,
                "description": joined_desc or "Project details and development contributions.",
                "technologies": [t for t in tech_candidates if t.lower() in joined_desc.lower()],
                "contributions": desc_lines,
            })

    return projects[:6]


def parse_resume_text(raw_text: str) -> dict[str, Any]:
    """Execute complete heuristic extraction to parse structured resume data."""
    if not raw_text or not raw_text.strip():
        return {
            "personal_info": {"full_name": "Candidate", "email": None, "phone": None},
            "education": [],
            "experience": [],
            "technical_skills": {cat: [] for cat in TECH_SKILL_CATALOG},
            "all_skills": [],
            "projects": [],
            "certifications": [],
            "achievements": [],
        }

    emails = extract_emails(raw_text)
    primary_email = emails[0] if emails else None
    phones = extract_phone_numbers(raw_text)
    primary_phone = phones[0] if phones else None
    links = extract_links(raw_text)
    full_name = extract_name(raw_text, primary_email)

    skills_dict = extract_skills(raw_text)
    all_skills = skills_dict.pop("all_skills", [])

    education = extract_education(raw_text)
    experience = extract_experience(raw_text)
    projects = extract_projects(raw_text)

    # Certifications detection
    certifications = []
    cert_terms = [
        "certified", "certification", "coursera", "aws certified", "google cloud", "hackerrank",
    ]
    for line in raw_text.split("\n"):
        stripped = line.strip()
        if (
            any(c in stripped.lower() for c in cert_terms)
            and len(stripped.split()) < 12
            and stripped not in certifications
        ):
            certifications.append(stripped)

    return {
        "personal_info": {
            "full_name": full_name,
            "email": primary_email,
            "phone": primary_phone,
            "linkedin": links.get("linkedin"),
            "github": links.get("github"),
            "portfolio": links.get("portfolio"),
        },
        "education": education,
        "experience": experience,
        "technical_skills": skills_dict,
        "all_skills": all_skills,
        "projects": projects,
        "certifications": certifications[:6],
        "achievements": [],
    }
