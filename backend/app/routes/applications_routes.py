
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import Application, Job, User
from app.schemas import (
    ApplicationCreate,
    ApplicationStatusUpdate,
    CandidateApplicationResponse,
    RecruiterApplicationResponse,
)
from app.dependencies import require_roles


router = APIRouter(
    prefix="/api/applications",
    tags=["Applications"]
)


# Candidate applies for a job
@router.post(
    "/{job_id}",
    status_code=status.HTTP_201_CREATED
)
def apply_for_job(
    job_id: int,
    application_data: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    job = (
        db.query(Job)
        .filter(
            Job.id == job_id,
            Job.status == "active"
        )
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active job not found"
        )

    existing_application = (
        db.query(Application)
        .filter(
            Application.job_id == job_id,
            Application.candidate_id == current_user.id
        )
        .first()
    )

    if existing_application:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied for this job"
        )

    new_application = Application(
        job_id=job_id,
        candidate_id=current_user.id,
        cover_letter=application_data.cover_letter,
        status="pending"
    )

    try:
        db.add(new_application)
        db.commit()
        db.refresh(new_application)

        return {
            "message": "Application submitted successfully",
            "application_id": new_application.id,
            "status": new_application.status
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied for this job"
        )


# Candidate views their submitted applications
@router.get(
    "/my-applications",
    response_model=list[CandidateApplicationResponse]
)
def get_my_applications(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    results = (
        db.query(Application, Job)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.candidate_id == current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )

    return [
        {
            "id": application.id,
            "job_id": application.job_id,
            "candidate_id": application.candidate_id,
            "cover_letter": application.cover_letter,
            "status": application.status,
            "applied_at": application.applied_at,
            "updated_at": application.updated_at,
            "job_title": job.title,
            "company_location": job.location,
            "employment_type": job.employment_type
        }
        for application, job in results
    ]


# Recruiter views applications for their own jobs
@router.get(
    "/recruiter",
    response_model=list[RecruiterApplicationResponse]
)
def get_recruiter_applications(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("recruiter"))
):
    results = (
        db.query(Application, User, Job)
        .join(Job, Application.job_id == Job.id)
        .join(User, Application.candidate_id == User.id)
        .filter(Job.recruiter_id == current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )

    return [
        {
            "id": application.id,
            "job_id": application.job_id,
            "candidate_id": application.candidate_id,
            "cover_letter": application.cover_letter,
            "status": application.status,
            "applied_at": application.applied_at,
            "updated_at": application.updated_at,
            "candidate_name": candidate.full_name,
            "candidate_email": candidate.email,
            "job_title": job.title
        }
        for application, candidate, job in results
    ]


# Recruiter updates application status
@router.patch(
    "/{application_id}/status"
)
def update_application_status(
    application_id: int,
    status_data: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("recruiter"))
):
    result = (
        db.query(Application)
        .join(Job, Application.job_id == Job.id)
        .filter(
            Application.id == application_id,
            Job.recruiter_id == current_user.id
        )
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )

    result.status = status_data.status

    db.commit()
    db.refresh(result)

    return {
        "message": "Application status updated successfully",
        "application_id": result.id,
        "status": result.status
    }
