import os
import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.resume import Resume, UploadStatus, ResumeImprovement
from app.models.profile import CandidateProfile
from app.schemas.resume import (
    ResumeResponse,
    ResumeUpdate,
    ResumeTextExtractResponse,
    ResumeSkillExtractResponse,
    ResumeSkillsUpdateRequest,
    ExtractedSkillsCategory,
)
from app.services.file_service import FileService
from app.services.resume_parser_service import ResumeParserService
from app.services.resume_improvement_service import ResumeImprovementService
from app.core.dependencies import get_current_user, require_candidate, verify_resource_ownership

router = APIRouter(prefix="/resumes", tags=["Resumes & AI Extraction"])


def format_resume_response(resume: Resume) -> ResumeResponse:
    """Helper to deserialize JSON strings into a structured Pydantic response."""
    skills_obj = None
    if resume.extracted_skills:
        try:
            skills_data = json.loads(resume.extracted_skills)
            skills_obj = ExtractedSkillsCategory(**skills_data)
        except Exception:
            pass

    edu_items = []
    if resume.education:
        try:
            edu_items = json.loads(resume.education)
        except Exception:
            pass

    proj_items = []
    if resume.projects:
        try:
            proj_items = json.loads(resume.projects)
        except Exception:
            pass

    cert_items = []
    if resume.certifications:
        try:
            cert_items = json.loads(resume.certifications)
        except Exception:
            pass

    achieve_items = []
    if resume.achievements:
        try:
            achieve_items = json.loads(resume.achievements)
        except Exception:
            pass

    analysis = {}
    if getattr(resume, "analysis_json", None):
        try:
            analysis = json.loads(resume.analysis_json)
        except Exception:
            analysis = {}

    return ResumeResponse(
        id=resume.id,
        user_id=resume.user_id,
        original_filename=resume.original_filename,
        file_type=resume.file_type,
        file_size=resume.file_size,
        upload_status=resume.upload_status,
        is_primary=bool(resume.is_primary),
        experience_years=resume.experience_years or 0.0,
        ats_score=resume.ats_score or 0.0,
        detected_role=resume.detected_role,
        uploaded_at=resume.uploaded_at,
        extracted_at=resume.extracted_at,
        skills=skills_obj,
        education_items=edu_items,
        project_items=proj_items,
        certification_items=cert_items,
        achievement_items=achieve_items,
        candidate_name=analysis.get("candidate_name"),
        email=analysis.get("email"),
        phone=analysis.get("phone"),
        summary=analysis.get("summary"),
        work_experience=analysis.get("work_experience", []),
        internships=analysis.get("internships", []),
        word_count=analysis.get("word_count", len((resume.parsed_text or "").split())),
        page_count=analysis.get("page_count", 1 if resume.parsed_text else 0),
        ats_breakdown=analysis.get("ats_breakdown", {}),
    )


def _build_analysis_json(entities: dict) -> str:
    return json.dumps({
        "candidate_name": entities.get("candidate_name"),
        "email": entities.get("email"),
        "phone": entities.get("phone"),
        "summary": entities.get("summary"),
        "work_experience": entities.get("work_experience", []),
        "internships": entities.get("internships", []),
        "word_count": entities.get("word_count", 0),
        "page_count": entities.get("page_count", 1),
        "ats_breakdown": entities.get("ats_breakdown", {}),
    })


def sync_candidate_profile(candidate_id: str, entities: dict, db: Session):
    """Syncs parsed skills, experience, and role to candidate profile without duplicates."""
    try:
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == candidate_id).first()
        if not profile:
            profile = CandidateProfile(user_id=candidate_id)
            db.add(profile)

        all_skills = entities.get("skills", {}).get("all_skills", [])
        if all_skills:
            profile.skills = ", ".join(all_skills)

        exp_years = entities.get("experience_years", 0.0)
        if exp_years > 0:
            profile.experience_years = int(round(exp_years))

        detected_role = entities.get("detected_role")
        if detected_role and not profile.headline:
            profile.headline = f"Senior {detected_role}"

        # If education was extracted
        edu_list = entities.get("education", [])
        if edu_list and not profile.education:
            profile.education = edu_list[0].get("degree")

        db.commit()
    except Exception as exc:
        db.rollback()


