import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, require_recruiter_oversight
from app.candidate import document_service, pdf_report_service, storage_service
from app.candidate.schemas import InterviewRead, ResumeRead
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.recruiter import repository
from app.recruiter.schemas import (
    CandidateDetail,
    CandidatePage,
    CandidateSummary,
    RecruiterAnalyticsResponse,
    RecruiterStats,
)
from app.users.models import UserStatus

router = APIRouter(
    prefix="/recruiter",
    tags=["recruiter"],
    dependencies=[Depends(require_recruiter_oversight)],
    responses={
        401: {"description": "Missing, invalid or expired credentials"},
        403: {"description": "Authenticated, but lacks recruiter or admin oversight role"},
    },
)

DB = Annotated[AsyncSession, Depends(get_session)]
Actor = Annotated[AuthContext, Depends(require_recruiter_oversight)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.get("/stats", response_model=RecruiterStats, summary="Recruiter platform metrics")
async def get_stats(db: DB) -> RecruiterStats:
    stats = await repository.get_recruiter_stats(db)
    return RecruiterStats(**stats)


@router.get(
    "/analytics",
    response_model=RecruiterAnalyticsResponse,
    summary="Recruiter talent pool analytics and comparable technical competency benchmarks",
)
async def get_analytics(
    db: DB,
    category: Annotated[str | None, Query(max_length=50)] = None,
    difficulty: Annotated[str | None, Query(max_length=30)] = None,
    min_score: Annotated[int | None, Query(ge=0, le=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> RecruiterAnalyticsResponse:
    data = await repository.get_recruiter_analytics(
        db,
        category=category,
        difficulty=difficulty,
        min_score=min_score,
        limit=limit,
    )
    return RecruiterAnalyticsResponse(**data)


@router.get("/candidates", response_model=CandidatePage, summary="Discover and list candidates")
async def list_candidates(
    db: DB,
    q: Annotated[str | None, Query(max_length=100, description="Search name or email")] = None,
    status_filter: Annotated[UserStatus | None, Query(alias="status")] = None,
    min_score: Annotated[int | None, Query(ge=0, le=100)] = None,
    has_completed_interview: Annotated[bool | None, Query()] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
    difficulty: Annotated[str | None, Query(max_length=30)] = None,
    sort_by: Literal["recent", "score_desc", "score_asc", "interviews_desc"] = "recent",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CandidatePage:
    items, total = await repository.list_candidates(
        db,
        q=q,
        status=status_filter,
        min_score=min_score,
        has_completed_interview=has_completed_interview,
        category=category,
        difficulty=difficulty,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )
    return CandidatePage(
        items=[CandidateSummary(**item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/candidates/{candidate_id}",
    response_model=CandidateDetail,
    summary="Get candidate profile, resumes, and assessments",
)
async def get_candidate(candidate_id: uuid.UUID, db: DB) -> CandidateDetail:
    candidate = await repository.get_candidate_detail(db, candidate_id)
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")

    return CandidateDetail(
        id=candidate["id"],
        email=candidate["email"],
        full_name=candidate["full_name"],
        status=candidate["status"],
        created_at=candidate["created_at"],
        roles=candidate["roles"],
        resumes=[ResumeRead.model_validate(r) for r in candidate["resumes"]],
        interviews=[InterviewRead.model_validate(i) for i in candidate["interviews"]],
    )


@router.get(
    "/candidates/{candidate_id}/interviews/{interview_id}/report/pdf",
    summary="Download formatted A4 PDF assessment report for a candidate interview",
)
async def download_candidate_interview_report_pdf(
    candidate_id: uuid.UUID,
    interview_id: uuid.UUID,
    db: DB,
) -> Response:
    candidate = await repository.get_candidate_detail(db, candidate_id)
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")

    session = next((iv for iv in candidate["interviews"] if iv.id == interview_id), None)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )

    pdf_bytes = pdf_report_service.generate_assessment_pdf(
        session, candidate_name=candidate["full_name"]
    )
    filename = pdf_report_service.build_safe_report_filename(
        session.job_role, session.submitted_at or session.created_at
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/candidates/{candidate_id}/resumes/{resume_id}/file",
    summary="Download stored resume file for an authorized candidate",
)
async def download_candidate_resume_file(
    candidate_id: uuid.UUID,
    resume_id: uuid.UUID,
    db: DB,
    settings: AppSettings,
) -> Response:
    candidate = await repository.get_candidate_detail(db, candidate_id)
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")

    resume = next((r for r in candidate["resumes"] if r.id == resume_id), None)
    if not resume or not resume.storage_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume file not found on storage"
        )

    storage = storage_service.get_storage_backend(settings)
    try:
        file_bytes = await storage.download_file(resume.storage_path)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume file not found on storage"
        ) from exc
    except storage_service.StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    safe_name = document_service.sanitize_filename(resume.filename)
    return Response(
        content=file_bytes,
        media_type=resume.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
