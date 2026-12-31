import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.job import JobPosting, SavedJob, JobApplication, ApplicationStatusHistory
from app.services.job_matching_service import JobMatchingService
from app.services.candidate_comparison_service import CandidateComparisonService
from app.core.dependencies import (
    get_current_user,
    require_candidate,
    require_recruiter,
)

router = APIRouter(prefix="/jobs", tags=["AI Job Recommendations & Postings"])


class JobCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    company: str = Field(..., min_length=2, max_length=140)
    location: str = Field(..., min_length=2, max_length=120)
    job_type: str = Field(default="Full-Time")
    domain: str = Field(default="Full Stack Engineer")
    description: str = Field(default="")
    required_skills: List[str] = Field(default_factory=list)
    education_required: str = Field(default="Bachelor's")
    experience_min_years: float = Field(default=0.0, ge=0.0)
    experience_max_years: float = Field(default=5.0, ge=0.0)
    salary_min: int = Field(default=0, ge=0)
    salary_max: int = Field(default=0, ge=0)


class JobUpdateRequest(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    job_type: Optional[str] = None
    domain: Optional[str] = None
    description: Optional[str] = None
    required_skills: Optional[List[str]] = None
    education_required: Optional[str] = None
    experience_min_years: Optional[float] = None
    experience_max_years: Optional[float] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    is_active: Optional[bool] = None


class JobApplyRequest(BaseModel):
    cover_note: Optional[str] = ""


def _serialize_job(job: JobPosting) -> dict:
    try:
        req_skills = json.loads(job.required_skills or "[]")
    except Exception:
        req_skills = []
    return {
        "id": job.id,
        "recruiter_id": job.recruiter_id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "job_type": job.job_type,
        "domain": job.domain,
        "description": job.description,
        "required_skills": req_skills,
        "education_required": job.education_required,
        "experience_min_years": job.experience_min_years,
        "experience_max_years": job.experience_max_years,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "is_active": bool(job.is_active),
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }


def _apply_filters(query, location, salary_min, experience_max, job_type, domain, search):
    if location and location.strip():
        query = query.filter(JobPosting.location.ilike(f"%{location.strip()}%"))
    if salary_min is not None and salary_min > 0:
        query = query.filter(JobPosting.salary_max >= salary_min)
    if experience_max is not None and experience_max >= 0:
        query = query.filter(JobPosting.experience_min_years <= experience_max)
    if job_type and job_type.strip().lower() != "all":
        query = query.filter(JobPosting.job_type.ilike(job_type.strip()))
    if domain and domain.strip().lower() != "all":
        query = query.filter(JobPosting.domain.ilike(f"%{domain.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                JobPosting.title.ilike(term),
                JobPosting.company.ilike(term),
                JobPosting.required_skills.ilike(term),
            )
        )
    return query


# =====================================================================
# 1. Recruiter / Admin Job Posting CRUD
# =====================================================================

@router.post("", status_code=status.HTTP_201_CREATED, summary="Create Job Posting (Recruiter/Admin)")
def create_job_posting(
    payload: JobCreateRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = JobPosting(
        recruiter_id=current_user.id,
        title=payload.title.strip(),
        company=payload.company.strip(),
        location=payload.location.strip(),
        job_type=payload.job_type.strip(),
        domain=payload.domain.strip(),
        description=payload.description.strip(),
        required_skills=json.dumps([s.strip() for s in payload.required_skills if s.strip()]),
        education_required=payload.education_required.strip(),
        experience_min_years=payload.experience_min_years,
        experience_max_years=max(payload.experience_min_years, payload.experience_max_years),
        salary_min=payload.salary_min,
        salary_max=max(payload.salary_min, payload.salary_max),
        is_active=True,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _serialize_job(job)


@router.put("/{job_id}", summary="Edit Job Posting (Recruiter Owner / Admin)")
def update_job_posting(
    job_id: str,
    payload: JobUpdateRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")
    if current_user.role != UserRole.ADMIN.value and job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own job postings.")

    data = payload.model_dump(exclude_unset=True)
    if "required_skills" in data and data["required_skills"] is not None:
        job.required_skills = json.dumps([s.strip() for s in data.pop("required_skills") if s.strip()])
    for k, v in data.items():
        setattr(job, k, v)
    db.commit()
    db.refresh(job)
    return _serialize_job(job)


@router.delete("/{job_id}", summary="Delete Job Posting (Recruiter Owner / Admin)")
def delete_job_posting(
    job_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")
    if current_user.role != UserRole.ADMIN.value and job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own job postings.")

    db.delete(job)
    db.commit()
    return {"status": "success", "message": "Job posting deleted."}


# =====================================================================
# 2. Job Listing & AI Personalized Recommendations
# =====================================================================

@router.get("", summary="List Active Job Postings with Filters")
def list_jobs(
    location: Optional[str] = Query(None),
    salary_min: Optional[int] = Query(None, ge=0),
    experience_max: Optional[float] = Query(None, ge=0.0),
    job_type: Optional[str] = Query(None),
    domain: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(JobPosting).filter(JobPosting.is_active.is_(True))
    query = _apply_filters(query, location, salary_min, experience_max, job_type, domain, search)
    jobs = query.order_by(JobPosting.created_at.desc()).all()
    return [_serialize_job(j) for j in jobs]


@router.get("/recommendations", summary="AI Recommended Jobs for Candidate")
def get_job_recommendations(
    location: Optional[str] = Query(None),
    salary_min: Optional[int] = Query(None, ge=0),
    experience_max: Optional[float] = Query(None, ge=0.0),
    job_type: Optional[str] = Query(None),
    domain: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Computes deterministic compatibility percentage using actual candidate resume/profile
    data (Skills 50%, Experience 25%, Education 15%, Domain Fit 10%).
    """
    candidate = JobMatchingService.get_candidate_context(db, current_user.id)
    query = db.query(JobPosting).filter(JobPosting.is_active.is_(True))
    query = _apply_filters(query, location, salary_min, experience_max, job_type, domain, search)
    jobs = query.all()

    saved_ids = {s.job_id for s in db.query(SavedJob).filter(SavedJob.user_id == current_user.id).all()}
    applied_ids = {a.job_id for a in db.query(JobApplication).filter(JobApplication.user_id == current_user.id).all()}

    recs = []
    for j in jobs:
        match = JobMatchingService.score_job(candidate, j)
        item = _serialize_job(j)
        item.update({
            "compatibility_score": match["compatibility_score"],
            "compatibility_breakdown": match["breakdown"],
            "matching_skills": match["matching_skills"],
            "missing_skills": match["missing_skills"],
            "is_saved": j.id in saved_ids,
            "has_applied": j.id in applied_ids,
        })
        recs.append(item)

    recs.sort(key=lambda x: (-x["compatibility_score"], x["title"]))
    return {
        "candidate_profile": candidate,
        "total_matches": len(recs),
        "jobs": recs,
    }


# =====================================================================
# 3. Candidate Save / Apply / My Lists
# =====================================================================

@router.post("/{job_id}/save", summary="Save Job Posting")
def save_job(
    job_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")
    existing = db.query(SavedJob).filter(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id).first()
    if not existing:
        db.add(SavedJob(user_id=current_user.id, job_id=job_id))
        db.commit()
    return {"status": "saved", "job_id": job_id}


@router.delete("/{job_id}/save", summary="Unsave Job Posting")
def unsave_job(
    job_id: str,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    db.query(SavedJob).filter(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id).delete(synchronize_session=False)
    db.commit()
    return {"status": "unsaved", "job_id": job_id}


@router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED, summary="Apply to Job Posting")
def apply_to_job(
    job_id: str,
    payload: Optional[JobApplyRequest] = None,
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id, JobPosting.is_active.is_(True)).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found or inactive.")
    existing = db.query(JobApplication).filter(JobApplication.user_id == current_user.id, JobApplication.job_id == job_id).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You have already applied to this job.")

    candidate = JobMatchingService.get_candidate_context(db, current_user.id)
    match = JobMatchingService.score_job(candidate, job)

    app_row = JobApplication(
        user_id=current_user.id,
        job_id=job_id,
        resume_id=candidate.get("resume_id"),
        compatibility_score=match["compatibility_score"],
        status="Applied",
        cover_note=(payload.cover_note if payload else "") or "",
        internal_notes="",
    )
    db.add(app_row)
    db.flush()
    db.add(ApplicationStatusHistory(
        application_id=app_row.id,
        recruiter_id=None,
        previous_stage=None,
        new_stage="Applied",
        note="Candidate submitted application.",
    ))
    db.commit()
    db.refresh(app_row)
    return {
        "id": app_row.id,
        "job_id": job_id,
        "compatibility_score": app_row.compatibility_score,
        "status": app_row.status,
        "applied_at": app_row.applied_at.isoformat() if app_row.applied_at else None,
    }


@router.get("/my/saved", summary="List Candidate's Saved Jobs")
def list_my_saved_jobs(
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    saved_rows = db.query(SavedJob).filter(SavedJob.user_id == current_user.id).all()
    ids = [r.job_id for r in saved_rows]
    if not ids:
        return []
    jobs = db.query(JobPosting).filter(JobPosting.id.in_(ids)).all()
    return [_serialize_job(j) for j in jobs]


@router.get("/my/applications", summary="List Candidate's Job Applications")
def list_my_applications(
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    apps = (
        db.query(JobApplication)
        .filter(JobApplication.user_id == current_user.id)
        .order_by(JobApplication.applied_at.desc())
        .all()
    )
    out = []
    for a in apps:
        j = db.query(JobPosting).filter(JobPosting.id == a.job_id).first()
        out.append({
            "id": a.id,
            "job_id": a.job_id,
            "job_title": j.title if j else "Deleted Job",
            "company": j.company if j else "",
            "compatibility_score": a.compatibility_score,
            "status": a.status,
            "applied_at": a.applied_at.isoformat() if a.applied_at else None,
        })
    return out


# =====================================================================
# 4. Recruitment Pipeline Management (8-Stage Kanban Workflow)
# =====================================================================

PIPELINE_STAGES: List[str] = [
    "Applied",
    "Resume Screening",
    "Shortlisted",
    "Assessment Pending",
    "Interview Scheduled",
    "Interview Completed",
    "Selected",
    "Rejected",
]

VALID_STAGE_TRANSITIONS = {
    "Applied": ["Resume Screening", "Shortlisted", "Rejected"],
    "Resume Screening": ["Shortlisted", "Assessment Pending", "Rejected"],
    "Shortlisted": ["Assessment Pending", "Interview Scheduled", "Rejected"],
    "Assessment Pending": ["Interview Scheduled", "Interview Completed", "Rejected"],
    "Interview Scheduled": ["Interview Completed", "Rejected"],
    "Interview Completed": ["Selected", "Rejected"],
    "Selected": [],
    "Rejected": [],
}

_LEGACY_STAGE_MAP = {
    "applied": "Applied",
    "reviewed": "Resume Screening",
    "resume screening": "Resume Screening",
    "shortlisted": "Shortlisted",
    "assessment pending": "Assessment Pending",
    "interview scheduled": "Interview Scheduled",
    "interview completed": "Interview Completed",
    "selected": "Selected",
    "rejected": "Rejected",
}


def _normalize_stage(raw: Optional[str]) -> str:
    if not raw:
        return "Applied"
    return _LEGACY_STAGE_MAP.get(raw.strip().lower(), raw.strip())


class PipelineStageUpdateRequest(BaseModel):
    new_stage: str = Field(..., min_length=2, max_length=40)
    note: Optional[str] = ""


class PipelineNoteRequest(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)


def _serialize_history(db: Session, application_id: str) -> List[dict]:
    rows = (
        db.query(ApplicationStatusHistory)
        .filter(ApplicationStatusHistory.application_id == application_id)
        .order_by(ApplicationStatusHistory.changed_at.desc())
        .all()
    )
    out = []
    for h in rows:
        rec = db.query(User).filter(User.id == h.recruiter_id).first() if h.recruiter_id else None
        out.append({
            "id": h.id,
            "previous_stage": h.previous_stage,
            "new_stage": h.new_stage,
            "note": h.note or "",
            "recruiter_id": h.recruiter_id,
            "recruiter_name": rec.full_name if rec else "Candidate / System",
            "changed_at": h.changed_at.isoformat() if h.changed_at else None,
        })
    return out


@router.get("/pipeline", summary="Get Kanban Recruitment Pipeline (Recruiter/Admin)")
def get_recruitment_pipeline(
    search: Optional[str] = Query(None, description="Search by candidate name, email, or job title"),
    stage: Optional[str] = Query(None, description="Filter to a single stage"),
    job_id: Optional[str] = Query(None, description="Filter by job posting ID"),
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    query = db.query(JobApplication)
    if job_id and job_id.strip():
        query = query.filter(JobApplication.job_id == job_id.strip())

    apps = query.order_by(JobApplication.applied_at.desc()).all()
    stage_buckets = {st: [] for st in PIPELINE_STAGES}
    q_lower = (search or "").strip().lower()
    stage_filter = _normalize_stage(stage) if (stage and stage.strip().lower() != "all") else None

    available_jobs_map = {}
    for a in apps:
        cand = db.query(User).filter(User.id == a.user_id).first()
        job = db.query(JobPosting).filter(JobPosting.id == a.job_id).first()
        if job:
            available_jobs_map[job.id] = f"{job.title} — {job.company}"

        cand_name = cand.full_name if cand else "Candidate"
        cand_email = cand.email if cand else ""
        job_title = job.title if job else "Deleted Job"
        company = job.company if job else ""
        current_stage = _normalize_stage(a.status)

        if stage_filter and current_stage != stage_filter:
            continue
        if q_lower and q_lower not in f"{cand_name} {cand_email} {job_title} {company}".lower():
            continue

        if current_stage not in stage_buckets:
            stage_buckets[current_stage] = []

        stage_buckets[current_stage].append({
            "application_id": a.id,
            "candidate_id": a.user_id,
            "candidate_name": cand_name,
            "candidate_email": cand_email,
            "job_id": a.job_id,
            "job_title": job_title,
            "company": company,
            "compatibility_score": a.compatibility_score,
            "current_stage": current_stage,
            "allowed_next_stages": VALID_STAGE_TRANSITIONS.get(current_stage, []),
            "internal_notes": a.internal_notes or "",
            "applied_at": a.applied_at.isoformat() if a.applied_at else None,
            "history_count": db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id).count(),
        })

    # Include all active job postings for filter dropdown
    for j in db.query(JobPosting).order_by(JobPosting.created_at.desc()).all():
        available_jobs_map.setdefault(j.id, f"{j.title} — {j.company}")

    stages_payload = [
        {
            "stage": st,
            "count": len(stage_buckets.get(st, [])),
            "candidates": stage_buckets.get(st, []),
        }
        for st in PIPELINE_STAGES
    ]

    return {
        "total_applications": sum(s["count"] for s in stages_payload),
        "stages": stages_payload,
        "valid_transitions": VALID_STAGE_TRANSITIONS,
        "jobs_filter": [{"id": k, "label": v} for k, v in available_jobs_map.items()],
    }


@router.patch("/pipeline/{application_id}/stage", summary="Move Candidate Between Hiring Stages")
def move_candidate_stage(
    application_id: str,
    payload: PipelineStageUpdateRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    app_row = db.query(JobApplication).filter(JobApplication.id == application_id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    current_stage = _normalize_stage(app_row.status)
    target_stage = _normalize_stage(payload.new_stage)

    if target_stage not in PIPELINE_STAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid stage '{payload.new_stage}'. Allowed stages: {PIPELINE_STAGES}.",
        )

    if target_stage == current_stage:
        return {
            "application_id": app_row.id,
            "previous_stage": current_stage,
            "current_stage": current_stage,
            "allowed_next_stages": VALID_STAGE_TRANSITIONS.get(current_stage, []),
            "history": _serialize_history(db, app_row.id),
        }

    allowed = VALID_STAGE_TRANSITIONS.get(current_stage, [])
    if target_stage not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid workflow transition: cannot move candidate from '{current_stage}' "
                f"directly to '{target_stage}'. Allowed next stages: {allowed or ['None (terminal stage)']}."
            ),
        )

    note_clean = (payload.note or "").strip()
    app_row.status = target_stage
    if note_clean:
        prev_notes = (app_row.internal_notes or "").strip()
        app_row.internal_notes = f"{prev_notes}\n[{target_stage}] {note_clean}".strip()

    db.add(ApplicationStatusHistory(
        application_id=app_row.id,
        recruiter_id=current_user.id,
        previous_stage=current_stage,
        new_stage=target_stage,
        note=note_clean or f"Moved from {current_stage} to {target_stage}.",
    ))
    db.commit()
    db.refresh(app_row)

    return {
        "application_id": app_row.id,
        "previous_stage": current_stage,
        "current_stage": target_stage,
        "allowed_next_stages": VALID_STAGE_TRANSITIONS.get(target_stage, []),
        "internal_notes": app_row.internal_notes or "",
        "history": _serialize_history(db, app_row.id),
    }


@router.post("/pipeline/{application_id}/notes", summary="Add Internal Recruiter Note")
def add_pipeline_note(
    application_id: str,
    payload: PipelineNoteRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    app_row = db.query(JobApplication).filter(JobApplication.id == application_id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    note_clean = payload.note.strip()
    current_stage = _normalize_stage(app_row.status)
    prev_notes = (app_row.internal_notes or "").strip()
    app_row.internal_notes = f"{prev_notes}\n[Note] {note_clean}".strip()

    db.add(ApplicationStatusHistory(
        application_id=app_row.id,
        recruiter_id=current_user.id,
        previous_stage=current_stage,
        new_stage=current_stage,
        note=note_clean,
    ))
    db.commit()
    db.refresh(app_row)

    return {
        "application_id": app_row.id,
        "internal_notes": app_row.internal_notes or "",
        "history": _serialize_history(db, app_row.id),
    }


@router.get("/pipeline/{application_id}/history", summary="Get Candidate Application Status History")
def get_pipeline_history(
    application_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    app_row = db.query(JobApplication).filter(JobApplication.id == application_id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    cand = db.query(User).filter(User.id == app_row.user_id).first()
    job = db.query(JobPosting).filter(JobPosting.id == app_row.job_id).first()
    return {
        "application_id": app_row.id,
        "candidate_name": cand.full_name if cand else "Candidate",
        "job_title": job.title if job else "Deleted Job",
        "current_stage": _normalize_stage(app_row.status),
        "internal_notes": app_row.internal_notes or "",
        "history": _serialize_history(db, app_row.id),
    }


# =====================================================================
# 5. Candidate Comparison Tool (Up to 4 Candidates per Job)
# =====================================================================

class CandidateCompareRequest(BaseModel):
    candidate_ids: List[str] = Field(..., min_length=1, max_length=4)


@router.get("/{job_id}/applicants", summary="List Applicants for a Job (Recruiter/Admin)")
def list_job_applicants(
    job_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")

    apps = (
        db.query(JobApplication)
        .filter(JobApplication.job_id == job_id)
        .order_by(JobApplication.applied_at.desc())
        .all()
    )
    out = []
    for a in apps:
        u = db.query(User).filter(User.id == a.user_id).first()
        if not u:
            continue
        out.append({
            "application_id": a.id,
            "candidate_id": u.id,
            "candidate_name": u.full_name or u.email,
            "candidate_email": u.email,
            "compatibility_score": a.compatibility_score,
            "current_stage": _normalize_stage(a.status),
        })
    return {"job_id": job_id, "job_title": job.title, "applicants": out}


@router.post("/{job_id}/compare", summary="Compare Up to 4 Candidates for the Same Job")
def compare_candidates_for_job(
    job_id: str,
    payload: CandidateCompareRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")

    unique_ids = list(dict.fromkeys([c.strip() for c in payload.candidate_ids if c.strip()]))
    if len(unique_ids) == 0 or len(unique_ids) > 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select between 1 and 4 candidates to compare.",
        )

    return CandidateComparisonService.build_comparison(db, job, unique_ids)


@router.post("/{job_id}/compare/export-pdf", summary="Export Candidate Comparison Report as PDF")
def export_candidate_comparison_pdf(
    job_id: str,
    payload: CandidateCompareRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found.")

    unique_ids = list(dict.fromkeys([c.strip() for c in payload.candidate_ids if c.strip()]))
    if len(unique_ids) == 0 or len(unique_ids) > 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select between 1 and 4 candidates to export.",
        )

    comparison = CandidateComparisonService.build_comparison(db, job, unique_ids)
    pdf_bytes = CandidateComparisonService.build_comparison_pdf(comparison)
    safe_title = "".join(c if c.isalnum() or c in "-_" else "_" for c in (job.title or "Job"))[:35]

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="Comparison_{safe_title}.pdf"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
