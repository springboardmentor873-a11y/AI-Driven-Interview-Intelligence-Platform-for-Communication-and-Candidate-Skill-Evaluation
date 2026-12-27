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
    "SQL", "HTML5", "HTML", "CSS3", "CSS", "Sass", "SCSS", "Lua", "Perl", "Haskell"
]

FRAMEWORKS_AND_TOOLS = [
    # Frontend
    "React", "React Native", "Next.js", "Vue.js", "Vue", "Angular", "Svelte",
    "Tailwind CSS", "Tailwind", "Bootstrap", "Redux", "Zustand", "Webpack", "Vite",
    # Backend
    "Node.js", "Express.js", "Express", "FastAPI", "Flask", "Django", "Spring Boot",
    "Spring", "ASP.NET", ".NET", "Ruby on Rails", "NestJS", "Fastify", "GraphQL", "gRPC", "REST APIs", "RESTful APIs",
    # Databases & Caching
    "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Cassandra", "DynamoDB",
    "Elasticsearch", "Firebase", "Supabase", "Prisma", "SQLAlchemy", "Mongoose",
    # Cloud & DevOps
    "AWS", "Amazon Web Services", "Azure", "Google Cloud", "GCP", "Docker", "Kubernetes",
    "Terraform", "CI/CD", "GitHub Actions", "GitLab CI", "Jenkins", "Ansible", "Nginx",
    "Linux", "Serverless", "Microservices", "Kafka", "RabbitMQ", "Git", "GitHub", "GitLab"
]

