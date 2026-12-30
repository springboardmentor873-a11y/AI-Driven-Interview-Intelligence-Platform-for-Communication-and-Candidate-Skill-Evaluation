"""API endpoints for candidate resume management and AI-powered mock interviews."""

import uuid
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini import GeminiService
from app.auth.dependencies import AuthContext, get_auth_context
from app.candidate import (
    analytics_service,
    document_service,
    parser_service,
    pdf_report_service,
    repository,
    scoring_engine,
    speech_service,
    storage_service,
    vision_service,
)
from app.candidate.schemas import (
    AudioTranscriptionResponse,
    CandidateAnalyticsResponse,
    CandidateStats,
    InterviewAnswerRequest,
    InterviewCreateRequest,
    InterviewGenerateRequest,
    InterviewRead,
    InterviewSubmitRequest,
    MonitoringConsentRequest,
    MonitoringConsentResponse,
    RecruiterAccessRequestResponse,
    ResumeRead,
    ResumeUploadRequest,
    VideoFrameAnalyzeResponse,
)
from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.notifications import repository as notif_repo
from app.notifications import service as notif_service
from app.users.models import RoleName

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


@router.get(
    "/analytics",
    response_model=CandidateAnalyticsResponse,
    summary="Get comprehensive PostgreSQL-backed candidate analytics and trends",
)
async def get_candidate_analytics(
    auth: Auth,
    db: DB,
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
    difficulty: Annotated[str | None, Query(max_length=30)] = None,
) -> CandidateAnalyticsResponse:
    data = await analytics_service.compute_candidate_analytics(
        db,
        auth.user.id,
        days=days,
        category=category,
        difficulty=difficulty,
    )
    return CandidateAnalyticsResponse(**data)


@router.post(
    "/recruiter-request",
    response_model=RecruiterAccessRequestResponse,
    summary="Submit a genuine request for recruiter workspace approval",
)
async def request_recruiter_approval(auth: Auth, db: DB) -> RecruiterAccessRequestResponse:
    user = auth.user
    role_names = {r.name for r in user.roles}
    if RoleName.RECRUITER.value in role_names or RoleName.ADMIN.value in role_names:
        return RecruiterAccessRequestResponse(
            recruiter_approval_requested=False,
            already_approved=True,
            message="Your account already holds recruiter access.",
        )
    if not user.recruiter_approval_requested:
        user.recruiter_approval_requested = True
        user.recruiter_requested_at = utcnow()
        await db.commit()
    return RecruiterAccessRequestResponse(
        recruiter_approval_requested=True,
        already_approved=False,
        message="Your recruiter access request is pending administrator review.",
    )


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
async def download_resume_file(
    resume_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> Response:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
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
    file: Annotated[UploadFile, File()],
    auth: Auth = None,
    db: DB = None,
    settings: AppSettings = None,
) -> ResumeRead:
    gemini = _get_gemini_service(settings)
    storage = storage_service.get_storage_backend(settings)

    try:
        file_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded file: {exc}",
        ) from exc

    orig_filename = file.filename or "resume.pdf"
    try:
        safe_filename, file_size, content_type, ext = document_service.prepare_upload_metadata(
            file_bytes=file_bytes,
            filename=orig_filename,
            max_size_mb=settings.max_resume_file_size_mb,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)
        ) from val_err

    object_uuid = uuid.uuid4()
    try:
        storage_path = await storage.save_file(
            user_id=auth.user.id,
            resume_id=object_uuid,
            ext=ext,
            file_bytes=file_bytes,
            content_type=content_type,
        )
    except storage_service.StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    try:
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

        # Extract text directly in memory (zero local temp dependency in cloud mode)
        raw_text, extract_status, error_message = document_service.extract_text_from_bytes(
            file_bytes, safe_filename
        )

        if extract_status == "parsed" and raw_text:
            parsed_data = parser_service.parse_resume_text(raw_text)
            extracted_skills = parsed_data.get("all_skills", [])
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
    except Exception:
        await storage.delete_file(storage_path)
        raise

    return ResumeRead.model_validate(resume)


