import json
import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.interview import PracticeQuestion, InterviewSession, InterviewAnswer
from app.models.resume import Resume
from app.schemas.interview import (
    PracticeQuestionResponse,
    PracticeQuestionCreate,
    InterviewSessionStartRequest,
    InterviewSessionResponse,
    InterviewAnswerSubmitRequest,
    InterviewAnswerResponse,
    AssessmentReportResponse,
    InterviewGenerationRequest,
    InterviewGenerationResponse,
    InterviewPreviewResponse,
    InterviewPreviewQuestion,
    GeneratedQuestionItem,
    ActiveInterviewSessionState,
    InterviewSessionScheduleRequest,
    InterviewSessionStatusResponse,
    InterviewSessionSummary,
)
from app.services.interview_service import InterviewService
from app.services.ai_interview_generator import AIInterviewGeneratorService
from app.core.dependencies import (
    get_current_user,
    require_candidate,
    require_recruiter,
    require_admin,
)

logger = logging.getLogger("smarthire_ai.interviews")
router = APIRouter(prefix="/interviews", tags=["AI Mock Interviews & Assessments"])


# =====================================================================
# 1. Practice Questions Bank
# =====================================================================

@router.get("/practice-questions", response_model=List[PracticeQuestionResponse], summary="List Practice Questions")
def get_practice_questions(
    category: Optional[str] = Query(None, description="Filter by category (Behavioral, Technical, System Design)"),
    role_target: Optional[str] = Query(None, description="Filter by target role"),
    difficulty: Optional[str] = Query(None, description="Filter by difficulty"),
    search: Optional[str] = Query(None, description="Search question text"),
    db: Session = Depends(get_db),
):
    """
    Retrieve curated interview questions from the practice library.
    Supports filtering by category, role, difficulty, and keyword search.
    """
    query = db.query(PracticeQuestion)
    if category and category.lower() != "all":
        query = query.filter(PracticeQuestion.category.ilike(f"%{category}%"))
    if role_target and role_target.lower() != "all":
        query = query.filter(
            (PracticeQuestion.role_target.ilike(f"%{role_target}%")) |
            (PracticeQuestion.role_target == "All")
        )
    if difficulty and difficulty.lower() != "all":
        query = query.filter(PracticeQuestion.difficulty.ilike(f"%{difficulty}%"))
    if search:
        query = query.filter(PracticeQuestion.question_text.ilike(f"%{search}%"))

    return query.order_by(PracticeQuestion.created_at.desc()).all()


