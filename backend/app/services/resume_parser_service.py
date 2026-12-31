import re
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

import pypdf
import docx
from fastapi import HTTPException, status

logger = logging.getLogger("smarthire_ai.resume_parser")

# =====================================================================
# Comprehensive Industry Skill Taxonomy
# =====================================================================

PROGRAMMING_LANGUAGES = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "C", "Go", "Golang",
    "Rust", "Ruby", "PHP", "Swift", "Kotlin", "Dart", "R", "Scala", "Bash", "Shell",
    "SQL", "Lua", "Perl", "Haskell", "MATLAB"
]

FRONTEND_TECHNOLOGIES = [
    "React", "React Native", "Next.js", "Vue.js", "Vue", "Angular", "Svelte",
    "HTML5", "HTML", "CSS3", "CSS", "Tailwind CSS", "Tailwind", "Bootstrap",
    "Sass", "SCSS", "Redux", "Zustand", "Webpack", "Vite", "JavaScript", "TypeScript",
    "jQuery", "Material UI", "Chakra UI"
]

BACKEND_TECHNOLOGIES = [
    "FastAPI", "Django", "Flask", "Node.js", "Express.js", "Express", "Spring Boot",
    "Spring", "ASP.NET", ".NET", "Ruby on Rails", "NestJS", "Fastify", "GraphQL",
    "gRPC", "REST APIs", "RESTful APIs", "REST", "Microservices", "WebSockets",
    "Celery", "OAuth2", "JWT", "Laravel"
]

DATABASES_LIST = [
    "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Cassandra", "DynamoDB",
    "Elasticsearch", "Firebase", "Supabase", "Prisma", "SQLAlchemy", "Mongoose",
    "Oracle", "SQL Server", "MariaDB", "Neo4j", "Firestore"
]

AI_ML_SKILLS = [
    "Machine Learning", "Deep Learning", "NLP", "Natural Language Processing",
    "Computer Vision", "TensorFlow", "PyTorch", "Scikit-Learn", "Keras", "OpenCV",
    "Pandas", "NumPy", "Data Science", "LLM", "LLMs", "RAG", "LangChain",
    "Generative AI", "Transformers", "Hugging Face", "Feature Engineering",
    "Reinforcement Learning", "Neural Networks", "Statistical Modeling"
]

TOOLS_AND_PLATFORMS = [
    "Git", "GitHub", "GitLab", "Bitbucket", "Docker", "Kubernetes", "AWS",
    "Amazon Web Services", "Azure", "Google Cloud", "GCP", "Terraform", "CI/CD",
    "GitHub Actions", "GitLab CI", "Jenkins", "Ansible", "Nginx", "Linux",
    "Serverless", "Kafka", "RabbitMQ", "Postman", "Jira", "Vercel", "Netlify",
    "Heroku", "Prometheus", "Grafana"
]

FRAMEWORKS_AND_TOOLS = list(dict.fromkeys(
    FRONTEND_TECHNOLOGIES + BACKEND_TECHNOLOGIES + DATABASES_LIST + TOOLS_AND_PLATFORMS
))

TECHNICAL_SKILLS = [
    "Distributed Systems", "System Design", "Object-Oriented Programming", "OOP",
    "Data Structures", "Algorithms", "Unit Testing", "Integration Testing", "TDD",
    "Agile", "Scrum", "CI/CD Pipeline", "Database Optimization", "Performance Tuning",
    "Network Protocols", "Cybersecurity", "Authentication", "Cloud Architecture"
] + AI_ML_SKILLS

SOFT_SKILLS = [
    "Leadership", "Cross-Functional Collaboration", "Collaboration", "Teamwork",
    "Communication", "Problem Solving", "Critical Thinking", "Time Management",
    "Mentorship", "Adaptability", "Conflict Resolution", "Analytical Thinking",
    "Stakeholder Management", "Project Management", "Strategic Planning", "Creativity"
]

CERTIFICATION_KEYWORDS = [
    "AWS Certified", "Solutions Architect", "Developer Associate", "Cloud Practitioner",
    "Azure Fundamentals", "Azure Solutions Architect", "Google Cloud Certified",
    "Professional Cloud Architect", "Certified Kubernetes Administrator", "CKA",
    "Certified Information Systems Security Professional", "CISSP", "PMP",
    "CompTIA Security+", "CompTIA Network+", "Oracle Certified", "Terraform Associate",
    "Scrum Master", "CSM"
]

