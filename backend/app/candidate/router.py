"""API endpoints for candidate resume management and AI-powered mock interviews."""

import os
from pathlib import Path
from typing import Annotated, Any
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini import GeminiService
from app.auth.dependencies import AuthContext, get_auth_context
from app.candidate import document_service, parser_service, repository
from app.candidate.schemas import (
    CandidateStats,
    InterviewAnswerRequest,
    InterviewCreateRequest,
    InterviewGenerateRequest,
    InterviewRead,
    InterviewSubmitRequest,
    ResumeRead,
    ResumeUploadRequest,
)
from app.core.config import Settings, get_settings
from app.db.session import get_session


router = APIRouter(
    prefix="/candidate",
    tags=["candidate"],
    responses={
        401: {"description": "Missing, invalid or expired credentials"},
    },
)

DB = Annotated[AsyncSession, Depends(get_session)]
Auth = Annotated[AuthContext, Depends(get_auth_context)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _get_gemini_service(settings: AppSettings) -> GeminiService:
    return GeminiService(settings=settings)


# --------------------------------------------------------------------------- Dashboard Stats


@router.get("/stats", response_model=CandidateStats, summary="Get candidate dashboard statistics")
async def get_stats(auth: Auth, db: DB) -> CandidateStats:
    stats = await repository.get_candidate_stats(db, auth.user.id)
    return CandidateStats(**stats)


# --------------------------------------------------------------------------- Resumes


@router.get("/resumes", response_model=list[ResumeRead], summary="List candidate resumes")
async def list_resumes(auth: Auth, db: DB) -> list[ResumeRead]:
    items = await repository.list_resumes(db, auth.user.id)
    return [ResumeRead.model_validate(r) for r in items]


@router.get("/resumes/{resume_id}", response_model=ResumeRead, summary="Get single resume details")
async def get_resume(resume_id: uuid.UUID, auth: Auth, db: DB) -> ResumeRead:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return ResumeRead.model_validate(resume)


@router.get("/resumes/{resume_id}/file", summary="Download or view original resume file")
async def download_resume_file(resume_id: uuid.UUID, auth: Auth, db: DB) -> FileResponse:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
    if not resume or not resume.storage_path or not Path(resume.storage_path).is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume file not found on storage"
        )
    return FileResponse(
        path=resume.storage_path,
        filename=resume.filename,
        media_type=resume.content_type,
    )


@router.get("/resumes/{resume_id}/parsed", summary="Get extracted structured resume data")
async def get_parsed_resume(resume_id: uuid.UUID, auth: Auth, db: DB) -> dict[str, Any]:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return {
        "resume_id": str(resume.id),
        "filename": resume.filename,
        "status": resume.status,
        "parsed_data": resume.parsed_data or {},
        "extracted_skills": resume.extracted_skills or [],
        "error_message": resume.error_message,
    }