@router.post("/practice-questions", response_model=PracticeQuestionResponse, status_code=status.HTTP_201_CREATED, summary="Create Practice Question")
def create_practice_question(
    question_in: PracticeQuestionCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Add a new question to the practice bank (Admin only)."""
    question = PracticeQuestion(**question_in.model_dump())
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


# =====================================================================
# 2. Mock Interview Sessions & AI Generation Engine
# =====================================================================

@router.post("/generate", response_model=InterviewGenerationResponse, status_code=status.HTTP_201_CREATED, summary="Generate AI Interview")
def generate_interview(
    payload: InterviewGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generates personalized interview questions dynamically using:
    - Candidate's extracted resume skills and projects
    - Target job role and required skills
    - Interview difficulty (Entry, Medium, Senior, Lead)
    - Interview track (Technical, HR, Behavioral, Skill-based, Mixed)
    - Configured duration and question count
    """
    # 1. Determine target candidate
    target_candidate_id = current_user.id
    if current_user.role in (UserRole.RECRUITER.value, UserRole.ADMIN.value):
        if payload.candidate_id:
            target_candidate = db.query(User).filter(User.id == payload.candidate_id).first()
            if not target_candidate:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Candidate with ID '{payload.candidate_id}' not found.",
                )
            target_candidate_id = target_candidate.id
    else:
        if payload.candidate_id and payload.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Candidates cannot generate interviews for other users.",
            )

    # 2. Retrieve Candidate's Resume
    resume = None
    if payload.resume_id:
        resume = db.query(Resume).filter(
            Resume.id == payload.resume_id,
            Resume.user_id == target_candidate_id
        ).first()
    if not resume:
        # Default to candidate's primary resume or latest uploaded resume
        resume = db.query(Resume).filter(
            Resume.user_id == target_candidate_id
        ).order_by(Resume.is_primary.desc(), Resume.uploaded_at.desc()).first()

    # 3. Extract candidate profile/resume attributes
    candidate_skills: List[str] = []
    candidate_projects: List[Dict[str, Any]] = []
    candidate_achievements: List[str] = []
    candidate_experience_years = 0.0
    resume_filename = None

    if resume:
        resume_filename = resume.original_filename
        candidate_experience_years = resume.experience_years or 0.0
        try:
            skills_dict = json.loads(resume.extracted_skills or "{}")
            candidate_skills = skills_dict.get("all_skills", [])
        except Exception:
            candidate_skills = []

        try:
            candidate_projects = json.loads(resume.projects or "[]")
        except Exception:
            candidate_projects = []

        try:
            candidate_achievements = json.loads(resume.achievements or "[]")
        except Exception:
            candidate_achievements = []

    # 4. Generate questions via AIInterviewGeneratorService (with automatic fallback on failure)
    try:
        questions, used_provider = AIInterviewGeneratorService.generate_interview(
            job_role=payload.job_role,
            required_skills=payload.required_skills,
            difficulty=payload.difficulty,
            interview_type=payload.interview_type,
            number_of_questions=payload.number_of_questions,
            duration_minutes=payload.duration_minutes,
            candidate_skills=candidate_skills,
            candidate_projects=candidate_projects,
            candidate_experience_years=candidate_experience_years,
            candidate_achievements=candidate_achievements,
            resume_filename=resume_filename,
        )
    except Exception as exc:
        logger.error(f"AI question generation error: {exc}. Falling back to curated practice question bank.")
        pqs = db.query(PracticeQuestion).filter(
            (PracticeQuestion.role_target.ilike(f"%{payload.job_role}%")) | (PracticeQuestion.role_target == "All")
        ).limit(payload.number_of_questions).all()
        if not pqs:
            pqs = db.query(PracticeQuestion).limit(payload.number_of_questions).all()
        questions = [
            {
                "id": pq.id,
                "question_text": pq.question_text,
                "category": pq.category,
                "difficulty": pq.difficulty,
                "related_skill": pq.role_target,
            }
            for pq in pqs
        ]
        used_provider = "curated_fallback_bank"

    # 5. Save InterviewSession
    title = f"{payload.job_role} - {payload.interview_type.capitalize()} Interview"
    session = InterviewSession(
        user_id=target_candidate_id,
        title=title,
        role_title=payload.job_role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        status="generated",
        resume_id=resume.id if resume else None,
        required_skills=json.dumps(payload.required_skills),
        generated_questions=json.dumps(questions),
        ai_provider=used_provider,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return InterviewGenerationResponse(
        session_id=session.id,
        title=session.title,
        job_role=session.role_title,
        interview_type=session.interview_type,
        difficulty=session.difficulty,
        duration_minutes=session.duration_minutes,
        number_of_questions=len(questions),
        ai_provider=session.ai_provider,
        questions=[GeneratedQuestionItem(**q) for q in questions],
    )


@router.get("/{session_id}/preview", response_model=InterviewPreviewResponse, summary="Interview Preview")
def get_interview_preview(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Preview interview before starting.
    Displays title, job role, total questions, and duration.
    DOES NOT expose confidential expected answer rubrics to candidates.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another candidate's interview.",
        )

    try:
        raw_questions = json.loads(session.generated_questions or "[]")
    except Exception:
        raw_questions = []

    if not raw_questions:
        pqs = db.query(PracticeQuestion).filter(
            (PracticeQuestion.role_target == session.role_title) | (PracticeQuestion.role_target == "All")
        ).limit(5).all()
        raw_questions = [
            {
                "id": pq.id,
                "question_text": pq.question_text,
                "category": pq.category,
                "difficulty": pq.difficulty,
                "related_skill": pq.role_target,
            }
            for pq in pqs
        ]

    resume = db.query(Resume).filter(Resume.id == session.resume_id).first() if session.resume_id else None

    # Exclude confidential expected_answer_points in candidate preview
    preview_questions = [
        InterviewPreviewQuestion(
            id=q.get("id", f"q-{i}"),
            question_text=q.get("question_text", ""),
            category=q.get("category", "General"),
            difficulty=q.get("difficulty", session.difficulty),
            related_skill=q.get("related_skill", "General"),
        )
        for i, q in enumerate(raw_questions)
    ]

    return InterviewPreviewResponse(
        session_id=session.id,
        title=session.title or f"{session.role_title} ({session.difficulty}) Interview",
        job_role=session.role_title,
        interview_type=session.interview_type or "mixed",
        difficulty=session.difficulty,
        duration_minutes=session.duration_minutes or 30,
        number_of_questions=len(preview_questions),
        ai_provider=session.ai_provider or "smart_engine",
        resume_name=resume.original_filename if resume else None,
        questions=preview_questions,
    )


@router.get("/{session_id}/details", response_model=InterviewGenerationResponse, summary="Interview Details (Recruiter/Evaluator)")
def get_interview_details(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns full interview details including evaluation rubrics.
    Permitted for authorized Recruiters, Admins, or the Candidate.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to interview details.")

    try:
        raw_questions = json.loads(session.generated_questions or "[]")
    except Exception:
        raw_questions = []

    return InterviewGenerationResponse(
        session_id=session.id,
        title=session.title or f"{session.role_title} Interview",
        job_role=session.role_title,
        interview_type=session.interview_type or "mixed",
        difficulty=session.difficulty,
        duration_minutes=session.duration_minutes or 30,
        number_of_questions=len(raw_questions),
        ai_provider=session.ai_provider or "smart_engine",
        questions=[GeneratedQuestionItem(**q) for q in raw_questions],
    )


@router.post("/sessions/schedule", response_model=InterviewGenerationResponse, status_code=status.HTTP_201_CREATED, summary="Schedule AI Interview")
def schedule_interview(
    payload: InterviewSessionScheduleRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Schedules an upcoming AI mock interview for a specified date and time.
    Generates personalized questions ahead of time based on candidate resume and job requirements.
    Sets status to 'scheduled'.
    """
    target_candidate_id = current_user.id
    if current_user.role in (UserRole.RECRUITER.value, UserRole.ADMIN.value):
        if payload.candidate_id:
            target_candidate_id = payload.candidate_id

    # Retrieve candidate resume
    resume = None
    if payload.resume_id:
        resume = db.query(Resume).filter(Resume.id == payload.resume_id).first()
    if not resume:
        resume = (
            db.query(Resume)
            .filter(Resume.user_id == target_candidate_id)
            .order_by(Resume.is_primary.desc(), Resume.uploaded_at.desc())
            .first()
        )

    candidate_skills = []
    candidate_projects = []
    candidate_experience_years = 0.0
    candidate_achievements = []
    resume_filename = None

    if resume:
        resume_filename = resume.original_filename
        candidate_experience_years = resume.experience_years or 0.0
        if resume.extracted_skills:
            try:
                skills_data = json.loads(resume.extracted_skills)
                if isinstance(skills_data, dict):
                    candidate_skills = skills_data.get("all_skills", [])
                elif isinstance(skills_data, list):
                    candidate_skills = skills_data
            except Exception:
                candidate_skills = []
        if resume.projects:
            try:
                candidate_projects = json.loads(resume.projects)
            except Exception:
                candidate_projects = []
        if resume.achievements:
            try:
                candidate_achievements = json.loads(resume.achievements)
            except Exception:
                candidate_achievements = []

    questions, used_provider = AIInterviewGeneratorService.generate_interview(
        job_role=payload.job_role,
        required_skills=payload.required_skills,
        difficulty=payload.difficulty,
        interview_type=payload.interview_type,
        number_of_questions=payload.number_of_questions,
        duration_minutes=payload.duration_minutes,
        candidate_skills=candidate_skills,
        candidate_projects=candidate_projects,
        candidate_experience_years=candidate_experience_years,
        candidate_achievements=candidate_achievements,
        resume_filename=resume_filename,
    )

    title = f"{payload.job_role} - {payload.interview_type.capitalize()} Scheduled Interview"
    session = InterviewSession(
        user_id=target_candidate_id,
        title=title,
        role_title=payload.job_role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        status="scheduled",
        scheduled_at=payload.scheduled_at,
        resume_id=resume.id if resume else None,
        required_skills=json.dumps(payload.required_skills),
        generated_questions=json.dumps(questions),
        ai_provider=used_provider,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return InterviewGenerationResponse(
        session_id=session.id,
        title=session.title,
        job_role=session.role_title,
        interview_type=session.interview_type,
        difficulty=session.difficulty,
        duration_minutes=session.duration_minutes,
        number_of_questions=len(questions),
        ai_provider=session.ai_provider,
        questions=[GeneratedQuestionItem(**q) for q in questions],
    )


@router.post("/sessions/start", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED, summary="Start Mock Interview Session")
def start_interview_session(
    payload: InterviewSessionStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Initializes a new interactive AI mock interview session for the candidate.
    Selects relevant questions based on role and difficulty.
    """
    # 1. Fetch matching questions from library
    questions = (
        db.query(PracticeQuestion)
        .filter(
            (PracticeQuestion.role_target.ilike(f"%{payload.role_title}%")) |
            (PracticeQuestion.role_target == "All")
        )
        .limit(payload.questions_count)
        .all()
    )

    # Fallback to general questions if no role-specific matches exist
    if not questions:
        questions = db.query(PracticeQuestion).limit(payload.questions_count).all()

    # 2. Create the interview session
    session = InterviewSession(
        user_id=current_user.id,
        role_title=payload.role_title,
        difficulty=payload.difficulty,
        status="in_progress",
        started_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # 3. Format question payload
    formatted_questions = [
        {
            "id": q.id,
            "category": q.category,
            "role_target": q.role_target,
            "difficulty": q.difficulty,
            "question_text": q.question_text,
            "rubric_guide": q.rubric_guide,
        }
        for q in questions
    ]

    return {
        "session_id": session.id,
        "role_title": session.role_title,
        "difficulty": session.difficulty,
        "status": session.status,
        "total_questions": len(formatted_questions),
        "questions": formatted_questions,
        "message": "AI Mock Interview session initialized. You may now record or submit your answers.",
    }


@router.post("/sessions/{session_id}/start", response_model=InterviewSessionStatusResponse, summary="Start Mock Interview Session by ID")
def start_interview_session_by_id(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Transitions an interview session from 'generated' or 'scheduled' to 'in_progress'.
    Records started_at timestamp and returns session status.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    if session.status == "completed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Interview session has already been completed.")
    if session.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Interview session has been cancelled.")

    session.status = "in_progress"
    if not session.started_at:
        session.started_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)

    return InterviewSessionStatusResponse(
        session_id=session.id,
        status=session.status,
        started_at=session.started_at,
        scheduled_at=session.scheduled_at,
        completed_at=session.completed_at,
        message=f"Interview session '{session.title or session.role_title}' is now in progress.",
    )


@router.post("/sessions/{session_id}/cancel", response_model=InterviewSessionStatusResponse, summary="Cancel Mock Interview Session")
def cancel_interview_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Cancels a generated, scheduled, or in-progress interview session.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    if session.status == "completed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot cancel an already completed interview.")

    session.status = "cancelled"
    db.commit()
    db.refresh(session)

    return InterviewSessionStatusResponse(
        session_id=session.id,
        status=session.status,
        started_at=session.started_at,
        scheduled_at=session.scheduled_at,
        completed_at=session.completed_at,
        message=f"Interview session '{session.title or session.role_title}' has been cancelled.",
    )


@router.get("/sessions/{session_id}", response_model=ActiveInterviewSessionState, summary="Get Active Interview Session State")
def get_active_session_state(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns current live interview session state, questions, submitted answers, and current question index.
    Enables seamless page refresh recovery and previous question navigation.
    Transitions generated/scheduled sessions to in_progress upon entry.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another candidate's interview session.",
        )

    # Automatically transition to in_progress if candidate opens room
    if session.status in ("generated", "scheduled"):
        session.status = "in_progress"
        if not session.started_at:
            session.started_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(session)

    try:
        raw_questions = json.loads(session.generated_questions or "[]")
    except Exception:
        raw_questions = []

    if not raw_questions:
        pqs = db.query(PracticeQuestion).filter(
            (PracticeQuestion.role_target == session.role_title) | (PracticeQuestion.role_target == "All")
        ).limit(5).all()
        raw_questions = [
            {
                "id": pq.id,
                "question_text": pq.question_text,
                "category": pq.category,
                "difficulty": pq.difficulty,
                "related_skill": pq.role_target,
            }
            for pq in pqs
        ]

    candidate_questions = []
    for idx, q in enumerate(raw_questions):
        candidate_questions.append({
            "id": q.get("id", f"q-{idx}"),
            "question_text": q.get("question_text", ""),
            "category": q.get("category", "General"),
            "difficulty": q.get("difficulty", session.difficulty),
            "related_skill": q.get("related_skill", "General"),
        })

    answers = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == session.id
    ).order_by(InterviewAnswer.created_at.asc()).all()

    submitted = [
        {
            "id": a.id,
            "question_id": a.question_id,
            "question_text": a.question_text,
            "category": a.category,
            "transcript": a.transcript,
            "wpm": a.wpm,
            "score": a.score,
            "ai_feedback": a.ai_feedback,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in answers
    ]

    current_idx = min(len(submitted), max(0, len(candidate_questions) - 1))

    return ActiveInterviewSessionState(
        session_id=session.id,
        title=session.title or f"{session.role_title} ({session.difficulty}) Interview",
        role_title=session.role_title,
        difficulty=session.difficulty,
        interview_type=session.interview_type or "mixed",
        duration_minutes=session.duration_minutes or 30,
        status=session.status,
        created_at=session.created_at,
        started_at=session.started_at,
        scheduled_at=session.scheduled_at,
        questions=candidate_questions,
        submitted_answers=submitted,
        current_question_index=current_idx,
    )


@router.post("/sessions/{session_id}/submit-answer", response_model=InterviewAnswerResponse, summary="Submit Spoken/Written Answer")
def submit_answer(
    session_id: str,
    payload: InterviewAnswerSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Accepts speech transcript or typed text, runs real-time AI rubric evaluation:
    - Calculates Words Per Minute (WPM) cadence
    - Identifies vocal fillers
    - Assesses STAR rubric coverage (Situation, Task, Action, Result)
    - Returns instant scoring and constructive coaching feedback
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another candidate's interview session.",
        )

    if session.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot submit answers to an already completed interview session.",
        )
    if session.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot submit answers to a cancelled interview session.",
        )

    # Ensure session is marked in_progress and started_at is populated
    if session.status != "in_progress":
        session.status = "in_progress"
    if not session.started_at:
        session.started_at = datetime.now(timezone.utc)

    # Analyze response using InterviewService
    analysis = InterviewService.analyze_answer(
        transcript=payload.transcript,
        duration_seconds=payload.duration_seconds,
        category=payload.category,
    )

    # Ensure foreign key validity for question_id (practice questions vs dynamic AI generated questions)
    valid_pq_id = None
    if payload.question_id:
        if db.query(PracticeQuestion).filter(PracticeQuestion.id == payload.question_id).first():
            valid_pq_id = payload.question_id

    # Check for existing answer to prevent duplicate answer submissions
    existing_answer = None
    if valid_pq_id:
        existing_answer = db.query(InterviewAnswer).filter(
            InterviewAnswer.session_id == session.id,
            InterviewAnswer.question_id == valid_pq_id,
        ).first()
    if not existing_answer:
        existing_answer = db.query(InterviewAnswer).filter(
            InterviewAnswer.session_id == session.id,
            InterviewAnswer.question_text == payload.question_text,
        ).first()

    if existing_answer:
        # Update existing answer rather than inserting duplicate record
        existing_answer.transcript = payload.transcript
        existing_answer.duration_seconds = payload.duration_seconds
        existing_answer.wpm = analysis["wpm"]
        existing_answer.filler_count = analysis["filler_count"]
        existing_answer.filler_words = json.dumps(analysis["filler_words"])
        existing_answer.score = analysis["score"]
        existing_answer.ai_feedback = analysis["ai_feedback"]
        existing_answer.star_breakdown = json.dumps(analysis["star_breakdown"])
        answer = existing_answer
    else:
        # Create answer record
        answer = InterviewAnswer(
            session_id=session.id,
            question_id=valid_pq_id,
            question_text=payload.question_text,
            category=payload.category,
            transcript=payload.transcript,
            duration_seconds=payload.duration_seconds,
            wpm=analysis["wpm"],
            filler_count=analysis["filler_count"],
            filler_words=json.dumps(analysis["filler_words"]),
            score=analysis["score"],
            ai_feedback=analysis["ai_feedback"],
            star_breakdown=json.dumps(analysis["star_breakdown"]),
        )
        db.add(answer)

    db.commit()
    db.refresh(answer)

    return InterviewAnswerResponse(
        id=answer.id,
        session_id=answer.session_id,
        question_id=answer.question_id,
        question_text=answer.question_text,
        category=answer.category,
        transcript=answer.transcript,
        duration_seconds=answer.duration_seconds,
        wpm=answer.wpm,
        filler_count=answer.filler_count,
        filler_words=analysis["filler_words"],
        score=answer.score,
        ai_feedback=answer.ai_feedback,
        star_breakdown=analysis["star_breakdown"],
        created_at=answer.created_at,
    )


