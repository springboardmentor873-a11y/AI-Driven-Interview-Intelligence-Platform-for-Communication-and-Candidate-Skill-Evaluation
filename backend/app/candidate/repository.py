"""Database repository layer for candidate resumes and mock interviews."""

from datetime import datetime
import uuid
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.candidate.models import InterviewSession, Resume
from app.core.clock import utcnow


async def list_interviews(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
) -> list[InterviewSession]:
    stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id)
    )
    if status:
        stmt = stmt.where(InterviewSession.status == status)

    stmt = stmt.order_by(InterviewSession.created_at.desc()).limit(limit).offset(offset)
    return list((await db.execute(stmt)).scalars())


async def get_interview(
    db: AsyncSession, interview_id: uuid.UUID, user_id: uuid.UUID
) -> InterviewSession | None:
    stmt = select(InterviewSession).where(
        InterviewSession.id == interview_id, InterviewSession.user_id == user_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def create_interview_session(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    job_role: str,
    category: str,
    difficulty: str,
    question_count: int,
    questions: list[dict[str, Any]],
) -> InterviewSession:
    # Initialize empty responses array matching questions count
    initial_responses = [
        {
            "question_order": q.get("question_order", i + 1),
            "question": q.get("question_text", ""),
            "answer": "",
            "duration_seconds": 0,
            "related_skill_or_topic": q.get("related_skill_or_topic"),
            "saved_at": None,
        }
        for i, q in enumerate(questions)
    ]

    session = InterviewSession(
        user_id=user_id,
        job_role=job_role,
        category=category,
        difficulty=difficulty,
        question_count=question_count,
        duration_seconds=0,
        current_question_index=0,
        questions=questions,
        responses=initial_responses,
        status="in_progress",
        score=None,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def save_interview_answer(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    question_index: int,
    answer: str,
    duration_seconds: int = 0,
) -> InterviewSession | None:
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    responses = list(session.responses or [])
    # Ensure list is large enough
    while len(responses) <= question_index:
        responses.append({
            "question_order": len(responses) + 1,
            "question": "",
            "answer": "",
            "duration_seconds": 0,
            "saved_at": None,
        })

    resp = dict(responses[question_index])
    resp["answer"] = answer
    resp.setdefault("audio_transcript", None)
    resp["duration_seconds"] = duration_seconds
    resp["saved_at"] = utcnow().isoformat()
    responses[question_index] = resp

    session.responses = responses
    session.current_question_index = question_index
    if duration_seconds > session.duration_seconds:
        session.duration_seconds = duration_seconds

    session.updated_at = utcnow()
    await db.commit()
    await db.refresh(session)
    return session


async def update_monitoring_consent(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    consented: bool,
) -> InterviewSession | None:
    """Grant or revoke audio/video monitoring consent without altering saved answers."""
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    now = utcnow()
    session.monitoring_consent = consented
    if consented:
        session.consent_granted_at = now
        session.consent_revoked_at = None
        session.monitoring_status = "active"
    else:
        session.consent_revoked_at = now
        session.monitoring_status = "revoked"

    session.updated_at = now
    await db.commit()
    await db.refresh(session)
    return session


async def save_question_audio_analysis(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    question_index: int,
    question_result: dict[str, Any],
    aggregated_speech_metrics: dict[str, Any],
) -> InterviewSession | None:
    """Persist spoken transcript separately from typed answer along with speech_metrics."""
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    responses = list(session.responses or [])
    while len(responses) <= question_index:
        responses.append({
            "question_order": len(responses) + 1,
            "question": "",
            "answer": "",
            "audio_transcript": None,
            "duration_seconds": 0,
            "audio_duration_seconds": 0,
            "saved_at": None,
        })

    resp = dict(responses[question_index])
    # Never overwrite candidate's manually typed answer
    if question_result.get("audio_transcript") is not None:
        resp["audio_transcript"] = question_result["audio_transcript"]
    resp["audio_duration_seconds"] = question_result.get("audio_duration_seconds", 0)
    resp["transcription_status"] = question_result.get("transcription_status")
    resp["audio_recorded_at"] = question_result.get("recorded_at")
    responses[question_index] = resp

    session.responses = responses
    session.speech_metrics = aggregated_speech_metrics
    session.current_question_index = question_index
    session.updated_at = utcnow()

    await db.commit()
    await db.refresh(session)
    return session


async def save_video_frame_metrics(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    aggregated_vision_metrics: dict[str, Any],
) -> InterviewSession | None:
    """Persist aggregated non-raw facial engagement and eye-contact metrics."""
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    session.vision_metrics = aggregated_vision_metrics
    session.updated_at = utcnow()

    await db.commit()
    await db.refresh(session)
    return session


async def submit_interview(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    duration_seconds: int = 0,
    notes: str | None = None,
    evaluation: dict[str, Any] | None = None,
    evaluation_status: str = "completed",
    score: int | None = None,
) -> InterviewSession | None:
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    session.status = "completed"
    session.score = score
    session.evaluation = evaluation
    session.evaluation_status = evaluation_status
    session.evaluated_at = utcnow() if evaluation else None
    if duration_seconds > 0:
        session.duration_seconds = max(duration_seconds, session.duration_seconds)
    if notes:
        session.notes = notes
    if not session.submitted_at:
        session.submitted_at = utcnow()
    session.updated_at = utcnow()

    await db.commit()
    await db.refresh(session)
    return session


async def save_interview_evaluation(
    db: AsyncSession,
    *,
    interview_id: uuid.UUID,
    user_id: uuid.UUID,
    evaluation: dict[str, Any],
    score: int | None,
    evaluation_status: str = "completed",
) -> InterviewSession | None:
    session = await get_interview(db, interview_id, user_id)
    if not session:
        return None

    session.evaluation = evaluation
    session.score = score
    session.evaluation_status = evaluation_status
    session.evaluated_at = utcnow()
    session.updated_at = utcnow()

    await db.commit()
    await db.refresh(session)
    return session


async def create_interview(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    category: str,
    difficulty: str,
    question_count: int,
    duration_seconds: int,
    responses: list[dict],
    score: int | None,
    notes: str | None,
    job_role: str = "Software Engineer",
    questions: list[dict] | None = None,
) -> InterviewSession:
    interview = InterviewSession(
        user_id=user_id,
        job_role=job_role,
        category=category,
        difficulty=difficulty,
        question_count=question_count,
        duration_seconds=duration_seconds,
        responses=responses,
        questions=questions or [],
        score=score,
        notes=notes,
        status="completed",
        submitted_at=utcnow(),
    )
    db.add(interview)
    await db.commit()
    await db.refresh(interview)
    return interview


# --------------------------------------------------------------------------- Resumes


async def list_resumes(db: AsyncSession, user_id: uuid.UUID) -> list[Resume]:
    stmt = (
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars())


async def get_resume(
    db: AsyncSession, resume_id: uuid.UUID, user_id: uuid.UUID
) -> Resume | None:
    stmt = select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_latest_resume(db: AsyncSession, user_id: uuid.UUID) -> Resume | None:
    stmt = (
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def create_resume(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    filename: str,
    file_size: int,
    content_type: str,
    storage_path: str | None = None,
    status: str = "uploaded_pending_parsing",
) -> Resume:
    resume = Resume(
        user_id=user_id,
        filename=filename,
        file_size=file_size,
        content_type=content_type,
        storage_path=storage_path,
        status=status,
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    return resume


async def update_resume_data(
    db: AsyncSession,
    *,
    resume_id: uuid.UUID,
    user_id: uuid.UUID,
    raw_text: str | None,
    parsed_data: dict[str, Any] | None,
    extracted_skills: list[str] | None,
    analysis: dict[str, Any] | None,
    status: str,
    error_message: str | None = None,
    filename: str | None = None,
    file_size: int | None = None,
    content_type: str | None = None,
    storage_path: str | None = None,
) -> Resume | None:
    resume = await get_resume(db, resume_id, user_id)
    if not resume:
        return None

    if filename is not None:
        resume.filename = filename
    if file_size is not None:
        resume.file_size = file_size
    if content_type is not None:
        resume.content_type = content_type
    if storage_path is not None:
        resume.storage_path = storage_path
    resume.raw_text = raw_text
    resume.parsed_data = parsed_data
    resume.extracted_skills = extracted_skills
    resume.analysis = analysis
    resume.status = status
    resume.error_message = error_message
    resume.updated_at = utcnow()

    await db.commit()
    await db.refresh(resume)
    return resume


async def delete_resume(
    db: AsyncSession, resume_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[bool, str | None]:
    """Delete resume row and return (is_deleted, storage_path)."""
    resume = await get_resume(db, resume_id, user_id)
    if not resume:
        return False, None

    storage_path = resume.storage_path
    await db.delete(resume)
    await db.commit()
    return True, storage_path


# --------------------------------------------------------------------------- Stats


async def get_candidate_stats(db: AsyncSession, user_id: uuid.UUID) -> dict:
    interviews = await list_interviews(db, user_id, limit=100)
    completed_interviews = [i for i in interviews if i.status == "completed"]
    in_progress_interviews = [i for i in interviews if i.status == "in_progress"]

    resumes_count = (
        await db.execute(
            select(func.count()).select_from(Resume).where(Resume.user_id == user_id)
        )
    ).scalar_one()

    total_practice_time = sum(i.duration_seconds for i in completed_interviews)
    scores = [i.score for i in completed_interviews if i.score is not None]
    average_score = round(sum(scores) / len(scores), 1) if scores else None

    latest_interview = interviews[0] if interviews else None
    latest_resume = await get_latest_resume(db, user_id)

    return {
        "interviews_completed": len(completed_interviews),
        "interviews_in_progress": len(in_progress_interviews),
        "resumes_uploaded": resumes_count,
        "total_practice_time_seconds": total_practice_time,
        "average_score": average_score,
        "latest_interview": latest_interview,
        "latest_resume": latest_resume,
    }
