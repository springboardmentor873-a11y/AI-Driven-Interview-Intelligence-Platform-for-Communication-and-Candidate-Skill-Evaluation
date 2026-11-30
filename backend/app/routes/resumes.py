import os
import json
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.resume import Resume, UploadStatus
from app.models.profile import CandidateProfile
from app.schemas.resume import (
    ResumeResponse,
    ResumeUpdate,
    ResumeTextExtractResponse,
    ResumeSkillExtractResponse,
    ExtractedSkillsCategory,
)
from app.services.file_service import FileService
from app.services.resume_parser_service import ResumeParserService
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
    )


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
        extracted_text, count = ResumeParserService.extract_text_from_file(
            file_path=destination_path,
            file_type=file.content_type or "application/pdf"
        )
    except HTTPException:
        # Clean up uploaded file if unreadable/corrupted
        FileService.delete_file(destination_path)
        raise

    # 3. AI-Based Skill & Entity Extraction
    entities = ResumeParserService.extract_skills_and_entities(extracted_text)

    # 4. If marked as primary, unmark existing resumes for this candidate
    if is_primary:
        db.query(Resume).filter(Resume.user_id == current_user.id).update({"is_primary": False})

    # 5. Create Resume database entity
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
        extracted_at=datetime.now(timezone.utc),
    )
    db.add(resume_record)
    db.commit()
    db.refresh(resume_record)

    # 6. Synchronize extracted skills into candidate profile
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

    if not resume.parsed_text:
        extracted_text, _ = ResumeParserService.extract_text_from_file(resume.file_path, resume.file_type)
        resume.parsed_text = extracted_text

    entities = ResumeParserService.extract_skills_and_entities(resume.parsed_text)

    # Persist extracted results
    resume.extracted_skills = json.dumps(entities["skills"])
    resume.experience_years = entities["experience_years"]
    resume.education = json.dumps(entities["education"])
    resume.projects = json.dumps(entities["projects"])
    resume.certifications = json.dumps(entities["certifications"])
    resume.achievements = json.dumps(entities["achievements"])
    resume.ats_score = entities["ats_score"]
    resume.detected_role = entities["detected_role"]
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
        extracted_text, _ = ResumeParserService.extract_text_from_file(destination_path, file.content_type or "application/pdf")
    except HTTPException:
        FileService.delete_file(destination_path)
        raise

    # 3. AI extraction
    entities = ResumeParserService.extract_skills_and_entities(extracted_text)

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
    resume.uploaded_at = datetime.now(timezone.utc)
    resume.extracted_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(resume)

    # 6. Update candidate profile
    sync_candidate_profile(current_user.id, entities, db)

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