@router.put(
    "/resumes/{resume_id}/file",
    response_model=ResumeRead,
    summary="Replace an existing stored PDF or DOCX resume atomically",
)
async def replace_resume_file(
    resume_id: uuid.UUID,
    file: Annotated[UploadFile, File()],
    auth: Auth = None,
    db: DB = None,
    settings: AppSettings = None,
) -> ResumeRead:
    existing = await repository.get_resume(db, resume_id, auth.user.id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    gemini = _get_gemini_service(settings)
    storage = storage_service.get_storage_backend(settings)

    try:
        file_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded file: {exc}",
        ) from exc

    orig_filename = file.filename or "resume.pdf"
    try:
        safe_filename, file_size, content_type, ext = document_service.prepare_upload_metadata(
            file_bytes=file_bytes,
            filename=orig_filename,
            max_size_mb=settings.max_resume_file_size_mb,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)
        ) from val_err

    new_object_id = uuid.uuid4()
    try:
        new_storage_path = await storage.save_file(
            user_id=auth.user.id,
            resume_id=new_object_id,
            ext=ext,
            file_bytes=file_bytes,
            content_type=content_type,
        )
    except storage_service.StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    old_storage_path = existing.storage_path
    try:
        raw_text, extract_status, error_message = document_service.extract_text_from_bytes(
            file_bytes, safe_filename
        )
        if extract_status == "parsed" and raw_text:
            parsed_data = parser_service.parse_resume_text(raw_text)
            extracted_skills = parsed_data.get("all_skills", [])
            analysis = await gemini.analyze_resume(raw_text, parsed_data)
            next_status = "parsed"
            next_err = None
        else:
            parsed_data = None
            extracted_skills = None
            analysis = None
            next_status = extract_status
            next_err = error_message

        updated = await repository.update_resume_data(
            db,
            resume_id=resume_id,
            user_id=auth.user.id,
            raw_text=raw_text,
            parsed_data=parsed_data,
            extracted_skills=extracted_skills,
            analysis=analysis,
            status=next_status,
            error_message=next_err,
            filename=safe_filename,
            file_size=file_size,
            content_type=content_type,
            storage_path=new_storage_path,
        )
    except Exception:
        await storage.delete_file(new_storage_path)
        raise

    if old_storage_path and old_storage_path != new_storage_path:
        await storage.delete_file(old_storage_path)

    return ResumeRead.model_validate(updated)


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
async def delete_resume(
    resume_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> None:
    resume = await repository.get_resume(db, resume_id, auth.user.id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    storage = storage_service.get_storage_backend(settings)
    if resume.storage_path:
        try:
            await storage.delete_file(resume.storage_path, strict=True)
        except storage_service.StorageError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc

    deleted, _ = await repository.delete_resume(db, resume_id, auth.user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")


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
    "/interviews/{interview_id}",
    response_model=InterviewRead,
    summary="Get interview session details",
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
    "/interviews/{interview_id}/consent",
    response_model=MonitoringConsentResponse,
    summary="Grant or revoke audio and video monitoring consent for an interview session",
)
async def update_monitoring_consent(
    interview_id: uuid.UUID,
    body: MonitoringConsentRequest,
    auth: Auth,
    db: DB,
) -> MonitoringConsentResponse:
    existing = await repository.get_interview(db, interview_id, auth.user.id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    if existing.status == "completed" and body.consented:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot enable monitoring on a completed interview session.",
        )

    session = await repository.update_monitoring_consent(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        consented=body.consented,
    )
    assert session is not None  # noqa: S101
    return MonitoringConsentResponse(
        interview_id=session.id,
        monitoring_consent=session.monitoring_consent,
        consent_granted_at=session.consent_granted_at,
        consent_revoked_at=session.consent_revoked_at,
        monitoring_status=session.monitoring_status,
    )


@router.post(
    "/interviews/{interview_id}/audio",
    response_model=AudioTranscriptionResponse,
    summary="Upload and transcribe recorded question audio without overwriting typed answers",
)
async def upload_question_audio(
    interview_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
    question_index: Annotated[int, Form(ge=0, le=50)],
    file: Annotated[UploadFile, File()],
    duration_seconds: Annotated[int, Form(ge=0)] = 0,
) -> AudioTranscriptionResponse:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    if session.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview session is already completed.",
        )
    if not session.monitoring_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit monitoring consent is required before uploading interview audio.",
        )

    questions = session.questions or []
    if question_index >= len(questions):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question index is out of range for this interview session.",
        )

    try:
        audio_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded audio: {exc}",
        ) from exc

    q_text = questions[question_index].get("question_text", "")
    gemini = _get_gemini_service(settings)

    try:
        q_result = await speech_service.process_question_audio(
            gemini=gemini,
            audio_bytes=audio_bytes,
            content_type=file.content_type,
            duration_seconds=duration_seconds,
            question_text=q_text,
            job_role=session.job_role,
            max_size_mb=settings.max_audio_file_size_mb,
            max_duration_seconds=settings.max_audio_duration_seconds,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)
        ) from val_err

    aggregated = speech_service.aggregate_session_speech_metrics(
        session.speech_metrics, question_index, q_result
    )
    await repository.save_question_audio_analysis(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        question_index=question_index,
        question_result=q_result,
        aggregated_speech_metrics=aggregated,
    )

    return AudioTranscriptionResponse(
        interview_id=session.id,
        question_index=question_index,
        transcription_status=q_result["transcription_status"],
        audio_transcript=q_result.get("audio_transcript"),
        audio_duration_seconds=q_result.get("audio_duration_seconds", 0),
        filler_analysis=q_result.get("filler_analysis"),
        communication_metrics=q_result.get("communication_analysis"),
        pronunciation_status="unavailable",
        message=q_result.get("error_message"),
        speech_metrics=aggregated,
    )


