import re
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import nlp, providers
from ..config import settings
from ..deps import get_db, require_roles
from ..models import Resume, User

router = APIRouter(prefix="/api/resumes", tags=["resumes"])
NOT_MENTIONED = nlp.NOT_MENTIONED


class EducationOut(BaseModel):
    degree: str = NOT_MENTIONED
    institution: str = NOT_MENTIONED
    specialization: str = NOT_MENTIONED
    academic_performance: str = NOT_MENTIONED
    graduation_year: str = NOT_MENTIONED


class ExperienceOut(BaseModel):
    company: str = NOT_MENTIONED
    designation: str = NOT_MENTIONED
    duration: str = NOT_MENTIONED
    responsibilities: list[str] = Field(default_factory=list)
    contributions: list[str] = Field(default_factory=list)


class ProjectOut(BaseModel):
    name: str
    objective: str = NOT_MENTIONED
    technologies: list[str] = Field(default_factory=list)
    implementation_details: str = NOT_MENTIONED
    outcomes: str = NOT_MENTIONED


class CertOut(BaseModel):
    name: str
    issuer: str = NOT_MENTIONED


class FactsExtractionOut(BaseModel):
    education_details: list[EducationOut] = Field(default_factory=list)
    work_experience: list[ExperienceOut] = Field(default_factory=list)
    projects: list[ProjectOut] = Field(default_factory=list)
    certifications: list[CertOut] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class InsightsOut(BaseModel):
    professional_summary: str = ""
    core_strengths: list[str] = Field(default_factory=list)
    interview_focus_areas: list[str] = Field(default_factory=list)


FACTS_PROMPT = """Extract ONLY explicitly stated facts from this resume into JSON.
Rules:
- Never invent companies, schools, dates, GPAs, projects, or achievements.
- If a field is absent, use "Not mentioned in resume.".
- JSON schema:
{"education_details":[{"degree":"","institution":"","specialization":"","academic_performance":"","graduation_year":""}],"work_experience":[{"company":"","designation":"","duration":"","responsibilities":[],"contributions":[]}],"projects":[{"name":"","objective":"","technologies":[],"implementation_details":"","outcomes":""}],"certifications":[{"name":"","issuer":""}],"achievements":[]}

Resume:
"""

INSIGHTS_PROMPT = """Using ONLY these verified resume facts, generate a JSON object with:
1. "professional_summary": 100-150 word factual overview of background, expertise, experience, and achievements.
2. "core_strengths": 3-6 concise strengths backed by evidence in the facts.
3. "interview_focus_areas": 4-7 specific technical/domain topics or project deep-dives to ask in an interview.
Verified facts JSON:
"""