DEGREE_PATTERNS = [
    r"\b(?:Ph\.?D|Doctor of Philosophy)\b",
    r"\b(?:M\.?S\.?|M\.?Tech|Master of Science|Master of Technology|MCA|MBA|Master of Business Administration)\b",
    r"\b(?:B\.?S\.?|B\.?Tech|B\.?E\.?|Bachelor of Science|Bachelor of Technology|Bachelor of Engineering|BCA|B\.?A\.?)\b",
    r"\b(?:Associate Degree|Diploma)\b",
]

ROLE_SIGNALS = {
    "Frontend Engineer": ["React", "Vue", "Angular", "CSS", "HTML", "TypeScript", "Tailwind", "Next.js", "Redux", "Frontend"],
    "Backend Engineer": ["Python", "FastAPI", "Django", "Node.js", "Express", "PostgreSQL", "SQL", "Redis", "Microservices", "Backend"],
    "Full Stack Engineer": ["React", "Node.js", "TypeScript", "Full Stack", "Fullstack", "PostgreSQL", "Next.js", "FastAPI"],
    "DevOps / Cloud Engineer": ["Docker", "Kubernetes", "AWS", "Terraform", "CI/CD", "Azure", "GCP", "Linux", "Jenkins", "DevOps"],
    "AI / Data Scientist": ["Machine Learning", "PyTorch", "TensorFlow", "Pandas", "NumPy", "Scikit-Learn", "NLP", "Computer Vision", "Data Science"]
}


