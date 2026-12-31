import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.dependencies import require_recruiter
from app.database.database import get_db
from app.models.feedback import InterviewFeedback
from app.models.job import JobApplication, JobPosting
from app.models.user import User, UserRole
from app.services.interview_feedback_service import (
    InterviewFeedbackService,
    VALID_RECOMMENDATIONS,
)

router = APIRouter(prefix="/feedback", tags=["Interview Feedback"])


class FeedbackCreateRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    job_id: Optional[str] = None
    application_id: Optional[str] = None
    interview_round: str = Field(default="Technical Round", min_length=1, max_length=80)
    recommendation: str = Field(default="Neutral")

    technical_knowledge: int = Field(..., ge=1, le=10)
    communication: int = Field(..., ge=1, le=10)
    problem_solving: int = Field(..., ge=1, le=10)
    domain_knowledge: int = Field(..., ge=1, le=10)
    project_understanding: int = Field(..., ge=1, le=10)

    observations: str = Field(default="", max_length=5000)
    strengths: List[str] = Field(default_factory=list)
    improvement_areas: List[str] = Field(default_factory=list)

    @field_validator("recommendation")
    @classmethod
    def validate_recommendation(cls, v: str) -> str:
        clean = (v or "").strip()
        if clean not in VALID_RECOMMENDATIONS:
            raise ValueError(f"Recommendation must be one of: {', '.join(VALID_RECOMMENDATIONS)}")
        return clean


