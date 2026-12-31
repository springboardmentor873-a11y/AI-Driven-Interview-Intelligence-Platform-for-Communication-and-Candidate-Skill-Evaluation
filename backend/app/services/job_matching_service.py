import json
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.job import JobPosting
from app.models.resume import Resume
from app.models.profile import CandidateProfile


def _jload(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _experience_level_label(years: float) -> str:
    if years >= 6:
        return f"Senior ({years:g}+ yrs)"
    if years >= 3:
        return f"Mid-Level ({years:g} yrs)"
    if years >= 1:
        return f"Junior ({years:g} yr{'s' if years >= 2 else ''})"
    return "Entry Level / Fresher"


def _extract_candidate_context(db: Session, user_id: str) -> Dict[str, Any]:
    """
    Collects the candidate's ACTUAL skills, experience years, education, and preferred domain
    from their primary uploaded Resume (with CandidateProfile fallback).
    """
    resume = (
        db.query(Resume)
        .filter(Resume.user_id == user_id)
        .order_by(Resume.is_primary.desc(), Resume.uploaded_at.desc())
        .first()
    )
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()

    skills: List[str] = []
    seen = set()

    def _add_skill(sk: str):
        v = str(sk).strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            skills.append(v)

    education_text = ""
    exp_years = 0.0
    preferred_domain = ""

    if resume:
        sk_obj = _jload(resume.extracted_skills, {})
        for s in sk_obj.get("all_skills", []):
            _add_skill(s)
        for s in sk_obj.get("strongest_skills", []):
            _add_skill(s)
        exp_years = float(resume.experience_years or 0.0)
        preferred_domain = resume.detected_role or sk_obj.get("primary_domain") or ""
        edu_items = _jload(resume.education, [])
        if edu_items:
            education_text = " ".join(
                (e.get("degree") or e.get("raw_line") or "") for e in edu_items
            )

    if profile:
        if profile.skills:
            for s in profile.skills.split(","):
                _add_skill(s)
        if exp_years <= 0 and profile.experience_years:
            exp_years = float(profile.experience_years)
        if not education_text and profile.education:
            education_text = profile.education
        if not preferred_domain and profile.headline:
            preferred_domain = profile.headline

    return {
        "resume_id": resume.id if resume else None,
        "skills": skills,
        "experience_years": round(exp_years, 1),
        "experience_level": _experience_level_label(exp_years),
        "education": education_text.strip(),
        "preferred_domain": preferred_domain or "General Software Engineering",
    }


class JobMatchingService:
    """
    Deterministic Job Compatibility Scoring Engine:
      - Skills Match:     50%
      - Experience Match: 25%
      - Education Match:  15%
      - Domain Fit:       10%
    Total = 100%. Never generates random compatibility scores.
    """

    @staticmethod
    def get_candidate_context(db: Session, user_id: str) -> Dict[str, Any]:
        return _extract_candidate_context(db, user_id)

    @classmethod
    def score_job(cls, candidate: Dict[str, Any], job: JobPosting) -> Dict[str, Any]:
        req_skills: List[str] = [str(s).strip() for s in _jload(job.required_skills, []) if str(s).strip()]
        cand_skills_lower = {s.lower() for s in candidate.get("skills", [])}

        # 1. Skills Match (50 pts)
        matching_skills: List[str] = []
        missing_skills: List[str] = []
        for sk in req_skills:
            skl = sk.lower()
            if skl in cand_skills_lower or any(
                re.search(r"(?<!\w)" + re.escape(skl) + r"(?!\w)", cs)
                for cs in cand_skills_lower
            ):
                matching_skills.append(sk)
            else:
                missing_skills.append(sk)

        if req_skills:
            skill_score = round((len(matching_skills) / len(req_skills)) * 50.0, 1)
        else:
            skill_score = 35.0

        # 2. Experience Match (25 pts)
        c_exp = float(candidate.get("experience_years") or 0.0)
        j_min = float(job.experience_min_years or 0.0)
        j_max = float(job.experience_max_years or max(j_min, 5.0))
        if j_min <= c_exp <= j_max:
            exp_score = 25.0
        elif c_exp > j_max:
            exp_score = 22.0
        elif j_min > 0:
            gap = j_min - c_exp
            exp_score = round(max(0.0, 25.0 - gap * 7.0), 1)
        else:
            exp_score = 25.0

        # 3. Education Match (15 pts)
        c_edu = (candidate.get("education") or "").lower()
        j_edu = (job.education_required or "").lower()
        if not j_edu or j_edu in ("any", "none", "not specified"):
            edu_score = 15.0
        elif not c_edu:
            edu_score = 0.0
        else:
            is_bachelors_req = any(k in j_edu for k in ("bachelor", "b.tech", "b.s", "b.e", "degree", "graduate"))
            is_masters_req = any(k in j_edu for k in ("master", "m.tech", "m.s", "mba", "mca"))
            has_masters = any(k in c_edu for k in ("master", "m.tech", "m.s", "mba", "mca", "ph.d", "phd"))
            has_bachelors = has_masters or any(k in c_edu for k in ("bachelor", "b.tech", "b.s", "b.e", "bca", "b.a"))
            if is_masters_req:
                edu_score = 15.0 if has_masters else (8.0 if has_bachelors else 0.0)
            elif is_bachelors_req:
                edu_score = 15.0 if has_bachelors else 5.0
            else:
                edu_score = 12.0 if c_edu else 0.0

        # 4. Domain Fit (10 pts)
        c_dom = (candidate.get("preferred_domain") or "").lower()
        j_dom = f"{job.domain or ''} {job.title or ''}".lower()
        c_words = set(re.findall(r"[a-z]{3,}", c_dom)) - {"engineer", "developer", "senior", "junior", "software", "general"}
        j_words = set(re.findall(r"[a-z]{3,}", j_dom)) - {"engineer", "developer", "senior", "junior", "software"}
        if c_words and j_words and c_words.intersection(j_words):
            domain_score = 10.0
        elif c_dom and job.domain and c_dom == job.domain.lower():
            domain_score = 10.0
        else:
            domain_score = 3.0 if matching_skills else 0.0

        compatibility = round(min(100.0, skill_score + exp_score + edu_score + domain_score), 1)
        return {
            "compatibility_score": compatibility,
            "breakdown": {
                "skills": skill_score,
                "experience": exp_score,
                "education": edu_score,
                "domain": domain_score,
            },
            "matching_skills": matching_skills,
            "missing_skills": missing_skills,
        }