@router.post("/sessions/{session_id}/complete", response_model=AssessmentReportResponse, summary="Finalize Interview & Generate Assessment Report")
def complete_interview(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Finalizes the mock interview session, computes aggregate composite metrics,
    and returns the comprehensive candidate assessment report.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another candidate's session.",
        )

    # Fetch all answers for this session
    answers = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session.id).all()
    answer_dicts = [
        {
            "score": a.score,
            "wpm": a.wpm,
            "filler_count": a.filler_count,
            "star_total": json.loads(a.star_breakdown or "{}").get("situation", 0) +
                          json.loads(a.star_breakdown or "{}").get("task", 0) +
                          json.loads(a.star_breakdown or "{}").get("action", 0) +
                          json.loads(a.star_breakdown or "{}").get("result", 0)
        }
        for a in answers
    ]

    summary = InterviewService.generate_session_summary(answer_dicts)

    # Update session in DB
    session.status = "completed"
    if not session.started_at:
        session.started_at = session.created_at
    session.overall_score = summary["overall_score"]
    session.cadence_wpm = summary["cadence_wpm"]
    session.clarity_score = summary["clarity_score"]
    session.star_score = summary["star_score"]
    session.filler_words_count = summary["filler_words_count"]
    session.strengths = json.dumps(summary["strengths"])
    session.improvements = json.dumps(summary["improvements"])
    session.recommendations = json.dumps(summary["recommendations"])
    session.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(session)

    evaluated_questions = [
        {
            "question_text": a.question_text,
            "category": a.category,
            "transcript": a.transcript,
            "wpm": a.wpm,
            "score": a.score,
            "ai_feedback": a.ai_feedback,
            "filler_count": a.filler_count,
        }
        for a in answers
    ]

    candidate_user = db.query(User).filter(User.id == session.user_id).first()
    candidate_display_name = candidate_user.full_name if candidate_user else current_user.full_name

    return AssessmentReportResponse(
        session_id=session.id,
        candidate_name=candidate_display_name,
        role_title=session.role_title,
        difficulty=session.difficulty,
        completed_at=session.completed_at,
        overall_score=session.overall_score,
        status=session.status,
        metrics={
            "overall_score": session.overall_score,
            "cadence_wpm": session.cadence_wpm,
            "clarity_score": session.clarity_score,
            "star_score": session.star_score,
            "filler_words_count": session.filler_words_count,
            "total_answers": len(answers),
        },
        strengths=summary["strengths"],
        improvements=summary["improvements"],
        recommendations=summary["recommendations"],
        questions_evaluated=evaluated_questions,
    )