def _grounded(value: str, low_text: str) -> bool:
    """Verify at least one meaningful token (>=3 chars) of an LLM-extracted entity exists in raw resume text."""
    if not value or value == NOT_MENTIONED:
        return False
    tokens = [t for t in re.findall(r"[a-z0-9+#.]{3,}", value.lower()) if t not in {"the", "and", "for", "with", "from", "into"}]
    if not tokens:
        return value.lower() in low_text
    hits = sum(1 for t in tokens if t in low_text)
    return hits >= max(1, len(tokens) // 2)


def _filter_grounded_facts(facts: FactsExtractionOut, raw_text: str) -> FactsExtractionOut:
    low = raw_text.lower()
    edu = [
        e for e in facts.education_details
        if (_grounded(e.degree, low) and nlp._find_degree(e.degree)) or _grounded(e.institution, low)
    ]
    exp = [
        w for w in facts.work_experience
        if _grounded(w.company, low) or _grounded(w.designation, low)
    ]
    proj = [p for p in facts.projects if _grounded(p.name, low)]
    certs = [c for c in facts.certifications if _grounded(c.name, low)]
    ach = [a for a in facts.achievements if _grounded(a, low)]
    return FactsExtractionOut(
        education_details=edu,
        work_experience=exp,
        projects=proj,
        certifications=certs,
        achievements=ach,
    )


def _compact_facts_for_insights(parsed: dict) -> str:
    import json
    summary_facts = {
        "skills": parsed.get("skills", [])[:20],
        "domain_skills": parsed.get("domain_skills", [])[:12],
        "experience_years": parsed.get("experience", {}),
        "education_details": parsed.get("education_details", [])[:4],
        "work_experience": [
            {
                "company": w.get("company"),
                "designation": w.get("designation"),
                "duration": w.get("duration"),
                "contributions": w.get("contributions", [])[:3],
            }
            for w in parsed.get("work_experience", [])[:4]
        ],
        "projects": [
            {"name": p.get("name"), "technologies": p.get("technologies", [])[:6], "outcomes": p.get("outcomes")}
            for p in parsed.get("projects", [])[:4]
        ],
        "certifications": parsed.get("certifications", [])[:5],
        "achievements": parsed.get("achievements", [])[:5],
    }
    return json.dumps(summary_facts, ensure_ascii=False)[:3500]


def out(r: Resume):
    return {"id": r.id, "filename": r.filename, "parsed": r.parsed, "created_at": r.created_at}


@router.post("", status_code=201)
async def upload(file: UploadFile = File(...), u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File too large")
    if not data.startswith(b"%PDF"):
        raise HTTPException(415, "Only PDF resumes are supported")
    try:
        text, links, layout = nlp.extract_pdf_content(data)
    except Exception:
        raise HTTPException(422, "Could not read PDF")
    if len(text.strip()) < 30:
        ocr_text = nlp.ocr_pdf_bytes(data)
        if len(ocr_text.strip()) >= 30:
            text = ocr_text
            layout = "scanned-ocr"
        else:
            raise HTTPException(422, "No extractable text (OCR found insufficient text or Tesseract is unavailable)")

    parsed = nlp.parse_resume(text, links=links, layout=layout)
    llm = providers.get_llm()
    facts_source = "rule-based"
    insights_source = "rule-based"

    if llm.available():
        # Stage 1: Grounded structured fact refinement
        raw_facts = llm.generate(
            f"{FACTS_PROMPT}{text[:4500]}",
            "You are a strict, factual resume parser. Output valid JSON only.",
            json_mode=True,
            num_predict=450,
        )
        facts_json = providers.extract_json(raw_facts)
        if isinstance(facts_json, dict):
            try:
                validated = _filter_grounded_facts(FactsExtractionOut.model_validate(facts_json), text)
                if validated.education_details:
                    parsed["education_details"] = [e.model_dump() for e in validated.education_details]
                if validated.work_experience:
                    parsed["work_experience"] = [w.model_dump() for w in validated.work_experience]
                if validated.projects:
                    parsed["projects"] = [p.model_dump() for p in validated.projects]
                if validated.certifications:
                    parsed["certifications"] = [c.model_dump() for c in validated.certifications]
                if validated.achievements:
                    parsed["achievements"] = validated.achievements
                if any([validated.education_details, validated.work_experience, validated.projects, validated.certifications, validated.achievements]):
                    facts_source = "hybrid_llm"
            except ValidationError:
                pass

        # Stage 2: AI synthesis from verified facts
        raw_insights = llm.generate(
            f"{INSIGHTS_PROMPT}{_compact_facts_for_insights(parsed)}",
            "You are a technical career analyst. Output valid JSON only.",
            json_mode=True,
            num_predict=350,
        )
        insights_json = providers.extract_json(raw_insights)
        if isinstance(insights_json, dict):
            try:
                ins = InsightsOut.model_validate(insights_json)
                if len(ins.professional_summary.strip().split()) >= 25:
                    parsed["professional_summary"] = ins.professional_summary.strip()
                    parsed["summary"] = ins.professional_summary.strip()
                    insights_source = "llm"
                if ins.core_strengths:
                    parsed["core_strengths"] = [s.strip() for s in ins.core_strengths if s.strip()][:6]
                if ins.interview_focus_areas:
                    parsed["interview_focus_areas"] = [f.strip() for f in ins.interview_focus_areas if f.strip()][:8]
            except ValidationError:
                pass

    if not parsed.get("professional_summary"):
        fallback_summary = nlp.basic_summary(parsed)
        parsed["professional_summary"] = fallback_summary
        parsed["summary"] = fallback_summary

    parsed["facts_source"] = facts_source
    parsed["insights_source"] = insights_source
    parsed["summary_source"] = insights_source

    r = Resume(user_id=u.id, filename=(file.filename or "resume.pdf")[:255], text=text, parsed=parsed)
    db.add(r)
    db.commit()
    if settings.storage_backend == "supabase":
        try:
            from ..storage import get_media_storage
            get_media_storage().save_resume_file(r.id, r.filename, raw)
        except Exception:
            pass
    return out(r)


@router.get("")
def list_resumes(u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    return [out(r) for r in db.scalars(select(Resume).where(Resume.user_id == u.id).order_by(Resume.id.desc()))]


@router.delete("/{rid}", status_code=204)
def delete(rid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    r = db.get(Resume, rid)
    if not r or r.user_id != u.id:
        raise HTTPException(404, "Not found")
    db.delete(r)
    db.commit()