@router.post(
    "/interviews/{interview_id}/video-frames",
    response_model=VideoFrameAnalyzeResponse,
    summary="Analyze sampled webcam frame in memory for eye contact and facial engagement",
)
async def analyze_interview_video_frame(
    interview_id: uuid.UUID,
    auth: Auth,
    db: DB,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
) -> VideoFrameAnalyzeResponse:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    if session.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview session is already completed.",
        )
    if not session.monitoring_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit monitoring consent is required before analyzing webcam frames.",
        )

    try:
        frame_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded frame: {exc}",
        ) from exc

    try:
        frame_res = await vision_service.analyze_video_frame(
            frame_bytes,
            model_path=settings.face_landmarker_model_path,
            max_size_mb=settings.max_video_frame_size_mb,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)
        ) from val_err

    aggregated_vision = vision_service.aggregate_session_vision_metrics(
        session.vision_metrics, frame_res
    )
    await repository.save_video_frame_metrics(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        aggregated_vision_metrics=aggregated_vision,
    )

    return VideoFrameAnalyzeResponse(
        interview_id=session.id,
        monitoring_status=session.monitoring_status,
        frame_status=frame_res["frame_status"],
        face_detected=frame_res["face_detected"],
        face_count=frame_res["face_count"],
        lighting_status=frame_res["lighting_status"],
        eye_contact_in_frame=frame_res.get("eye_contact_in_frame"),
        observable_expression=frame_res.get("observable_expression"),
        vision_metrics=aggregated_vision,
    )