class FeedbackUpdateRequest(BaseModel):
    interview_round: Optional[str] = Field(default=None, min_length=1, max_length=80)
    recommendation: Optional[str] = None

    technical_knowledge: Optional[int] = Field(default=None, ge=1, le=10)
    communication: Optional[int] = Field(default=None, ge=1, le=10)
    problem_solving: Optional[int] = Field(default=None, ge=1, le=10)
    domain_knowledge: Optional[int] = Field(default=None, ge=1, le=10)
    project_understanding: Optional[int] = Field(default=None, ge=1, le=10)

    observations: Optional[str] = Field(default=None, max_length=5000)
    strengths: Optional[List[str]] = None
    improvement_areas: Optional[List[str]] = None

    @field_validator("recommendation")
    @classmethod
    def validate_recommendation(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if clean not in VALID_RECOMMENDATIONS:
            raise ValueError(f"Recommendation must be one of: {', '.join(VALID_RECOMMENDATIONS)}")
        return clean


def _clean_items(items: Optional[List[str]]) -> List[str]:
    if not items:
        return []
    return [str(x).strip() for x in items if str(x).strip()]


@router.get("/candidates", summary="List Candidates Associated with Recruiter's Recruitment Process")
def list_feedback_candidates(
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    is_admin = role_val == UserRole.ADMIN.value

    if is_admin:
        jobs = db.query(JobPosting).all()
    else:
        jobs = db.query(JobPosting).filter(JobPosting.recruiter_id == current_user.id).all()

    job_map = {j.id: j for j in jobs}
    job_ids = list(job_map.keys())

    apps = (
        db.query(JobApplication)
        .filter(JobApplication.job_id.in_(job_ids))
        .order_by(JobApplication.applied_at.desc())
        .all()
        if job_ids
        else []
    )

    entries = []
    seen_pairs = set()
    for a in apps:
        key = (a.user_id, a.job_id)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        cand = db.query(User).filter(User.id == a.user_id).first()
        if not cand:
            continue
        fbs = (
            db.query(InterviewFeedback)
            .filter(
                InterviewFeedback.candidate_id == a.user_id,
                InterviewFeedback.job_id == a.job_id,
            )
            .all()
        )
        avg_score = round(sum(f.overall_score for f in fbs) / len(fbs), 2) if fbs else None
        entries.append({
            "candidate_id": cand.id,
            "candidate_name": cand.full_name or cand.email,
            "candidate_email": cand.email,
            "job_id": a.job_id,
            "job_title": job_map[a.job_id].title if a.job_id in job_map else "Job",
            "application_id": a.id,
            "application_stage": a.status,
            "feedback_count": len(fbs),
            "average_score": avg_score,
        })

    # Also include any candidates for whom this recruiter previously submitted feedback directly
    prior_fbs = (
        db.query(InterviewFeedback)
        .filter(InterviewFeedback.interviewer_id == current_user.id)
        .all()
        if not is_admin
        else []
    )
    for fb in prior_fbs:
        key = (fb.candidate_id, fb.job_id)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        cand = db.query(User).filter(User.id == fb.candidate_id).first()
        if not cand:
            continue
        job = db.query(JobPosting).filter(JobPosting.id == fb.job_id).first() if fb.job_id else None
        q = db.query(InterviewFeedback).filter(InterviewFeedback.candidate_id == fb.candidate_id)
        if fb.job_id:
            q = q.filter(InterviewFeedback.job_id == fb.job_id)
        fbs = q.all()
        avg_score = round(sum(f.overall_score for f in fbs) / len(fbs), 2) if fbs else None
        entries.append({
            "candidate_id": cand.id,
            "candidate_name": cand.full_name or cand.email,
            "candidate_email": cand.email,
            "job_id": fb.job_id,
            "job_title": job.title if job else "General Interview",
            "application_id": fb.application_id,
            "application_stage": "Interviewing",
            "feedback_count": len(fbs),
            "average_score": avg_score,
        })

    return {"candidates": entries}


@router.post("", status_code=status.HTTP_201_CREATED, summary="Submit Independent Interview Feedback")
def submit_interview_feedback(
    payload: FeedbackCreateRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    candidate, job, app_row = InterviewFeedbackService.ensure_recruiter_access(
        db=db,
        current_user=current_user,
        candidate_id=payload.candidate_id,
        job_id=payload.job_id,
        application_id=payload.application_id,
    )

    overall = InterviewFeedbackService.compute_overall(
        payload.technical_knowledge,
        payload.communication,
        payload.problem_solving,
        payload.domain_knowledge,
        payload.project_understanding,
    )

    fb = InterviewFeedback(
        candidate_id=candidate.id,
        interviewer_id=current_user.id,
        job_id=job.id if job else None,
        application_id=app_row.id if app_row else None,
        interview_round=payload.interview_round.strip(),
        recommendation=payload.recommendation,
        technical_knowledge=payload.technical_knowledge,
        communication=payload.communication,
        problem_solving=payload.problem_solving,
        domain_knowledge=payload.domain_knowledge,
        project_understanding=payload.project_understanding,
        overall_score=overall,
        observations=(payload.observations or "").strip(),
        strengths=json.dumps(_clean_items(payload.strengths)),
        improvement_areas=json.dumps(_clean_items(payload.improvement_areas)),
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    return InterviewFeedbackService.serialize_feedback(db, fb)


@router.get("/candidate/{candidate_id}", summary="Get Previous Feedback & Consolidated Report for a Candidate")
def get_candidate_feedback(
    candidate_id: str,
    job_id: Optional[str] = Query(default=None),
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    candidate, job, _ = InterviewFeedbackService.ensure_recruiter_access(
        db=db,
        current_user=current_user,
        candidate_id=candidate_id,
        job_id=job_id,
    )

    q = db.query(InterviewFeedback).filter(InterviewFeedback.candidate_id == candidate.id)
    if job_id:
        q = q.filter(InterviewFeedback.job_id == job_id)
    feedbacks = q.order_by(InterviewFeedback.created_at.desc()).all()

    return InterviewFeedbackService.build_consolidated_report(db, candidate, feedbacks, job=job)


@router.get("/candidate/{candidate_id}/consolidated", summary="Get Consolidated Feedback Report JSON")
def get_consolidated_feedback_report(
    candidate_id: str,
    job_id: Optional[str] = Query(default=None),
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    return get_candidate_feedback(
        candidate_id=candidate_id,
        job_id=job_id,
        current_user=current_user,
        db=db,
    )


@router.get("/candidate/{candidate_id}/export-pdf", summary="Download Consolidated Feedback Report as PDF")
def export_consolidated_feedback_pdf(
    candidate_id: str,
    job_id: Optional[str] = Query(default=None),
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    candidate, job, _ = InterviewFeedbackService.ensure_recruiter_access(
        db=db,
        current_user=current_user,
        candidate_id=candidate_id,
        job_id=job_id,
    )

    q = db.query(InterviewFeedback).filter(InterviewFeedback.candidate_id == candidate.id)
    if job_id:
        q = q.filter(InterviewFeedback.job_id == job_id)
    feedbacks = q.order_by(InterviewFeedback.created_at.desc()).all()

    report = InterviewFeedbackService.build_consolidated_report(db, candidate, feedbacks, job=job)
    pdf_bytes = InterviewFeedbackService.build_feedback_pdf(report)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (candidate.full_name or "Candidate"))[:35]

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="Feedback_Report_{safe_name}.pdf"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


@router.put("/{feedback_id}", summary="Update Own Interview Feedback (or Admin)")
def update_interview_feedback(
    feedback_id: str,
    payload: FeedbackUpdateRequest,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    fb = db.query(InterviewFeedback).filter(InterviewFeedback.id == feedback_id).first()
    if not fb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback entry not found.")

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val != UserRole.ADMIN.value and fb.interviewer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own feedback submissions.",
        )

    if payload.interview_round is not None:
        fb.interview_round = payload.interview_round.strip()
    if payload.recommendation is not None:
        fb.recommendation = payload.recommendation
    if payload.technical_knowledge is not None:
        fb.technical_knowledge = payload.technical_knowledge
    if payload.communication is not None:
        fb.communication = payload.communication
    if payload.problem_solving is not None:
        fb.problem_solving = payload.problem_solving
    if payload.domain_knowledge is not None:
        fb.domain_knowledge = payload.domain_knowledge
    if payload.project_understanding is not None:
        fb.project_understanding = payload.project_understanding
    if payload.observations is not None:
        fb.observations = payload.observations.strip()
    if payload.strengths is not None:
        fb.strengths = json.dumps(_clean_items(payload.strengths))
    if payload.improvement_areas is not None:
        fb.improvement_areas = json.dumps(_clean_items(payload.improvement_areas))

    fb.overall_score = InterviewFeedbackService.compute_overall(
        fb.technical_knowledge,
        fb.communication,
        fb.problem_solving,
        fb.domain_knowledge,
        fb.project_understanding,
    )
    db.commit()
    db.refresh(fb)
    return InterviewFeedbackService.serialize_feedback(db, fb)


@router.delete("/{feedback_id}", summary="Delete Own Interview Feedback (or Admin)")
def delete_interview_feedback(
    feedback_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    fb = db.query(InterviewFeedback).filter(InterviewFeedback.id == feedback_id).first()
    if not fb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback entry not found.")

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val != UserRole.ADMIN.value and fb.interviewer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own feedback submissions.",
        )

    db.delete(fb)
    db.commit()
    return {"message": "Interview feedback deleted successfully.", "id": feedback_id}