@router.get("/sessions/{session_id}/report", response_model=AssessmentReportResponse, summary="Get Assessment Report")
def get_assessment_report(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve full assessment report for an interview session.
    Permitted for the Candidate who took it, or Recruiters and Admins reviewing the candidate.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    # Role permission check: candidate can only view own; recruiter and admin can view any
    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's assessment.")

    candidate = db.query(User).filter(User.id == session.user_id).first()
    candidate_name = candidate.full_name if candidate else "Candidate"

    answers = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == session.id).all()
    evaluated_questions = [
        {
            "question_text": a.question_text,
            "category": a.category,
            "transcript": a.transcript,
            "wpm": a.wpm,
            "score": a.score,
            "ai_feedback": a.ai_feedback,
            "filler_count": a.filler_count,
        }
        for a in answers
    ]

    try:
        strengths = json.loads(session.strengths or "[]")
    except:
        strengths = ["Strong foundational communication."]

    try:
        improvements = json.loads(session.improvements or "[]")
    except:
        improvements = ["Practice speaking cadence."]

    try:
        recommendations = json.loads(session.recommendations or "[]")
    except:
        recommendations = ["Conduct regular mock interviews."]

    return AssessmentReportResponse(
        session_id=session.id,
        candidate_name=candidate_name,
        role_title=session.role_title,
        difficulty=session.difficulty,
        completed_at=session.completed_at,
        overall_score=session.overall_score,
        status=session.status,
        metrics={
            "overall_score": session.overall_score,
            "cadence_wpm": session.cadence_wpm,
            "clarity_score": session.clarity_score,
            "star_score": session.star_score,
            "filler_words_count": session.filler_words_count,
            "total_answers": len(answers),
        },
        strengths=strengths,
        improvements=improvements,
        recommendations=recommendations,
        questions_evaluated=evaluated_questions,
    )