@router.get("/resumes/{resume_id}/analysis", summary="Get AI candidate profile analysis")
async def get_resume_analysis(
    resume_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> dict[str, Any]:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    gemini = _get_gemini_service(settings)

    # If analysis already exists and is complete, return it
    if resume.analysis and resume.analysis.get("status") == "verified_live_ai":
        return resume.analysis

    # Otherwise run analysis on existing parsed data
    if resume.parsed_data:
        analysis = await gemini.analyze_resume(resume.raw_text or "", resume.parsed_data)
        await repository.update_resume_data(
            db,
            resume_id=resume.id,
            user_id=auth.user.id,
            raw_text=resume.raw_text,
            parsed_data=resume.parsed_data,
            extracted_skills=resume.extracted_skills,
            analysis=analysis,
            status=resume.status,
            error_message=resume.error_message,
        )
        return analysis

    return resume.analysis or {
        "status": "pending",
        "message": "Resume parsing is pending or failed. Upload a valid document.",
    }


@router.post(
    "/resumes/upload",
    response_model=ResumeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and process real PDF or DOCX resume",
)
async def upload_resume(
    file: UploadFile = File(...),
    auth: Auth = None,
    db: DB = None,
    settings: AppSettings = None,
) -> ResumeRead:
    gemini = _get_gemini_service(settings)

    try:
        file_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded file: {exc}",
        )

    resume_id = uuid.uuid4()
    orig_filename = file.filename or "resume.pdf"

    try:
        storage_path, safe_filename, file_size, content_type = (
            document_service.save_uploaded_document(
                file_bytes=file_bytes,
                filename=orig_filename,
                user_id=auth.user.id,
                resume_id=resume_id,
                base_upload_dir=settings.resume_upload_dir,
                max_size_mb=settings.max_resume_file_size_mb,
            )
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)
        )

    # Create initial database record
    resume = await repository.create_resume(
        db,
        user_id=auth.user.id,
        filename=safe_filename,
        file_size=file_size,
        content_type=content_type,
        storage_path=storage_path,
        status="uploaded_pending_parsing",
    )

    # Extract text from file
    raw_text, extract_status, error_message = document_service.extract_text_from_file(
        storage_path, safe_filename
    )

    if extract_status == "parsed" and raw_text:
        # Extract structured information
        parsed_data = parser_service.parse_resume_text(raw_text)
        extracted_skills = parsed_data.get("all_skills", [])

        # Run AI candidate profile analysis
        analysis = await gemini.analyze_resume(raw_text, parsed_data)

        resume = await repository.update_resume_data(
            db,
            resume_id=resume.id,
            user_id=auth.user.id,
            raw_text=raw_text,
            parsed_data=parsed_data,
            extracted_skills=extracted_skills,
            analysis=analysis,
            status="parsed",
            error_message=None,
        )
    else:
        # Document had extraction issues (scanned OCR needed or corrupted)
        resume = await repository.update_resume_data(
            db,
            resume_id=resume.id,
            user_id=auth.user.id,
            raw_text=raw_text,
            parsed_data=None,
            extracted_skills=None,
            analysis=None,
            status=extract_status,
            error_message=error_message,
        )

    return ResumeRead.model_validate(resume)


@router.post(
    "/resumes",
    response_model=ResumeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Record uploaded resume metadata (legacy)",
)
async def create_resume_legacy(body: ResumeUploadRequest, auth: Auth, db: DB) -> ResumeRead:
    resume = await repository.create_resume(
        db,
        user_id=auth.user.id,
        filename=body.filename,
        file_size=body.file_size,
        content_type=body.content_type,
    )
    return ResumeRead.model_validate(resume)