class ResumeParserService:
    @staticmethod
    def extract_text_from_file(file_path: str, file_type: str) -> Tuple[str, int]:
        """
        Extracts clean, readable text from PDF or DOCX resume documents.
        Returns: (extracted_text, page_or_paragraph_count)
        Raises HTTPException on corrupted, empty, or unreadable files.
        """
        path = Path(file_path)
        if not path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume file not found on server.")

        ext = path.suffix.lower()
        extracted_text = ""
        count = 0

        if ext == ".pdf":
            try:
                reader = pypdf.PdfReader(str(path))
                count = len(reader.pages)
                if count == 0:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="The uploaded PDF document contains 0 pages."
                    )

                page_texts = []
                for idx, page in enumerate(reader.pages):
                    t = ""
                    try:
                        t = page.extract_text() or ""
                    except Exception:
                        t = ""
                    # Fallback to layout extraction mode for multi-column/complex PDFs
                    if len(t.strip()) < 20:
                        try:
                            layout_t = page.extract_text(extraction_mode="layout") or ""
                            if len(layout_t.strip()) > len(t.strip()):
                                t = layout_t
                        except Exception:
                            pass
                    if t.strip():
                        page_texts.append(t.strip())
                extracted_text = "\n\n".join(page_texts)

                # Optional OCR fallback for scanned PDFs when pytesseract + pdf2image are installed
                if len(re.findall(r"\b\w+\b", extracted_text)) < 10:
                    try:
                        import pytesseract
                        from pdf2image import convert_from_path
                        images = convert_from_path(str(path), dpi=200)
                        ocr_pages = [pytesseract.image_to_string(img) for img in images]
                        ocr_text = "\n\n".join(p.strip() for p in ocr_pages if p.strip())
                        if len(re.findall(r"\b\w+\b", ocr_text)) >= 10:
                            extracted_text = ocr_text
                            count = len(images)
                    except ImportError:
                        logger.info("Optional OCR libraries (pytesseract/pdf2image) not installed.")
                    except Exception as ocr_exc:
                        logger.warning(f"OCR fallback failed on {file_path}: {ocr_exc}")

            except Exception as exc:
                if isinstance(exc, HTTPException):
                    raise exc
                logger.error(f"PDF extraction error on {file_path}: {exc}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unable to read PDF file. The file may be password-protected, encrypted, or corrupted: {str(exc)}"
                )

        elif ext in [".docx", ".doc"]:
            try:
                doc = docx.Document(str(path))
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                # Include tables
                for table in doc.tables:
                    for row in table.rows:
                        row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                        if row_text:
                            paragraphs.append(row_text)
                count = len(paragraphs)
                extracted_text = "\n".join(paragraphs)
            except Exception as exc:
                logger.error(f"DOCX extraction error on {file_path}: {exc}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unable to parse Word document: {str(exc)}"
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. SmartHire AI supports PDF and DOCX documents."
            )

        # Sanitize and validate extracted content
        cleaned_text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", extracted_text)
        cleaned_text = re.sub(r"\r\n|\r", "\n", cleaned_text)
        cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text).strip()

        words = re.findall(r"\b\w+\b", cleaned_text)
        if len(cleaned_text) < 30 or len(words) < 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "This document contains no readable digital text. "
                    "It appears to be a scanned image or empty file. "
                    "Please upload a standard PDF with selectable vector text."
                )
            )

        return cleaned_text, count

    @staticmethod
    def extract_skills_and_entities(text: str, page_count: int = 1, target_role: Optional[str] = None) -> Dict[str, Any]:
        """
        AI entity and skill extraction engine.
        Parses text for contact details, summary, programming languages, frameworks,
        technical & soft skills, education credentials, work experience, internships,
        projects, certifications, achievements, and calculates a transparent ATS score.
        """
        text_lower = text.lower()
        words = re.findall(r"\b\w+\b", text)
        word_count = len(words)
        lines = [line.strip() for line in text.split("\n") if line.strip()]

        # 0. Contact & Candidate Identity Extraction
        email_match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text)
        email = email_match.group(0) if email_match else None

        phone_match = re.search(
            r"(?<!\d)(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?)?\d{3,5}[\s.\-]?\d{4}(?!\d)",
            text,
        )
        phone = phone_match.group(0).strip() if phone_match else None

        # Candidate name heuristic: first clean header line without contact markers or section headings
        section_heading_re = re.compile(
            r"^(?:resume|curriculum vitae|cv|summary|objective|profile|professional summary|"
            r"education|experience|work experience|internships?|projects?|skills|technical skills|"
            r"certifications?|awards?|achievements?|contact|references)\b",
            re.IGNORECASE,
        )
        candidate_name = None
        for line in lines[:8]:
            clean = re.sub(r"[^A-Za-z\s.'\-]", "", line).strip()
            if (
                not clean
                or "@" in line
                or "http" in line.lower()
                or "linkedin" in line.lower()
                or "github" in line.lower()
                or re.search(r"\d{3,}", line)
                or section_heading_re.search(line)
            ):
                continue
            tokens = clean.split()
            if 1 <= len(tokens) <= 4 and all(len(tok) >= 2 for tok in tokens):
                candidate_name = clean.title() if clean.isupper() else clean
                break

        # Helper for exact-token skill matching
        def _match_list(vocab: List[str]) -> List[str]:
            matched = []
            for item in vocab:
                pattern = r"(?<!\w)" + re.escape(item.lower()) + r"(?!\w)"
                if re.search(pattern, text_lower):
                    matched.append(item)
            return matched

        # 1. Categorized Skill Extraction (6 technical categories + soft skills)
        found_languages = _match_list(PROGRAMMING_LANGUAGES)
        found_frontend = _match_list(FRONTEND_TECHNOLOGIES)
        found_backend = _match_list(BACKEND_TECHNOLOGIES)
        found_databases = _match_list(DATABASES_LIST)
        found_ai_ml = _match_list(AI_ML_SKILLS)
        found_tools_platforms = _match_list(TOOLS_AND_PLATFORMS)
        found_tech_skills = _match_list(TECHNICAL_SKILLS)
        found_soft_skills = _match_list(SOFT_SKILLS)

        # Backward-compatible union for older callers
        found_frameworks = list(dict.fromkeys(
            found_frontend + found_backend + found_databases + found_tools_platforms
        ))
        all_unique_skills = sorted(list(set(
            found_languages + found_frontend + found_backend + found_databases
            + found_ai_ml + found_tools_platforms + found_tech_skills
        )))

        # Section parser helper
        section_stop_re = re.compile(
            r"^(?:summary|objective|profile|professional summary|about me|education|academic(?:s| background)?|"
            r"experience|work experience|professional experience|employment(?: history)?|internships?|"
            r"projects?|personal projects?|key projects?|academic projects?|skills|technical skills|"
            r"core competencies|technologies|certifications?|licenses?|awards?|achievements?|publications?|languages|references)\s*[:\-]?\s*$",
            re.IGNORECASE,
        )

        def collect_section(start_pattern: str, max_lines: int = 20) -> List[str]:
            collected: List[str] = []
            capturing = False
            start_re = re.compile(start_pattern, re.IGNORECASE)
            for ln in lines:
                if not capturing:
                    if start_re.search(ln):
                        capturing = True
                        # If heading has inline content after colon, keep it
                        if ":" in ln:
                            after = ln.split(":", 1)[1].strip()
                            if after:
                                collected.append(after)
                        continue
                else:
                    if section_stop_re.match(ln):
                        break
                    collected.append(ln)
                    if len(collected) >= max_lines:
                        break
            return collected

        # 4b. Professional Summary
        summary_lines = collect_section(
            r"^(?:professional summary|summary|career objective|objective|profile|about me)\b",
            max_lines=6,
        )
        summary = " ".join(summary_lines).strip()[:600] if summary_lines else None
        if not summary:
            # Fallback: first descriptive sentence-like line after header
            for ln in lines[1:10]:
                if len(ln) >= 60 and "@" not in ln and not section_stop_re.match(ln):
                    summary = ln[:400]
                    break

        # 5. Extract Education Items
        education_items = []
        for line in lines:
            for deg_pattern in DEGREE_PATTERNS:
                if re.search(deg_pattern, line, re.IGNORECASE):
                    year_match = re.search(r"\b(20\d{2}|19\d{2})\b", line)
                    education_items.append({
                        "degree": line[:120],
                        "year": year_match.group(1) if year_match else None,
                        "raw_line": line
                    })
                    break
        seen_degrees = set()
        dedup_education = []
        for item in education_items:
            key = item["degree"].lower()
            if key not in seen_degrees:
                seen_degrees.add(key)
                dedup_education.append(item)

        # 5b. Extract Work Experience & Internship Entries
        def parse_experience_entries(exp_lines: List[str]) -> List[Dict[str, Any]]:
            entries: List[Dict[str, Any]] = []
            current: Optional[Dict[str, Any]] = None
            date_re = re.compile(
                r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4})\s*[\-–—to]+\s*"
                r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|Present|Current)\b",
                re.IGNORECASE,
            )
            for ln in exp_lines:
                is_bullet = bool(re.match(r"^[•\-\*▪◦]\s*", ln))
                dm = date_re.search(ln)
                if not is_bullet and (dm or len(ln) <= 95):
                    if current and (dm or len(current["details"]) >= 1 or not current["title"]):
                        entries.append(current)
                        current = None
                    if not current:
                        current = {
                            "title": ln[:120],
                            "duration": f"{dm.group(1)} – {dm.group(2)}" if dm else None,
                            "details": [],
                        }
                        continue
                clean_ln = re.sub(r"^[•\-\*▪◦]\s*", "", ln).strip()
                if clean_ln:
                    if not current:
                        current = {"title": clean_ln[:90], "duration": None, "details": []}
                    elif len(current["details"]) < 4:
                        current["details"].append(clean_ln[:220])
            if current:
                entries.append(current)
            return entries[:6]

        raw_exp_lines = collect_section(
            r"^(?:work experience|professional experience|experience|employment(?: history)?)\b",
            max_lines=30,
        )
        raw_intern_lines = collect_section(r"^(?:internships?|internship experience)\b", max_lines=20)
        work_experience = parse_experience_entries(raw_exp_lines)
        internships = parse_experience_entries(raw_intern_lines)

        # Split any internship-labeled entries found inside general experience
        if not internships and work_experience:
            remaining_work = []
            for entry in work_experience:
                if "intern" in (entry.get("title") or "").lower():
                    internships.append(entry)
                else:
                    remaining_work.append(entry)
            if internships:
                work_experience = remaining_work

        # 6. Estimate Years of Experience
        experience_years = 0.0
        exp_match = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:experience|work|professional)", text, re.IGNORECASE)
        if exp_match:
            try:
                experience_years = float(exp_match.group(1))
            except Exception:
                pass

        if experience_years == 0.0:
            year_matches = [int(y) for y in re.findall(r"\b(20\d{2}|19\d{2})\b", text)]
            if year_matches:
                current_year = datetime.now().year
                valid_years = [y for y in year_matches if 1980 <= y <= current_year]
                if valid_years:
                    min_year = min(valid_years)
                    estimated = current_year - min_year
                    experience_years = min(15.0, max(1.0, float(estimated)))

        # 7. Extract Certifications
        certifications = []
        for cert in CERTIFICATION_KEYWORDS:
            if re.search(r"(?<!\w)" + re.escape(cert.lower()) + r"(?!\w)", text_lower):
                certifications.append(cert)

        # 8. Extract Projects
        projects = []
        in_project_section = False
        current_project = None
        for line in lines:
            if re.search(r"^(?:projects|personal projects|key projects|academic projects)\b", line, re.IGNORECASE):
                in_project_section = True
                continue
            if in_project_section and section_stop_re.match(line):
                in_project_section = False
                break
            if in_project_section and len(line) > 5:
                is_bullet = bool(re.match(r"^[•\-\*▪◦]\s*", line))
                clean_line = re.sub(r"^[•\-\*▪◦]\s*", "", line).strip()
                if not current_project or (not is_bullet and len(current_project["description"]) > 120):
                    current_project = {"title": clean_line[:90], "description": clean_line, "technologies": []}
                    for s in all_unique_skills:
                        if re.search(r"(?<!\w)" + re.escape(s.lower()) + r"(?!\w)", clean_line.lower()):
                            current_project["technologies"].append(s)
                    projects.append(current_project)
                else:
                    current_project["description"] += " " + clean_line
                    for s in all_unique_skills:
                        if s not in current_project["technologies"] and re.search(
                            r"(?<!\w)" + re.escape(s.lower()) + r"(?!\w)", clean_line.lower()
                        ):
                            current_project["technologies"].append(s)

        # 9. Extract Quantifiable Achievements (bullets with % or $)
        achievements = []
        for line in lines:
            if ("%" in line or "$" in line or "reduced" in line.lower() or "increased" in line.lower() or "scaled" in line.lower()) and len(line) > 25:
                achievements.append(line[:160])
                if len(achievements) >= 5:
                    break

        # 10. Role / Career Domain Classification
        role_scores = {}
        for role, signals in ROLE_SIGNALS.items():
            matches = sum(1 for s in signals if re.search(r"(?<!\w)" + re.escape(s.lower()) + r"(?!\w)", text_lower))
            role_scores[role] = matches
        detected_role = max(role_scores, key=role_scores.get) if any(role_scores.values()) else "Full Stack Engineer"
        scoring_domain = (
            target_role.strip()
            if target_role and target_role.strip() in ROLE_SIGNALS
            else detected_role
        )

        # 11. Deterministic 7-Category, 100-Point ATS Resume Scoring Engine
        deductions: List[str] = []
        recommendations: List[str] = []
        missing_sections: List[str] = []

        # (1) Contact Information – 10 points (Name: 4, Email: 3, Phone: 3)
        c_pts = 0
        c_reasons = []
        if candidate_name:
            c_pts += 4
        else:
            c_reasons.append("Candidate name not clearly detected at top (-4)")
            deductions.append("Contact (-4 pts): Candidate name was not clearly detected in the header.")
            recommendations.append("Place your full name clearly on the first line at the top of the resume.")
        if email:
            c_pts += 3
        else:
            c_reasons.append("Email missing (-3)")
            deductions.append("Contact (-3 pts): Email address not found.")
            recommendations.append("Add a professional email address in your contact header.")
        if phone:
            c_pts += 3
        else:
            c_reasons.append("Phone missing (-3)")
            deductions.append("Contact (-3 pts): Phone number not found.")
            recommendations.append("Include a reachable phone number with country/area code.")
        contact_reason = "All contact details detected (name, email, phone)." if not c_reasons else "; ".join(c_reasons)

        # (2) Education – 15 points (Degree: 8, Institution: 4, Academic info/year/GPA: 3)
        e_pts = 0
        e_reasons = []
        has_edu_heading = bool(re.search(r"\b(education|academic|qualifications)\b", text_lower))
        has_institution = bool(re.search(
            r"\b(university|college|institute|school|iit|nit|iiit|bits|academy|polytechnic)\b",
            text_lower,
        ))
        has_academic_meta = bool(
            re.search(r"\b(20\d{2}|19\d{2})\b", text_lower)
            and (
                any(item.get("year") for item in dedup_education)
                or re.search(r"\b(gpa|cgpa|percentage|grade|honors|coursework)\b", text_lower)
            )
        )
        if dedup_education:
            e_pts += 8
        else:
            e_reasons.append("No degree detected (-8)")
            deductions.append("Education (-8 pts): No recognized degree credential found.")
            recommendations.append("Include your degree (e.g., B.Tech, B.S., M.S.) under an Education heading.")
            if not has_edu_heading:
                missing_sections.append("Education")
        if has_institution:
            e_pts += 4
        else:
            e_reasons.append("Institution missing (-4)")
            deductions.append("Education (-4 pts): University/college institution name not detected.")
            recommendations.append("List the full name of your university, college, or institute.")
        if has_academic_meta:
            e_pts += 3
        else:
            e_reasons.append("Graduation year/GPA missing (-3)")
            deductions.append("Education (-3 pts): Graduation year or academic details (GPA/CGPA/coursework) not found.")
            recommendations.append("Add your graduation year and optional GPA/CGPA or relevant coursework.")
        edu_reason = "Degree, institution, and academic timeline detected." if not e_reasons else "; ".join(e_reasons)

        # (3) Technical Skills – 20 points (Languages: 6, Frameworks/Tools: 10, Depth: 4)
        s_pts = 0
        s_reasons = []
        if found_languages:
            s_pts += 6
        else:
            s_reasons.append("No programming languages (-6)")
            deductions.append("Technical Skills (-6 pts): No programming languages detected.")
            recommendations.append("List core programming languages (e.g., Python, JavaScript, TypeScript, Java, SQL).")
        if found_frameworks:
            s_pts += 10 if len(found_frameworks) >= 3 else 6
            if len(found_frameworks) < 3:
                s_reasons.append("Fewer than 3 frameworks/tools (-4)")
                deductions.append("Technical Skills (-4 pts): Fewer than 3 frameworks or tools detected.")
                recommendations.append("Add frameworks, databases, and cloud/DevOps tools you actively use.")
        else:
            s_reasons.append("No frameworks/tools (-10)")
            deductions.append("Technical Skills (-10 pts): No frameworks, databases, or tools detected.")
            recommendations.append("Create a categorized Skills section with frameworks, databases, and tools.")
        skill_count = len(all_unique_skills)
        if skill_count >= 8:
            s_pts += 4
        elif skill_count >= 4:
            s_pts += 2
            s_reasons.append("Skill breadth below 8 (-2)")
            deductions.append(f"Technical Skills (-2 pts): Only {skill_count} unique technical skills found (target 8+).")
        else:
            s_reasons.append("Low skill count (-4)")
            deductions.append(f"Technical Skills (-4 pts): Only {skill_count} unique technical skills found.")
            if not re.search(r"\b(skills|technical proficiencies|technologies)\b", text_lower):
                missing_sections.append("Skills")
        skills_reason = f"{skill_count} technical skills matched across languages, frameworks, and tools." if not s_reasons else "; ".join(s_reasons)

        # (4) Work Experience – 20 points (Entries: 8, Details/Responsibilities: 6, Achievements: 6)
        w_pts = 0
        w_reasons = []
        all_exp = work_experience + internships
        has_exp_heading = bool(re.search(r"\b(experience|employment|work history|internships?)\b", text_lower))
        if all_exp:
            w_pts += 8
        elif has_exp_heading:
            w_pts += 4
            w_reasons.append("Experience section lacks structured roles (-4)")
            deductions.append("Work Experience (-4 pts): Section found, but role titles/dates were hard to parse.")
            recommendations.append("Format each role with Title – Company (Month Year – Month Year).")
        else:
            w_reasons.append("No work or internship experience (-8)")
            deductions.append("Work Experience (-8 pts): No work or internship experience section detected.")
            recommendations.append("Add a Work Experience or Internships section detailing your hands-on roles.")
            missing_sections.append("Work Experience")

        has_details = any(len(e.get("details") or []) >= 1 for e in all_exp)
        if has_details:
            w_pts += 6
        else:
            w_reasons.append("Missing responsibility bullets (-6)")
            deductions.append("Work Experience (-6 pts): Bullet points describing responsibilities were not detected.")
            recommendations.append("Add 2–4 concise bullet points describing responsibilities for each role.")

        if achievements:
            w_pts += 6
        else:
            w_reasons.append("No quantifiable achievements (-6)")
            deductions.append("Work Experience (-6 pts): No quantifiable impact metrics (%, $, reduced/increased/scaled) found.")
            recommendations.append("Quantify impact with numbers (e.g., 'Reduced API latency by 35%').")
        exp_reason = "Work/internship roles, responsibilities, and measurable impact detected." if not w_reasons else "; ".join(w_reasons)

        # (5) Projects – 15 points (Presence: 6, Descriptions: 5, Technologies/contributions: 4)
        p_pts = 0
        p_reasons = []
        if projects:
            p_pts += 6
            has_proj_desc = any(len((pr.get("description") or "").strip()) >= 30 for pr in projects)
            has_proj_tech = any(len(pr.get("technologies") or []) >= 1 for pr in projects)
            if has_proj_desc:
                p_pts += 5
            else:
                p_reasons.append("Project descriptions too brief (-5)")
                deductions.append("Projects (-5 pts): Project descriptions are missing or too short.")
                recommendations.append("Describe what you built and your technical contribution in each project.")
            if has_proj_tech:
                p_pts += 4
            else:
                p_reasons.append("Technologies not listed in projects (-4)")
                deductions.append("Projects (-4 pts): No technical stack keywords detected within project entries.")
                recommendations.append("Explicitly name the technologies used in each project (e.g., React, FastAPI, PostgreSQL).")
        else:
            p_reasons.append("No projects section found (-15)")
            deductions.append("Projects (-15 pts): No Projects section detected.")
            recommendations.append("Add a Projects section highlighting 2–3 technical projects with tech stacks.")
            missing_sections.append("Projects")
        proj_reason = f"{len(projects)} project(s) with descriptions and tech stacks detected." if not p_reasons else "; ".join(p_reasons)

        # (6) Resume Structure – 10 points (Headings: 4, Formatting/length: 4, Summary: 2)
        st_pts = 0
        st_reasons = []
        has_skills_heading = bool(re.search(r"\b(skills|technical proficiencies|technologies|core competencies)\b", text_lower))
        has_proj_heading = bool(re.search(r"\b(projects|portfolio)\b", text_lower))
        heading_score = sum([has_exp_heading, has_edu_heading, has_skills_heading, has_proj_heading])
        st_pts += heading_score
        if heading_score < 4:
            st_reasons.append(f"{4 - heading_score} standard heading(s) missing (-{4 - heading_score})")
            deductions.append(f"Structure (-{4 - heading_score} pts): Missing standard section heading(s) (Experience, Education, Skills, Projects).")

        if 200 <= word_count <= 1500:
            st_pts += 4
        elif 100 <= word_count < 200 or 1500 < word_count <= 2200:
            st_pts += 2
            st_reasons.append(f"Word count ({word_count}) outside ideal 200–1500 range (-2)")
            deductions.append(f"Structure (-2 pts): Document length ({word_count} words) is outside the ideal 200–1,500 word range.")
            recommendations.append("Aim for 250–1,200 words for concise, scannable ATS readability.")
        else:
            st_reasons.append(f"Word count ({word_count}) too short/long (-4)")
            deductions.append(f"Structure (-4 pts): Document length ({word_count} words) severely impacts readability.")

        if summary:
            st_pts += 2
        else:
            st_reasons.append("No summary/objective (-2)")
            deductions.append("Structure (-2 pts): Professional summary/objective section not found.")
            missing_sections.append("Professional Summary")
            recommendations.append("Add a 2–3 line Professional Summary highlighting your core strengths and target role.")
        struct_reason = "Clear headings, balanced length, and professional summary detected." if not st_reasons else "; ".join(st_reasons)

        # (7) Keywords and Relevance – 10 points (against selected/detected career domain)
        domain_signals = ROLE_SIGNALS.get(scoring_domain, ROLE_SIGNALS["Full Stack Engineer"])
        matched_domain_kw = [
            kw for kw in domain_signals
            if re.search(r"(?<!\w)" + re.escape(kw.lower()) + r"(?!\w)", text_lower)
        ]
        missing_keywords = [kw for kw in domain_signals if kw not in matched_domain_kw]
        kw_ratio = len(matched_domain_kw) / max(1, len(domain_signals))
        k_pts = round(min(10.0, kw_ratio * 10.0), 1)
        if missing_keywords:
            deductions.append(
                f"Keywords (-{round(10.0 - k_pts, 1)} pts): Missing {len(missing_keywords)} key '{scoring_domain}' keyword(s): {', '.join(missing_keywords[:5])}."
            )
            recommendations.append(
                f"If accurate to your experience, incorporate relevant '{scoring_domain}' keywords: {', '.join(missing_keywords[:4])}."
            )
        kw_reason = f"Matched {len(matched_domain_kw)}/{len(domain_signals)} keywords for {scoring_domain}."

        if not certifications:
            missing_sections.append("Certifications (Optional)")

        def _cat_status(score: float, max_score: float) -> str:
            pct = (score / max_score) * 100 if max_score else 0
            if pct >= 85:
                return "strong"
            if pct >= 60:
                return "good"
            if pct > 0:
                return "needs_work"
            return "missing"

        categories = [
            {"key": "contact", "label": "Contact Information", "score": c_pts, "max_score": 10, "percentage": round(c_pts / 10 * 100), "status": _cat_status(c_pts, 10), "reason": contact_reason},
            {"key": "education", "label": "Education", "score": e_pts, "max_score": 15, "percentage": round(e_pts / 15 * 100), "status": _cat_status(e_pts, 15), "reason": edu_reason},
            {"key": "technical_skills", "label": "Technical Skills", "score": s_pts, "max_score": 20, "percentage": round(s_pts / 20 * 100), "status": _cat_status(s_pts, 20), "reason": skills_reason},
            {"key": "work_experience", "label": "Work Experience", "score": w_pts, "max_score": 20, "percentage": round(w_pts / 20 * 100), "status": _cat_status(w_pts, 20), "reason": exp_reason},
            {"key": "projects", "label": "Projects", "score": p_pts, "max_score": 15, "percentage": round(p_pts / 15 * 100), "status": _cat_status(p_pts, 15), "reason": proj_reason},
            {"key": "structure", "label": "Resume Structure", "score": st_pts, "max_score": 10, "percentage": round(st_pts / 10 * 100), "status": _cat_status(st_pts, 10), "reason": struct_reason},
            {"key": "keywords", "label": "Keywords & Relevance", "score": k_pts, "max_score": 10, "percentage": round(k_pts / 10 * 100), "status": _cat_status(k_pts, 10), "reason": kw_reason},
        ]

        final_ats_score = round(min(100.0, sum(cat["score"] for cat in categories)), 1)

        ats_breakdown = {
            "total_score": final_ats_score,
            "max_score": 100,
            "domain": scoring_domain,
            "categories": categories,
            "matched_keywords": matched_domain_kw,
            "missing_keywords": missing_keywords,
            "missing_sections": missing_sections,
            "deductions": deductions,
            "recommendations": recommendations[:8],
            "disclaimer": "Internal resume quality and readability score — not a guarantee of how an external ATS will rank this resume.",
        }

        # Compute skill intelligence insights
        project_skills_set = set()
        for pr in projects:
            for t in pr.get("technologies", []):
                project_skills_set.add(t)
        project_skills = sorted(list(project_skills_set))

        # Rank strongest technical skills by mention count + project/experience presence
        skill_strength = {}
        exp_blob = " ".join(
            (e.get("title", "") + " " + " ".join(e.get("details", [])))
            for e in (work_experience + internships)
        ).lower()
        for sk in all_unique_skills:
            pat = r"(?<!\w)" + re.escape(sk.lower()) + r"(?!\w)"
            freq = len(re.findall(pat, text_lower))
            bonus = 2 if sk in project_skills_set else 0
            bonus += 2 if re.search(pat, exp_blob) else 0
            skill_strength[sk] = freq + bonus
        strongest_skills = [
            k for k, _ in sorted(skill_strength.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
        ]

        # Evidence-based experience level
        if experience_years >= 6:
            experience_level = f"Senior ({experience_years:.0f}+ yrs)"
        elif experience_years >= 3:
            experience_level = f"Mid-Level ({experience_years:.0f} yrs)"
        elif experience_years >= 1:
            experience_level = f"Junior ({experience_years:.0f} yr{'s' if experience_years >= 2 else ''})"
        elif internships:
            experience_level = "Fresher / Internship Experience"
        else:
            experience_level = "Entry Level / Fresher"

        return {
            "skills": {
                "programming_languages": found_languages,
                "frontend_technologies": found_frontend,
                "backend_technologies": found_backend,
                "databases": found_databases,
                "ai_ml": found_ai_ml,
                "tools_and_platforms": found_tools_platforms,
                "technical_skills": found_tech_skills,
                "frameworks_and_tools": found_frameworks,
                "soft_skills": found_soft_skills,
                "all_skills": all_unique_skills,
                "primary_domain": scoring_domain,
                "strongest_skills": strongest_skills,
                "experience_level": experience_level,
                "project_skills": project_skills,
                "skills_to_improve": missing_keywords,
            },
            "candidate_name": candidate_name,
            "email": email,
            "phone": phone,
            "summary": summary,
            "work_experience": work_experience,
            "internships": internships,
            "experience_years": round(experience_years, 1),
            "education": dedup_education,
            "projects": projects[:6],
            "certifications": certifications,
            "achievements": achievements,
            "ats_score": final_ats_score,
            "ats_breakdown": ats_breakdown,
            "detected_role": scoring_domain,
            "word_count": word_count,
            "page_count": page_count,
            "raw_text_preview": text[:500] + ("..." if len(text) > 500 else ""),
        }