@router.post(
    "/interviews/{interview_id}/submit",
    response_model=InterviewRead,
    summary="Submit and complete interview session with AI evaluation",
)
async def submit_interview(
    interview_id: uuid.UUID,
    body: InterviewSubmitRequest,
    request: Request,
    auth: Auth,
    db: DB,
    settings: AppSettings,
) -> InterviewRead:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )

    # Idempotent protection against duplicate submit requests
    if (
        session.status == "completed"
        and session.evaluation_status == "completed"
        and session.evaluation is not None
    ):
        return InterviewRead.model_validate(session)

    # Fetch candidate resume context for personalization
    resume = await repository.get_latest_resume(db, auth.user.id)
    resume_context = resume.parsed_data if resume and resume.parsed_data else None

    questions = session.questions or []
    canonical_responses = scoring_engine.build_canonical_responses(
        questions, session.responses or []
    )

    # Perform evaluation using Gemini AI or structured heuristic engine
    gemini = _get_gemini_service(settings)
    try:
        base_evaluation = await gemini.evaluate_interview_answers(
            job_role=session.job_role,
            category=session.category,
            difficulty=session.difficulty,
            questions=questions,
            responses=canonical_responses,
            resume_context=resume_context,
        )
        evaluation = scoring_engine.compute_weighted_assessment(
            questions=questions,
            canonical_responses=canonical_responses,
            base_evaluation=base_evaluation,
            speech_metrics=session.speech_metrics,
            vision_metrics=session.vision_metrics,
        )
        score = evaluation.get("overall_score")
        eval_status = "completed"
    except Exception:
        evaluation = {
            "summary": (
                "Feedback could not be finalized automatically. "
                "Your answers remain saved—click 'Refresh Assessment' to retry."
            ),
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
    email_sender = getattr(request.app.state, "email_sender", None)
    if updated_session is not None:
        if eval_status == "completed":
            score_note = (
                f" Score: {score}%."
                if score is not None
                else " No answers were recorded to score."
            )
            await notif_service.emit_notification(
                db,
                user_id=auth.user.id,
                kind="assessment_completed",
                title=f"Assessment Ready: {updated_session.job_role}",
                message=(
                    f"Your {updated_session.difficulty} {updated_session.category} assessment "
                    f"for {updated_session.job_role} has been finalized.{score_note}"
                ),
                link_url=f"/app/report?id={updated_session.id}",
                dedupe_key=f"assessment_completed:{updated_session.id}",
                metadata_json={"interview_id": str(updated_session.id), "score": score},
                email_sender=email_sender,
                to_email=auth.user.email,
                frontend_url=settings.frontend_url,
            )
        else:
            await notif_service.emit_notification(
                db,
                user_id=auth.user.id,
                kind="evaluation_failed",
                title=f"Assessment Retry Needed: {updated_session.job_role}",
                message=(
                    f"Your answers for {updated_session.job_role} are saved, but automated "
                    "evaluation did not finish. Open the report to retry safely."
                ),
                link_url=f"/app/report?id={updated_session.id}",
                dedupe_key=f"evaluation_failed:{updated_session.id}",
                metadata_json={"interview_id": str(updated_session.id)},
                email_sender=email_sender,
                to_email=auth.user.email,
                frontend_url=settings.frontend_url,
            )
    return InterviewRead.model_validate(updated_session)


@router.post(
    "/interviews/{interview_id}/evaluate",
    response_model=InterviewRead,
    summary="Trigger or re-try AI evaluation on an interview session",
)
async def evaluate_interview(
    interview_id: uuid.UUID,
    request: Request,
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

    questions = session.questions or []
    canonical_responses = scoring_engine.build_canonical_responses(
        questions, session.responses or []
    )

    gemini = _get_gemini_service(settings)
    try:
        base_evaluation = await gemini.evaluate_interview_answers(
            job_role=session.job_role,
            category=session.category,
            difficulty=session.difficulty,
            questions=questions,
            responses=canonical_responses,
            resume_context=resume_context,
        )
        evaluation = scoring_engine.compute_weighted_assessment(
            questions=questions,
            canonical_responses=canonical_responses,
            base_evaluation=base_evaluation,
            speech_metrics=session.speech_metrics,
            vision_metrics=session.vision_metrics,
        )
        score = evaluation.get("overall_score")
    except Exception as exc:
        failed_evaluation = {
            "summary": (
                "Feedback could not be generated automatically. "
                "Your answers remain saved and can be evaluated cleanly by retrying."
            ),
            "overall_score": None,
            "status": "failed",
        }
        await repository.save_interview_evaluation(
            db,
            interview_id=interview_id,
            user_id=auth.user.id,
            evaluation=failed_evaluation,
            score=None,
            evaluation_status="failed",
        )
        email_sender = getattr(request.app.state, "email_sender", None)
        await notif_service.emit_notification(
            db,
            user_id=auth.user.id,
            kind="evaluation_failed",
            title=f"Assessment Retry Needed: {session.job_role}",
            message=(
                f"Your answers for {session.job_role} remain saved, but feedback "
                "generation failed. Open the report to retry evaluation."
            ),
            link_url=f"/app/report?id={session.id}",
            dedupe_key=f"evaluation_failed:{session.id}",
            metadata_json={"interview_id": str(session.id)},
            email_sender=email_sender,
            to_email=auth.user.email,
            frontend_url=settings.frontend_url,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Evaluation service is temporarily unavailable. "
                "Your answers are saved—please retry."
            ),
        ) from exc

    updated = await repository.save_interview_evaluation(
        db,
        interview_id=interview_id,
        user_id=auth.user.id,
        evaluation=evaluation,
        score=score,
        evaluation_status="completed",
    )
    if updated is not None:
        await notif_repo.mark_by_dedupe_key_read(
            db, auth.user.id, f"evaluation_failed:{updated.id}"
        )
        email_sender = getattr(request.app.state, "email_sender", None)
        score_note = (
            f" Score: {score}%." if score is not None else " No answers were recorded to score."
        )
        await notif_service.emit_notification(
            db,
            user_id=auth.user.id,
            kind="assessment_completed",
            title=f"Assessment Ready: {updated.job_role}",
            message=(
                f"Your {updated.difficulty} {updated.category} assessment "
                f"for {updated.job_role} is ready.{score_note}"
            ),
            link_url=f"/app/report?id={updated.id}",
            dedupe_key=f"assessment_completed:{updated.id}",
            metadata_json={"interview_id": str(updated.id), "score": score},
            email_sender=email_sender,
            to_email=auth.user.email,
            frontend_url=settings.frontend_url,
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


@router.get(
    "/interviews/{interview_id}/report/pdf",
    summary="Download formatted A4 PDF assessment report",
)
async def download_interview_report_pdf(
    interview_id: uuid.UUID,
    auth: Auth,
    db: DB,
) -> Response:
    session = await repository.get_interview(db, interview_id, auth.user.id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found"
        )
    pdf_bytes = pdf_report_service.generate_assessment_pdf(
        session, candidate_name=auth.user.full_name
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