@router.get("/my-history", summary="Get Candidate Interview History")
def get_my_interview_history(
    current_user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """
    Retrieve candidate's historical mock interviews and scores for Candidate Dashboard.
    Categorized into active, scheduled, and completed sessions.
    """
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    history = []
    for s in sessions:
        try:
            raw_q = json.loads(s.generated_questions or "[]")
            q_count = len(raw_q)
        except Exception:
            q_count = 0

        history.append({
            "session_id": s.id,
            "title": s.title or f"{s.role_title} ({s.difficulty})",
            "role_title": s.role_title,
            "difficulty": s.difficulty,
            "interview_type": s.interview_type or "mixed",
            "duration_minutes": s.duration_minutes or 30,
            "status": s.status,
            "overall_score": s.overall_score,
            "cadence_wpm": s.cadence_wpm,
            "clarity_score": s.clarity_score,
            "star_score": s.star_score,
            "created_at": s.created_at.strftime("%b %d, %Y") if s.created_at else None,
            "scheduled_at": s.scheduled_at.strftime("%b %d, %Y %H:%M") if s.scheduled_at else None,
            "started_at": s.started_at.strftime("%b %d, %Y %H:%M") if s.started_at else None,
            "completed_at": s.completed_at.strftime("%b %d, %Y") if s.completed_at else None,
            "total_questions": q_count,
            "total_answers": len(s.answers),
        })

    return history


@router.get("/recruiter/candidate/{candidate_id}", response_model=List[InterviewSessionSummary], summary="Recruiter: View Candidate Sessions")
def get_candidate_sessions_for_recruiter(
    candidate_id: str,
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """
    Allows authorized Recruiters and Admins to view all interview sessions,
    lifecycle statuses, scores, and timestamps for a specific candidate.
    """
    candidate = db.query(User).filter(User.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")

    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == candidate_id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    result = []
    for s in sessions:
        try:
            q_count = len(json.loads(s.generated_questions or "[]"))
        except Exception:
            q_count = 0
        result.append(InterviewSessionSummary(
            session_id=s.id,
            title=s.title or f"{s.role_title} Interview",
            role_title=s.role_title,
            interview_type=s.interview_type or "mixed",
            difficulty=s.difficulty,
            status=s.status,
            duration_minutes=s.duration_minutes or 30,
            overall_score=s.overall_score,
            total_questions=q_count,
            total_answers=len(s.answers),
            created_at=s.created_at.isoformat() if s.created_at else None,
            scheduled_at=s.scheduled_at.isoformat() if s.scheduled_at else None,
            started_at=s.started_at.isoformat() if s.started_at else None,
            completed_at=s.completed_at.isoformat() if s.completed_at else None,
            candidate_name=candidate.full_name,
            candidate_email=candidate.email,
        ))
    return result


@router.get("/recruiter/all-sessions", response_model=List[InterviewSessionSummary], summary="Recruiter: View All Interview Sessions")
def get_all_sessions_for_recruiter(
    current_user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """
    Lists all mock interview sessions platform-wide for recruiter and admin oversight.
    """
    sessions = (
        db.query(InterviewSession)
        .order_by(InterviewSession.created_at.desc())
        .limit(100)
        .all()
    )
    result = []
    for s in sessions:
        candidate = db.query(User).filter(User.id == s.user_id).first()
        try:
            q_count = len(json.loads(s.generated_questions or "[]"))
        except Exception:
            q_count = 0
        result.append(InterviewSessionSummary(
            session_id=s.id,
            title=s.title or f"{s.role_title} Interview",
            role_title=s.role_title,
            interview_type=s.interview_type or "mixed",
            difficulty=s.difficulty,
            status=s.status,
            duration_minutes=s.duration_minutes or 30,
            overall_score=s.overall_score,
            total_questions=q_count,
            total_answers=len(s.answers),
            created_at=s.created_at.isoformat() if s.created_at else None,
            scheduled_at=s.scheduled_at.isoformat() if s.scheduled_at else None,
            started_at=s.started_at.isoformat() if s.started_at else None,
            completed_at=s.completed_at.isoformat() if s.completed_at else None,
            candidate_name=candidate.full_name if candidate else "Unknown",
            candidate_email=candidate.email if candidate else "",
        ))
    return result


@router.get("/admin/stats", summary="Interview System Statistics")
def get_interview_system_stats(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Platform-wide interview statistics for Administrator dashboard."""
    total_sessions = db.query(func.count(InterviewSession.id)).scalar() or 0
    completed_sessions = db.query(func.count(InterviewSession.id)).filter(InterviewSession.status == "completed").scalar() or 0
    avg_score = db.query(func.avg(InterviewSession.overall_score)).filter(InterviewSession.status == "completed").scalar() or 0
    total_questions = db.query(func.count(PracticeQuestion.id)).scalar() or 0

    return {
        "total_mock_interviews": total_sessions,
        "completed_interviews": completed_sessions,
        "average_score": round(float(avg_score), 1),
        "total_practice_questions": total_questions,
    }