@router.delete(
    "/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete resume"
)
async def delete_resume(resume_id: uuid.UUID, auth: Auth, db: DB) -> None:
    deleted, storage_path = await repository.delete_resume(db, resume_id, auth.user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if storage_path:
        document_service.delete_stored_document(storage_path)


# --------------------------------------------------------------------------- Interviews


@router.post(
    "/interviews/generate",
    response_model=InterviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generate personalized AI interview questions and start session",
)
async def generate_interview(
    body: InterviewGenerateRequest,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> InterviewRead:
    gemini = _get_gemini_service(settings)

    # Load candidate resume for personalization
    resume = None
    if body.resume_id:
        resume = await repository.get_resume(db, body.resume_id, auth.user.id)
    if not resume:
        resume = await repository.get_latest_resume(db, auth.user.id)

    resume_context = resume.parsed_data if resume and resume.parsed_data else None

    # Generate questions through Gemini (or dynamic heuristic synthesizer)
    questions = await gemini.generate_interview_questions(
        job_role=body.job_role,
        category=body.category,
        difficulty=body.difficulty,
        question_count=body.question_count,
        resume_context=resume_context,
    )

    # Create interview session in PostgreSQL
    session = await repository.create_interview_session(
        db,
        user_id=auth.user.id,
        job_role=body.job_role,
        category=body.category,
        difficulty=body.difficulty,
        question_count=len(questions),
        questions=questions,
    )

    return InterviewRead.model_validate(session)


@router.get("/interviews", response_model=list[InterviewRead], summary="List candidate interviews")
async def list_interviews(
    auth: Auth,
    db: DB,
    status: Annotated[str | None, Query(description="Filter by session status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[InterviewRead]:
    items = await repository.list_interviews(
        db, auth.user.id, limit=limit, offset=offset, status=status
    )
    return [InterviewRead.model_validate(i) for i in items]


@router.get(
    "/interviews/{interview_id}", response_model=InterviewRead, summary="Get interview session details"
)
async def get_interview(interview_id: uuid.UUID, auth: Auth, db: DB) -> InterviewRead:
    item = await repository.get_interview(db, interview_id, auth.user.id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
    return InterviewRead.model_validate(item)


@router.post(
    "/interviews/{interview_id}/answers",
    response_model=InterviewRead,
    summary="Save question answer during active interview",
)
async def save_answer(
    interview_id: uuid.UUID,
    body: InterviewAnswerRequest,
    auth: Auth,
    db: DB,
) -> InterviewRead:
    session = await repository.save_interview_answer(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        question_index=body.question_index,
        answer=body.answer,
        duration_seconds=body.duration_seconds,
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    return InterviewRead.model_validate(session)


@router.post(
    "/interviews/{interview_id}/submit",
    response_model=InterviewRead,
    summary="Submit and complete interview session with AI evaluation",
)
async def submit_interview(
    interview_id: uuid.UUID,
    body: InterviewSubmitRequest,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> InterviewRead:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )

    # Fetch candidate resume context for personalization
    resume = await repository.get_latest_resume(db, auth.user.id)
    resume_context = resume.parsed_data if resume and resume.parsed_data else None

    # Perform evaluation using Gemini AI or structured heuristic engine
    gemini = _get_gemini_service(settings)
    try:
        evaluation = await gemini.evaluate_interview_answers(
            job_role=session.job_role,
            category=session.category,
            difficulty=session.difficulty,
            questions=session.questions or [],
            responses=session.responses or [],
            resume_context=resume_context,
        )
        score = evaluation.get("overall_score")
        eval_status = "completed"
    except Exception as exc:
        evaluation = {
            "error": str(exc),
            "summary": "Evaluation could not be finalized. Please click 'Retry Evaluation' to re-run assessment.",
            "overall_score": None,
            "status": "failed",
        }
        score = None
        eval_status = "failed"

    updated_session = await repository.submit_interview(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        duration_seconds=body.duration_seconds,
        notes=body.notes,
        evaluation=evaluation,
        evaluation_status=eval_status,
        score=score,
    )
    return InterviewRead.model_validate(updated_session)


@router.post(
    "/interviews/{interview_id}/evaluate",
    response_model=InterviewRead,
    summary="Trigger or re-try AI evaluation on an interview session",
)
async def evaluate_interview(
    interview_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> InterviewRead:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )

    resume = await repository.get_latest_resume(db, auth.user.id)
    resume_context = resume.parsed_data if resume and resume.parsed_data else None

    gemini = _get_gemini_service(settings)
    evaluation = await gemini.evaluate_interview_answers(
        job_role=session.job_role,
        category=session.category,
        difficulty=session.difficulty,
        questions=session.questions or [],
        responses=session.responses or [],
        resume_context=resume_context,
    )
    score = evaluation.get("overall_score")

    updated = await repository.save_interview_evaluation(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        evaluation=evaluation,
        score=score,
        evaluation_status="completed",
    )
    return InterviewRead.model_validate(updated)


@router.get(
    "/interviews/{interview_id}/evaluation",
    summary="Get detailed evaluation of interview session",
)
async def get_interview_evaluation(
    interview_id: uuid.UUID,
    auth: Auth,
    db: DB,
) -> dict[str, Any]:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    return {
        "interview_id": str(session.id),
        "job_role": session.job_role,
        "category": session.category,
        "difficulty": session.difficulty,
        "score": session.score,
        "evaluation_status": session.evaluation_status,
        "evaluated_at": session.evaluated_at.isoformat() if session.evaluated_at else None,
        "evaluation": session.evaluation,
    }


@router.post(
    "/interviews",
    response_model=InterviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="Record completed mock interview (legacy)",
)
async def create_interview_legacy(
    body: InterviewCreateRequest, auth: Auth, db: DB
) -> InterviewRead:
    serialized_responses = [r.model_dump() for r in body.responses]
    interview = await repository.create_interview(
        db,
        user_id=auth.user.id,
        category=body.category,
        difficulty=body.difficulty,
        question_count=body.question_count,
        duration_seconds=body.duration_seconds,
        responses=serialized_responses,
        score=body.score,
        notes=body.notes,
        job_role=body.job_role,
    )
    return InterviewRead.model_validate(interview)