TECHNICAL_SKILLS = [
    "Distributed Systems", "System Design", "Object-Oriented Programming", "OOP",
    "Data Structures", "Algorithms", "Machine Learning", "Deep Learning", "NLP",
    "Computer Vision", "TensorFlow", "PyTorch", "Scikit-Learn", "Pandas", "NumPy",
    "Unit Testing", "Integration Testing", "TDD", "Agile", "Scrum", "CI/CD Pipeline",
    "Database Optimization", "Performance Tuning", "Network Protocols", "Cybersecurity",
    "Authentication", "OAuth2", "JWT", "WebSockets", "Cloud Architecture"
]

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
                    t = page.extract_text() or ""
                    page_texts.append(t)
                extracted_text = "\n\n".join(page_texts)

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
    def extract_skills_and_entities(text: str) -> Dict[str, Any]:
        """
        AI entity and skill extraction engine.
        Parses text for programming languages, frameworks, soft skills,
        education credentials, estimated experience, projects, and calculates an ATS score.
        """
        text_lower = text.lower()
        words = re.findall(r"\b\w+\b", text)
        word_count = len(words)

        # 1. Match Programming Languages
        found_languages = []
        for lang in PROGRAMMING_LANGUAGES:
            pattern = r"(?<!\w)" + re.escape(lang.lower()) + r"(?!\w)"
            if re.search(pattern, text_lower):
                found_languages.append(lang)

        # 2. Match Frameworks and Tools
        found_frameworks = []
        for tool in FRAMEWORKS_AND_TOOLS:
            pattern = r"(?<!\w)" + re.escape(tool.lower()) + r"(?!\w)"
            if re.search(pattern, text_lower):
                found_frameworks.append(tool)

        # 3. Match Technical Concepts
        found_tech_skills = []
        for skill in TECHNICAL_SKILLS:
            pattern = r"(?<!\w)" + re.escape(skill.lower()) + r"(?!\w)"
            if re.search(pattern, text_lower):
                found_tech_skills.append(skill)

        # 4. Match Soft Skills
        found_soft_skills = []
        for soft in SOFT_SKILLS:
            pattern = r"(?<!\w)" + re.escape(soft.lower()) + r"(?!\w)"
            if re.search(pattern, text_lower):
                found_soft_skills.append(soft)

        all_unique_skills = sorted(list(set(found_languages + found_frameworks + found_tech_skills)))

        # 5. Extract Education Items
        education_items = []
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        for line in lines:
            for deg_pattern in DEGREE_PATTERNS:
                if re.search(deg_pattern, line, re.IGNORECASE):
                    # Check for year in the same or nearby text
                    year_match = re.search(r"\b(20\d{2}|19\d{2})\b", line)
                    education_items.append({
                        "degree": line[:100],
                        "year": year_match.group(1) if year_match else None,
                        "raw_line": line
                    })
                    break
        # Deduplicate
        seen_degrees = set()
        dedup_education = []
        for item in education_items:
            key = item["degree"].lower()
            if key not in seen_degrees:
                seen_degrees.add(key)
                dedup_education.append(item)

        # 6. Estimate Years of Experience
        experience_years = 0.0
        # Look for explicit mention e.g. "5+ years of experience"
        exp_match = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:experience|work|professional)", text, re.IGNORECASE)
        if exp_match:
            try:
                experience_years = float(exp_match.group(1))
            except:
                pass

        if experience_years == 0.0:
            # Fallback: scan for date ranges like 2019 - 2024 or 2020 - Present
            year_matches = [int(y) for y in re.findall(r"\b(20\d{2}|19\d{2})\b", text)]
            if year_matches:
                current_year = datetime.now().year
                valid_years = [y for y in year_matches if 1980 <= y <= current_year]
                if valid_years:
                    min_year = min(valid_years)
                    # Heuristic: career start up to current
                    estimated = current_year - min_year
                    # Clamp reasonable estimate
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
            if in_project_section and re.search(r"^(?:education|experience|skills|certifications|awards)\b", line, re.IGNORECASE):
                in_project_section = False
                break
            if in_project_section and len(line) > 5:
                if not current_project or len(current_project["description"]) > 150:
                    current_project = {"title": line[:80], "description": line, "technologies": []}
                    # detect tech in line
                    for s in all_unique_skills[:10]:
                        if s.lower() in line.lower():
                            current_project["technologies"].append(s)
                    projects.append(current_project)
                else:
                    current_project["description"] += " " + line

        # 9. Extract Quantifiable Achievements (bullets with % or $)
        achievements = []
        for line in lines:
            if ("%" in line or "$" in line or "reduced" in line.lower() or "increased" in line.lower() or "scaled" in line.lower()) and len(line) > 25:
                achievements.append(line[:160])
                if len(achievements) >= 5:
                    break

        # 10. Role Classification
        role_scores = {}
        for role, signals in ROLE_SIGNALS.items():
            matches = sum(1 for s in signals if s.lower() in text_lower)
            role_scores[role] = matches
        detected_role = max(role_scores, key=role_scores.get) if any(role_scores.values()) else "Full Stack Engineer"

        # 11. ATS Readability & Compliance Score (0 - 100)
        ats_score = 40.0  # Base
        # Check standard sections
        has_exp = bool(re.search(r"\b(experience|employment|work history)\b", text_lower))
        has_edu = bool(re.search(r"\b(education|academic|qualifications)\b", text_lower))
        has_skills = bool(re.search(r"\b(skills|technical proficiencies|technologies)\b", text_lower))
        has_proj = bool(re.search(r"\b(projects|portfolio)\b", text_lower))
        section_points = sum([has_exp, has_edu, has_skills, has_proj]) * 5  # up to 20 pts
        ats_score += section_points

        # Contact info check
        has_email = bool(re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text))
        has_phone = bool(re.search(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", text))
        has_links = bool(re.search(r"(?:linkedin\.com|github\.com)", text_lower))
        contact_points = sum([has_email, has_phone, has_links]) * 4  # up to 12 pts
        ats_score += contact_points

        # Skill density check
        skill_count = len(all_unique_skills)
        if skill_count >= 10:
            ats_score += 15
        elif skill_count >= 5:
            ats_score += 10
        else:
            ats_score += 5

        # Achievements & impact check
        if achievements:
            ats_score += 10

        # Word count sweet spot (300 to 1200 words)
        if 250 <= word_count <= 1500:
            ats_score += 5

        final_ats_score = min(98.0, round(ats_score, 1))

        return {
            "skills": {
                "technical_skills": found_tech_skills,
                "programming_languages": found_languages,
                "frameworks_and_tools": found_frameworks,
                "soft_skills": found_soft_skills,
                "all_skills": all_unique_skills,
            },
            "experience_years": round(experience_years, 1),
            "education": dedup_education,
            "projects": projects[:5],
            "certifications": certifications,
            "achievements": achievements,
            "ats_score": final_ats_score,
            "detected_role": detected_role,
            "word_count": word_count,
            "raw_text_preview": text[:500] + ("..." if len(text) > 500 else ""),
        }