# =====================================================================
# 1. Resume Upload & Processing Endpoint
# =====================================================================

@router.post("/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED, summary="Upload & Parse Candidate Resume")
async def upload_resume(
    file: UploadFile = File(..., description="Resume document (PDF or DOCX, max 5MB)"),
    is_primary: bool = Form(True, description="Mark as active primary resume"),
    target_role: Optional[str] = Form(None, description="Optional target career domain for ATS keyword scoring"),
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Candidate Resume Upload Workflow:
    - Validates file format and 5MB size limit.
    - Saves document safely with collision-resistant UUID.
    - Runs text extraction (PDF / DOCX) with corrupted and empty file detection.
    - Runs AI entity and skill extraction (Languages, Frameworks, Soft Skills, ATS Score, Education, Projects).
    - Syncs extracted competencies into the candidate's active profile.
    - Automatically manages primary active status.
    """
    # 1. Save file to disk
    original_filename, stored_filename, file_size, destination_path = await FileService.save_resume_file(file)

    # 2. Extract text from file
    try:
        extracted_text, page_count = ResumeParserService.extract_text_from_file(
            file_path=destination_path,
            file_type=file.content_type or "application/pdf"
        )
    except HTTPException:
        # Clean up uploaded file if unreadable/corrupted
        FileService.delete_file(destination_path)
        raise

    # 3. AI-Based Skill & Entity Extraction
    entities = ResumeParserService.extract_skills_and_entities(
        extracted_text,
        page_count=page_count,
        target_role=target_role,
    )

    # 4. If marked as primary, unmark existing resumes for this candidate
    if is_primary:
        db.query(Resume).filter(Resume.user_id == current_user.id).update({"is_primary": False})

    # 5. Deduplicate: if candidate uploads the exact same filename again, update existing record
    existing_same = (
        db.query(Resume)
        .filter(
            Resume.user_id == current_user.id,
            Resume.original_filename == original_filename,
        )
        .first()
    )
    now_utc = datetime.now(timezone.utc)
    if existing_same:
        FileService.delete_file(existing_same.file_path)
        existing_same.stored_filename = stored_filename
        existing_same.file_path = destination_path
        existing_same.file_type = file.content_type or "application/pdf"
        existing_same.file_size = file_size
        existing_same.upload_status = UploadStatus.PARSED.value
        existing_same.is_primary = is_primary
        existing_same.parsed_text = extracted_text
        existing_same.extracted_skills = json.dumps(entities["skills"])
        existing_same.experience_years = entities["experience_years"]
        existing_same.education = json.dumps(entities["education"])
        existing_same.projects = json.dumps(entities["projects"])
        existing_same.certifications = json.dumps(entities["certifications"])
        existing_same.achievements = json.dumps(entities["achievements"])
        existing_same.ats_score = entities["ats_score"]
        existing_same.detected_role = entities["detected_role"]
        existing_same.analysis_json = _build_analysis_json(entities)
        existing_same.uploaded_at = now_utc
        existing_same.extracted_at = now_utc
        db.commit()
        db.refresh(existing_same)
        sync_candidate_profile(current_user.id, entities, db)
        return format_resume_response(existing_same)

    # 6. Create Resume database entity
    resume_record = Resume(
        user_id=current_user.id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_path=destination_path,
        file_type=file.content_type or "application/pdf",
        file_size=file_size,
        upload_status=UploadStatus.PARSED.value,
        is_primary=is_primary,
        parsed_text=extracted_text,
        extracted_skills=json.dumps(entities["skills"]),
        experience_years=entities["experience_years"],
        education=json.dumps(entities["education"]),
        projects=json.dumps(entities["projects"]),
        certifications=json.dumps(entities["certifications"]),
        achievements=json.dumps(entities["achievements"]),
        ats_score=entities["ats_score"],
        detected_role=entities["detected_role"],
        analysis_json=_build_analysis_json(entities),
        extracted_at=now_utc,
    )
    db.add(resume_record)
    db.commit()
    db.refresh(resume_record)

    # 7. Synchronize extracted skills into candidate profile
    sync_candidate_profile(current_user.id, entities, db)

    return format_resume_response(resume_record)


# =====================================================================
# 2. List & Detail Endpoints
# =====================================================================

@router.get("/my-resumes", response_model=List[ResumeResponse], summary="List Candidate Resumes")
def get_my_resumes(
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Retrieve all uploaded resumes for the authenticated candidate."""
    resumes = db.query(Resume).filter(Resume.user_id == current_user.id).order_by(Resume.uploaded_at.desc()).all()
    return [format_resume_response(r) for r in resumes]


@router.get("/{resume_id}", response_model=ResumeResponse, summary="Get Resume Details")
def get_resume_details(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get full resume details including extracted skills, education, and ATS score.
    Candidate can only access own resume; Recruiters and Admins can access permitted resumes.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    if current_user.role == UserRole.CANDIDATE.value and resume.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: You cannot view another candidate's resume.",
        )

    return format_resume_response(resume)


# =====================================================================
# 3. Text & Skill Extraction Dedicated Endpoints
# =====================================================================

@router.post("/{resume_id}/extract-text", response_model=ResumeTextExtractResponse, summary="Extract Raw Text from Resume")
def extract_resume_text(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Reads the stored document and returns full digital text, page count, and word metrics.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    if current_user.role == UserRole.CANDIDATE.value and resume.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this resume.")

    if not resume.parsed_text:
        extracted_text, count = ResumeParserService.extract_text_from_file(resume.file_path, resume.file_type)
        resume.parsed_text = extracted_text
        db.commit()
    else:
        extracted_text = resume.parsed_text

    words = len(extracted_text.split())
    preview = extracted_text[:350] + ("..." if len(extracted_text) > 350 else "")

    return ResumeTextExtractResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        page_count=1,
        word_count=words,
        extracted_text_preview=preview,
        raw_text=extracted_text,
    )


@router.post("/{resume_id}/extract-skills", response_model=ResumeSkillExtractResponse, summary="Extract Structured Skills & Entities")
def extract_resume_skills(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Runs AI skill and entity extraction on the resume's text, returning categorized skills,
    education, projects, achievements, and ATS score.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    if current_user.role == UserRole.CANDIDATE.value and resume.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this resume.")

    page_count = 1
    if not resume.parsed_text:
        extracted_text, page_count = ResumeParserService.extract_text_from_file(resume.file_path, resume.file_type)
        resume.parsed_text = extracted_text

    entities = ResumeParserService.extract_skills_and_entities(resume.parsed_text, page_count=page_count)

    # Persist extracted results
    resume.extracted_skills = json.dumps(entities["skills"])
    resume.experience_years = entities["experience_years"]
    resume.education = json.dumps(entities["education"])
    resume.projects = json.dumps(entities["projects"])
    resume.certifications = json.dumps(entities["certifications"])
    resume.achievements = json.dumps(entities["achievements"])
    resume.ats_score = entities["ats_score"]
    resume.detected_role = entities["detected_role"]
    resume.analysis_json = _build_analysis_json(entities)
    resume.upload_status = UploadStatus.PARSED.value
    resume.extracted_at = datetime.now(timezone.utc)
    db.commit()

    # Sync candidate profile
    sync_candidate_profile(resume.user_id, entities, db)

    return ResumeSkillExtractResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        skills=ExtractedSkillsCategory(**entities["skills"]),
        experience_years=entities["experience_years"],
        education=entities["education"],
        projects=entities["projects"],
        certifications=entities["certifications"],
        achievements=entities["achievements"],
        ats_score=entities["ats_score"],
        detected_role=entities["detected_role"],
        candidate_name=entities.get("candidate_name"),
        email=entities.get("email"),
        phone=entities.get("phone"),
        summary=entities.get("summary"),
        work_experience=entities.get("work_experience", []),
        internships=entities.get("internships", []),
        word_count=entities.get("word_count", 0),
        page_count=entities.get("page_count", 1),
        ats_breakdown=entities.get("ats_breakdown", {}),
    )


# =====================================================================
# 4. Resume Update & Replace Endpoints
# =====================================================================

@router.put("/{resume_id}", response_model=ResumeResponse, summary="Replace Resume File & Re-parse")
@router.post("/{resume_id}/replace", response_model=ResumeResponse, summary="Replace Resume File & Re-parse")
async def replace_resume(
    resume_id: str,
    file: UploadFile = File(..., description="Replacement resume file (PDF or DOCX)"),
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Replaces an existing resume with a newly uploaded file:
    - Removes old file from disk.
    - Saves new file securely.
    - Automatically extracts text and AI skills.
    - Updates the existing database record (prevents orphan records).
    - Synchronizes updated skills to the candidate profile.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    verify_resource_ownership(resume.user_id, current_user, "resume")

    # 1. Save new file
    original_filename, stored_filename, file_size, destination_path = await FileService.save_resume_file(file)

    # 2. Extract text
    try:
        extracted_text, page_count = ResumeParserService.extract_text_from_file(destination_path, file.content_type or "application/pdf")
    except HTTPException:
        FileService.delete_file(destination_path)
        raise

    # 3. AI extraction
    entities = ResumeParserService.extract_skills_and_entities(extracted_text, page_count=page_count)

    # 4. Delete old file from disk
    FileService.delete_file(resume.file_path)

    # 5. Update existing record
    resume.original_filename = original_filename
    resume.stored_filename = stored_filename
    resume.file_path = destination_path
    resume.file_type = file.content_type or "application/pdf"
    resume.file_size = file_size
    resume.upload_status = UploadStatus.PARSED.value
    resume.parsed_text = extracted_text
    resume.extracted_skills = json.dumps(entities["skills"])
    resume.experience_years = entities["experience_years"]
    resume.education = json.dumps(entities["education"])
    resume.projects = json.dumps(entities["projects"])
    resume.certifications = json.dumps(entities["certifications"])
    resume.achievements = json.dumps(entities["achievements"])
    resume.ats_score = entities["ats_score"]
    resume.detected_role = entities["detected_role"]
    resume.analysis_json = _build_analysis_json(entities)
    resume.uploaded_at = datetime.now(timezone.utc)
    resume.extracted_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(resume)

    # 6. Update candidate profile
    sync_candidate_profile(current_user.id, entities, db)

    return format_resume_response(resume)


@router.patch("/{resume_id}/skills", response_model=ResumeResponse, summary="Review & Update Extracted Resume Skills")
def update_resume_skills(
    resume_id: str,
    skills_in: ResumeSkillsUpdateRequest,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Allows candidates to review and correct extracted skills (add missing or remove incorrect skills).
    Updates resumes.extracted_skills and syncs to CandidateProfile so AI Interview Generation uses the corrected skills.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    verify_resource_ownership(resume.user_id, current_user, "resume")

    existing = {}
    if resume.extracted_skills:
        try:
            existing = json.loads(resume.extracted_skills)
        except Exception:
            existing = {}

    def _clean_list(items: List[str]) -> List[str]:
        seen = set()
        out = []
        for x in items:
            v = str(x).strip()
            if v and v.lower() not in seen:
                seen.add(v.lower())
                out.append(v)
        return out

    update_dict = skills_in.model_dump(exclude_unset=True)
    for cat in (
        "programming_languages",
        "frontend_technologies",
        "backend_technologies",
        "databases",
        "ai_ml",
        "tools_and_platforms",
        "soft_skills",
    ):
        if cat in update_dict and update_dict[cat] is not None:
            existing[cat] = _clean_list(update_dict[cat])
        else:
            existing.setdefault(cat, [])

    # Recompute derived unions so AI Interview Generation & legacy views stay synced
    existing["frameworks_and_tools"] = _clean_list(
        existing.get("frontend_technologies", [])
        + existing.get("backend_technologies", [])
        + existing.get("databases", [])
        + existing.get("tools_and_platforms", [])
    )
    existing["all_skills"] = sorted(_clean_list(
        existing.get("programming_languages", [])
        + existing.get("frontend_technologies", [])
        + existing.get("backend_technologies", [])
        + existing.get("databases", [])
        + existing.get("ai_ml", [])
        + existing.get("tools_and_platforms", [])
        + existing.get("technical_skills", [])
    ))

    resume.extracted_skills = json.dumps(existing)
    resume.extracted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(resume)

    # Sync corrected skills into CandidateProfile for AI Interview Generation
    sync_candidate_profile(resume.user_id, {"skills": existing, "experience_years": resume.experience_years or 0.0, "detected_role": resume.detected_role}, db)

    return format_resume_response(resume)


@router.patch("/{resume_id}/set-primary", response_model=ResumeResponse, summary="Set Primary Active Resume")
def set_primary_resume(
    resume_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Sets the designated resume as primary for AI mock interview questions."""
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    verify_resource_ownership(resume.user_id, current_user, "resume")

    # Unmark others
    db.query(Resume).filter(Resume.user_id == current_user.id).update({"is_primary": False})
    resume.is_primary = True
    db.commit()
    db.refresh(resume)

    return format_resume_response(resume)


# =====================================================================
# 5. Download & Delete Endpoints
# =====================================================================

@router.get("/download/{resume_id}", summary="Download Resume File")
def download_resume(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download a resume file (Candidate owner or Recruiter/Admin)."""
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")

    if current_user.role == UserRole.CANDIDATE.value and resume.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Candidates can only access their own uploaded resumes.",
        )

    if not os.path.exists(resume.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume file does not exist on disk storage.")

    return FileResponse(
        path=resume.file_path,
        filename=resume.original_filename,
        media_type=resume.file_type,
    )


@router.delete("/{resume_id}", status_code=status.HTTP_200_OK, summary="Delete Candidate Resume")
def delete_resume(
    resume_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Delete a candidate's resume (Candidate owner or Admin only)."""
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    verify_resource_ownership(resume.user_id, current_user, "resume")

    FileService.delete_file(resume.file_path)
    db.delete(resume)
    db.commit()

    return {"status": "success", "message": "Resume successfully deleted."}


# =====================================================================
# 6. AI Resume Improvement Assistant Endpoints
# =====================================================================

class ImprovementGenerateBody(BaseModel):
    target_role: Optional[str] = None


class ImprovementDecisionBody(BaseModel):
    status: str  # 'accepted', 'rejected', or 'pending'
    edited_text: Optional[str] = None


def _serialize_improvement(row: ResumeImprovement, resume: Resume) -> dict:
    def _jload(raw, default):
        try:
            return json.loads(raw) if raw else default
        except Exception:
            return default

    suggestions = _jload(row.suggestions_json, [])
    return {
        "id": row.id,
        "resume_id": row.resume_id,
        "original_filename": resume.original_filename,
        "target_role": row.target_role,
        "ai_source": row.ai_source,
        "weak_sections": _jload(row.weak_sections_json, []),
        "missing_keywords": _jload(row.missing_keywords_json, []),
        "suggestions": suggestions,
        "accepted_count": sum(1 for s in suggestions if s.get("status") == "accepted"),
        "rejected_count": sum(1 for s in suggestions if s.get("status") == "rejected"),
        "pending_count": sum(1 for s in suggestions if s.get("status") == "pending"),
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.post("/{resume_id}/improvements/generate", summary="Generate AI Resume Improvement Suggestions")
def generate_resume_improvements(
    resume_id: str,
    body: Optional[ImprovementGenerateBody] = None,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Analyzes the candidate's actual uploaded resume, identifies weak sections & missing keywords
    for the target job role, and generates truthful before-and-after rewrite suggestions.
    Preserves the original uploaded resume untouched.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")
    verify_resource_ownership(resume.user_id, current_user, "resume")

    if not resume.parsed_text:
        extracted_text, _ = ResumeParserService.extract_text_from_file(resume.file_path, resume.file_type)
        resume.parsed_text = extracted_text
        db.commit()

    def _jl(raw, default):
        try:
            return json.loads(raw) if raw else default
        except Exception:
            return default

    target_role = (body.target_role if body else None) or resume.detected_role
    result = ResumeImprovementService.generate_suggestions(
        parsed_text=resume.parsed_text,
        skills_dict=_jl(resume.extracted_skills, {}),
        education_items=_jl(resume.education, []),
        project_items=_jl(resume.projects, []),
        cert_items=_jl(resume.certifications, []),
        analysis=_jl(getattr(resume, "analysis_json", None), {}),
        target_role=target_role,
    )

    existing = db.query(ResumeImprovement).filter(ResumeImprovement.resume_id == resume_id).first()
    if existing:
        existing.target_role = result["target_role"]
        existing.weak_sections_json = json.dumps(result["weak_sections"])
        existing.missing_keywords_json = json.dumps(result["missing_keywords"])
        existing.suggestions_json = json.dumps(result["suggestions"])
        existing.ai_source = result["ai_source"]
        row = existing
    else:
        row = ResumeImprovement(
            resume_id=resume_id,
            user_id=resume.user_id,
            target_role=result["target_role"],
            weak_sections_json=json.dumps(result["weak_sections"]),
            missing_keywords_json=json.dumps(result["missing_keywords"]),
            suggestions_json=json.dumps(result["suggestions"]),
            ai_source=result["ai_source"],
        )
        db.add(row)

    db.commit()
    db.refresh(row)
    return _serialize_improvement(row, resume)


@router.get("/{resume_id}/improvements", summary="Get Saved Resume Improvement Suggestions")
def get_resume_improvements(
    resume_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")
    verify_resource_ownership(resume.user_id, current_user, "resume")

    row = db.query(ResumeImprovement).filter(ResumeImprovement.resume_id == resume_id).first()
    if not row:
        return {"resume_id": resume_id, "suggestions": [], "weak_sections": [], "missing_keywords": [], "accepted_count": 0, "rejected_count": 0, "pending_count": 0}
    return _serialize_improvement(row, resume)


@router.patch("/{resume_id}/improvements/{suggestion_id}", summary="Accept, Reject, or Edit a Suggestion")
def update_resume_improvement_decision(
    resume_id: str,
    suggestion_id: str,
    body: ImprovementDecisionBody,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    if body.status not in ("accepted", "rejected", "pending"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status. Allowed values: accepted, rejected, pending.",
        )

    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")
    verify_resource_ownership(resume.user_id, current_user, "resume")

    row = db.query(ResumeImprovement).filter(ResumeImprovement.resume_id == resume_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No improvement suggestions found for this resume.")

    suggestions = json.loads(row.suggestions_json or "[]")
    matched = False
    for sug in suggestions:
        if sug.get("id") == suggestion_id:
            sug["status"] = body.status
            if body.edited_text is not None:
                sug["edited_text"] = body.edited_text.strip()
            matched = True
            break

    if not matched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suggestion ID not found.")

    row.suggestions_json = json.dumps(suggestions)
    db.commit()
    db.refresh(row)
    return _serialize_improvement(row, resume)


@router.get("/{resume_id}/improvements/download-pdf", summary="Download Improved Resume PDF")
def download_improved_resume_pdf(
    resume_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Generates and streams an improved PDF resume incorporating ONLY accepted (or edited)
    suggestions while preserving the candidate's original uploaded PDF untouched.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume record not found.")
    verify_resource_ownership(resume.user_id, current_user, "resume")

    formatted = format_resume_response(resume).model_dump(mode="json")
    row = db.query(ResumeImprovement).filter(ResumeImprovement.resume_id == resume_id).first()
    suggestions = json.loads(row.suggestions_json or "[]") if row else []
    target_role = row.target_role if row else resume.detected_role

    pdf_bytes = ResumeImprovementService.build_improved_pdf(
        original_resume_data=formatted,
        improvement_suggestions=suggestions,
        target_role=target_role,
    )
    stem = os.path.splitext(resume.original_filename or "Resume")[0]
    safe_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)[:40]
    filename = f"{safe_stem}_Improved.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
