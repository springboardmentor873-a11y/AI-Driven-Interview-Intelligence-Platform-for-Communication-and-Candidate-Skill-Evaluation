import json
import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.interview import (
    PracticeQuestion,
    InterviewSession,
    InterviewAnswer,
    InterviewTranscription,
    FillerWordAnalysis,
    VocalEmotionAnalysis,
    EyeContactAnalysis,
    InterviewEvaluation,
    QuestionAnswerEvaluation,
)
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
    TranscriptionResponse,
    STTStatusResponse,
    FillerWordAnalyzeTextRequest,
    FillerWordAnalysisResponse,
    VocalConsentRequest,
    VocalAnalysisSubmitRequest,
    VocalEmotionAnalysisResponse,
    EyeContactMetricsSubmitRequest,
    EyeContactAnalysisResponse,
    EvaluationRunRequest,
    InterviewEvaluationResponse,
    CandidateAnalyticsResponse,
)
from app.services.interview_service import InterviewService
from app.services.ai_interview_generator import AIInterviewGeneratorService
from app.services.stt_service import SpeechToTextService, STTError
from app.services.filler_word_service import FillerWordDetectionService
from app.services.vocal_emotion_service import VocalEmotionAnalysisService, VOCAL_DISCLAIMER
from app.services.eye_contact_service import EyeContactTrackingService, EYE_CONTACT_PRIVACY_NOTE
from app.services.evaluation_engine import InterviewEvaluationEngine
from app.services.question_evaluator_service import QuestionAnswerEvaluatorService
from app.services.performance_analytics_service import PerformanceAnalyticsService
from app.services.progress_tracking_service import InterviewProgressTrackingService
from app.services.pdf_report_service import PDFReportService
from app.services.notification_service import NotificationService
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

    # 3. Extract full candidate profile/resume attributes (skills, projects, work experience, internships, domain)
    candidate_skills: List[str] = []
    candidate_projects: List[Dict[str, Any]] = []
    candidate_achievements: List[str] = []
    candidate_work_experience: List[Dict[str, Any]] = []
    candidate_internships: List[Dict[str, Any]] = []
    candidate_domain: Optional[str] = None
    candidate_experience_years = 0.0
    resume_filename = None

    if resume:
        resume_filename = resume.original_filename
        candidate_experience_years = resume.experience_years or 0.0
        candidate_domain = resume.detected_role
        try:
            skills_dict = json.loads(resume.extracted_skills or "{}")
            # Combine strongest/all skills preserving priority order
            merged = list(skills_dict.get("strongest_skills", [])) + list(skills_dict.get("all_skills", []))
            seen = set()
            for sk in merged:
                if sk and sk.lower() not in seen:
                    seen.add(sk.lower())
                    candidate_skills.append(sk)
            if not candidate_domain:
                candidate_domain = skills_dict.get("primary_domain")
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

        try:
            analysis = json.loads(getattr(resume, "analysis_json", None) or "{}")
            candidate_work_experience = analysis.get("work_experience", []) or []
            candidate_internships = analysis.get("internships", []) or []
        except Exception:
            candidate_work_experience = []
            candidate_internships = []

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
            candidate_work_experience=candidate_work_experience,
            candidate_internships=candidate_internships,
            candidate_domain=candidate_domain,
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

    # Validate optional transcription_id belongs to this session
    valid_transcription_id = None
    if payload.transcription_id:
        tx = db.query(InterviewTranscription).filter(
            InterviewTranscription.id == payload.transcription_id,
            InterviewTranscription.session_id == session.id,
        ).first()
        if tx:
            valid_transcription_id = tx.id

    if existing_answer:
        # Update existing answer rather than inserting duplicate record
        existing_answer.transcript = payload.transcript
        existing_answer.duration_seconds = payload.duration_seconds
        if valid_transcription_id:
            existing_answer.transcription_id = valid_transcription_id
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
            transcription_id=valid_transcription_id,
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

    # Persist AI filler-word analysis for this answer
    try:
        fw_result = FillerWordDetectionService.analyze_text(
            transcript=answer.transcript,
            duration_seconds=answer.duration_seconds,
        )
        existing_fw = db.query(FillerWordAnalysis).filter(
            FillerWordAnalysis.session_id == session.id,
            FillerWordAnalysis.answer_id == answer.id,
            FillerWordAnalysis.analysis_scope == "answer",
        ).first()
        if existing_fw:
            existing_fw.total_words = fw_result["total_words"]
            existing_fw.total_filler_words = fw_result["total_filler_words"]
            existing_fw.filler_percentage = fw_result["filler_percentage"]
            existing_fw.fillers_per_minute = fw_result["fillers_per_minute"]
            existing_fw.severity_level = fw_result["severity_level"]
            existing_fw.filler_frequency = json.dumps(fw_result["filler_frequency"])
            existing_fw.most_frequent_fillers = json.dumps(fw_result["most_frequent_fillers"])
            existing_fw.suggestions = json.dumps(fw_result["suggestions"])
            existing_fw.ai_summary = fw_result["ai_summary"]
        else:
            db.add(FillerWordAnalysis(
                session_id=session.id,
                answer_id=answer.id,
                analysis_scope="answer",
                total_words=fw_result["total_words"],
                total_filler_words=fw_result["total_filler_words"],
                filler_percentage=fw_result["filler_percentage"],
                fillers_per_minute=fw_result["fillers_per_minute"],
                severity_level=fw_result["severity_level"],
                filler_frequency=json.dumps(fw_result["filler_frequency"]),
                most_frequent_fillers=json.dumps(fw_result["most_frequent_fillers"]),
                suggestions=json.dumps(fw_result["suggestions"]),
                ai_summary=fw_result["ai_summary"],
            ))
        db.commit()
    except Exception as fw_exc:
        db.rollback()
        logger.warning(f"Filler word answer persistence notice: {fw_exc}")

    return InterviewAnswerResponse(
        id=answer.id,
        session_id=answer.session_id,
        question_id=answer.question_id,
        transcription_id=answer.transcription_id,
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

    # Persist aggregate AI filler-word analysis for the completed session
    filler_payload = FillerWordDetectionService.analyze_session_answers([
        {"transcript": a.transcript, "duration_seconds": a.duration_seconds}
        for a in answers
    ])
    try:
        existing_sess_fw = db.query(FillerWordAnalysis).filter(
            FillerWordAnalysis.session_id == session.id,
            FillerWordAnalysis.analysis_scope == "session",
        ).first()
        if existing_sess_fw:
            existing_sess_fw.total_words = filler_payload["total_words"]
            existing_sess_fw.total_filler_words = filler_payload["total_filler_words"]
            existing_sess_fw.filler_percentage = filler_payload["filler_percentage"]
            existing_sess_fw.fillers_per_minute = filler_payload["fillers_per_minute"]
            existing_sess_fw.severity_level = filler_payload["severity_level"]
            existing_sess_fw.filler_frequency = json.dumps(filler_payload["filler_frequency"])
            existing_sess_fw.most_frequent_fillers = json.dumps(filler_payload["most_frequent_fillers"])
            existing_sess_fw.suggestions = json.dumps(filler_payload["suggestions"])
            existing_sess_fw.ai_summary = filler_payload["ai_summary"]
        else:
            db.add(FillerWordAnalysis(
                session_id=session.id,
                answer_id=None,
                analysis_scope="session",
                total_words=filler_payload["total_words"],
                total_filler_words=filler_payload["total_filler_words"],
                filler_percentage=filler_payload["filler_percentage"],
                fillers_per_minute=filler_payload["fillers_per_minute"],
                severity_level=filler_payload["severity_level"],
                filler_frequency=json.dumps(filler_payload["filler_frequency"]),
                most_frequent_fillers=json.dumps(filler_payload["most_frequent_fillers"]),
                suggestions=json.dumps(filler_payload["suggestions"]),
                ai_summary=filler_payload["ai_summary"],
            ))
        db.commit()
    except Exception as fw_exc:
        db.rollback()
        logger.warning(f"Filler word session persistence notice: {fw_exc}")

    # Run comprehensive weighted Evaluation Engine & persist to DB
    eval_row = _compute_and_store_evaluation(db, session)
    eval_payload = _serialize_evaluation(eval_row).model_dump(mode="json")

    # Automatically run Question-Wise Answer Evaluation so Performance Analytics &
    # Progress Tracking are populated immediately after interview completion
    try:
        evaluate_session_answers_question_wise(session.id, current_user, db)
    except Exception as qe_exc:
        db.rollback()
        logger.warning(f"Question-wise auto-evaluation notice for session {session.id}: {qe_exc}")

    # Notify candidate about completion & assessment availability
    NotificationService.notify_interview_completed(db, session)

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
            "filler_analysis": filler_payload,
            "evaluation": eval_payload,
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

    # Fetch stored session-level filler word analysis (or compute live if missing)
    stored_fw = db.query(FillerWordAnalysis).filter(
        FillerWordAnalysis.session_id == session.id,
        FillerWordAnalysis.analysis_scope == "session",
    ).first()
    if stored_fw:
        filler_payload = {
            "total_words": stored_fw.total_words,
            "total_filler_words": stored_fw.total_filler_words,
            "filler_percentage": stored_fw.filler_percentage,
            "fillers_per_minute": stored_fw.fillers_per_minute,
            "severity_level": stored_fw.severity_level,
            "filler_frequency": json.loads(stored_fw.filler_frequency or "{}"),
            "most_frequent_fillers": json.loads(stored_fw.most_frequent_fillers or "[]"),
            "suggestions": json.loads(stored_fw.suggestions or "[]"),
            "ai_summary": stored_fw.ai_summary,
        }
    else:
        filler_payload = FillerWordDetectionService.analyze_session_answers([
            {"transcript": a.transcript, "duration_seconds": a.duration_seconds}
            for a in answers
        ])

    # Include optional consent-gated vocal characteristics analysis if present
    vocal_row = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session.id,
        VocalEmotionAnalysis.analysis_scope == "session",
        VocalEmotionAnalysis.consent_granted == 1,
    ).first()
    vocal_payload = None
    if vocal_row:
        vocal_payload = {
            "id": vocal_row.id,
            "consent_granted": True,
            "analysis_source": vocal_row.analysis_source,
            "speaking_confidence_indicator": vocal_row.speaking_confidence_indicator,
            "vocal_energy_score": vocal_row.vocal_energy_score,
            "speech_variation_score": vocal_row.speech_variation_score,
            "speaking_consistency_score": vocal_row.speaking_consistency_score,
            "avg_energy_db": vocal_row.avg_energy_db,
            "silence_ratio": vocal_row.silence_ratio,
            "duration_seconds": vocal_row.duration_seconds,
            "estimated_tone_indicators": json.loads(vocal_row.estimated_tone_indicators or "{}"),
            "uncertainty_level": vocal_row.uncertainty_level,
            "disclaimer": vocal_row.disclaimer or VOCAL_DISCLAIMER,
            "feedback": json.loads(vocal_row.feedback or "[]"),
            "summary": vocal_row.summary,
        }

    metrics_dict: Dict[str, Any] = {
        "overall_score": session.overall_score,
        "cadence_wpm": session.cadence_wpm,
        "clarity_score": session.clarity_score,
        "star_score": session.star_score,
        "filler_words_count": session.filler_words_count,
        "total_answers": len(answers),
        "filler_analysis": filler_payload,
    }
    if vocal_payload is not None:
        metrics_dict["vocal_analysis"] = vocal_payload

    # Include optional numerical eye-contact metrics if consented and stored
    eye_row = db.query(EyeContactAnalysis).filter(
        EyeContactAnalysis.session_id == session.id,
        EyeContactAnalysis.consent_granted == 1,
    ).first()
    if eye_row:
        metrics_dict["eye_contact_analysis"] = {
            "id": eye_row.id,
            "consent_granted": True,
            "tracker_engine": eye_row.tracker_engine,
            "total_tracked_seconds": eye_row.total_tracked_seconds,
            "looking_at_camera_seconds": eye_row.looking_at_camera_seconds,
            "looking_away_seconds": eye_row.looking_away_seconds,
            "face_missing_seconds": eye_row.face_missing_seconds,
            "eye_contact_percentage": eye_row.eye_contact_percentage,
            "looking_away_count": eye_row.looking_away_count,
            "longest_away_seconds": eye_row.longest_away_seconds,
            "engagement_level": eye_row.engagement_level,
            "gaze_direction_counts": json.loads(eye_row.gaze_direction_counts or "{}"),
            "suggestions": json.loads(eye_row.suggestions or "[]"),
            "privacy_note": eye_row.privacy_note or EYE_CONTACT_PRIVACY_NOTE,
            "summary": eye_row.summary,
        }

    # Include comprehensive Evaluation Engine breakdown if stored (or compute live)
    eval_row = db.query(InterviewEvaluation).filter(
        InterviewEvaluation.session_id == session.id
    ).first()
    if eval_row:
        metrics_dict["evaluation"] = _serialize_evaluation(eval_row).model_dump(mode="json")
    elif answers:
        eval_row = _compute_and_store_evaluation(db, session)
        metrics_dict["evaluation"] = _serialize_evaluation(eval_row).model_dump(mode="json")

    return AssessmentReportResponse(
        session_id=session.id,
        candidate_name=candidate_name,
        role_title=session.role_title,
        difficulty=session.difficulty,
        completed_at=session.completed_at,
        overall_score=session.overall_score,
        status=session.status,
        metrics=metrics_dict,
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


# =====================================================================
# Speech-to-Text (STT) Transcription Endpoints
# =====================================================================

@router.get("/stt/status", response_model=STTStatusResponse, summary="Get Speech-to-Text Engine Status")
def get_stt_status():
    """Returns active STT provider availability (OpenAI Whisper, Local Whisper, or Browser fallback)."""
    return STTStatusResponse(**SpeechToTextService.get_status())


@router.post(
    "/sessions/{session_id}/transcribe",
    response_model=TranscriptionResponse,
    summary="Transcribe Spoken Interview Audio",
)
async def transcribe_interview_audio(
    session_id: str,
    audio_file: UploadFile = File(..., description="Recorded audio file (.webm, .wav, .mp3, .m4a, .ogg, .flac)"),
    question_text: str = Form(..., description="Text of the interview question being answered"),
    question_id: Optional[str] = Form(None, description="ID of the interview question"),
    question_index: int = Form(0, ge=0, description="Zero-based index of the question in the session"),
    duration_seconds: float = Form(0.0, ge=0.0, le=3600.0, description="Recorded audio duration in seconds"),
    language: Optional[str] = Form(None, description="ISO-639-1 language code (default: en)"),
    client_transcript: Optional[str] = Form(None, description="Optional live browser SpeechRecognition transcript fallback"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Accepts recorded interview audio for a specific session and question,
    transcribes it via OpenAI Whisper (or local Whisper / browser fallback),
    persists the transcription record in PostgreSQL/SQLite, and returns it.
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
            detail="Cannot transcribe audio for an already completed interview session.",
        )
    if session.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot transcribe audio for a cancelled interview session.",
        )

    cleaned_question = (question_text or "").strip()
    if not cleaned_question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="question_text is required to associate the transcription.",
        )

    audio_bytes = await audio_file.read()

    # Transition session to in_progress on first voice activity
    if session.status != "in_progress":
        session.status = "in_progress"
    if not session.started_at:
        session.started_at = datetime.now(timezone.utc)

    try:
        stt_result = await SpeechToTextService.transcribe(
            audio_bytes=audio_bytes,
            filename=audio_file.filename,
            content_type=audio_file.content_type,
            session_id=session.id,
            language=language,
            prompt=f"SmartHire AI technical interview question: {cleaned_question}",
            client_transcript=client_transcript,
            duration_seconds=duration_seconds,
        )
    except STTError as exc:
        logger.warning(f"STT error for session {session_id}: {exc.code} - {exc.message}")
        # Persist failed attempt for auditability when appropriate
        if exc.code not in ("empty_audio", "unsupported_format", "audio_too_large"):
            failed_tx = InterviewTranscription(
                session_id=session.id,
                question_key=question_id,
                question_index=question_index,
                question_text=cleaned_question,
                transcript_text="",
                audio_filename=audio_file.filename,
                audio_mime_type=audio_file.content_type,
                audio_size_bytes=len(audio_bytes),
                duration_seconds=round(float(duration_seconds or 0.0), 2),
                language=language or "en",
                stt_provider="error",
                word_count=0,
                status="failed",
                error_message=exc.message,
            )
            db.add(failed_tx)
            db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    tx = InterviewTranscription(
        session_id=session.id,
        question_key=question_id,
        question_index=question_index,
        question_text=cleaned_question,
        transcript_text=stt_result["transcript_text"],
        audio_filename=stt_result["audio_filename"],
        audio_mime_type=stt_result["audio_mime_type"],
        audio_size_bytes=stt_result["audio_size_bytes"],
        duration_seconds=stt_result["duration_seconds"],
        language=stt_result["language"],
        stt_provider=stt_result["stt_provider"],
        confidence_score=stt_result["confidence_score"],
        word_count=stt_result["word_count"],
        status=stt_result["status"],
        error_message=None if stt_result["status"] == "completed" else stt_result.get("message"),
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    return TranscriptionResponse(
        id=tx.id,
        session_id=tx.session_id,
        question_key=tx.question_key,
        question_index=tx.question_index,
        question_text=tx.question_text,
        transcript_text=tx.transcript_text,
        audio_filename=tx.audio_filename,
        audio_mime_type=tx.audio_mime_type,
        audio_size_bytes=tx.audio_size_bytes,
        duration_seconds=tx.duration_seconds,
        language=tx.language,
        stt_provider=tx.stt_provider,
        confidence_score=tx.confidence_score,
        word_count=tx.word_count,
        status=tx.status,
        message=stt_result.get("message"),
        error_message=tx.error_message,
        created_at=tx.created_at,
    )


@router.get(
    "/sessions/{session_id}/transcriptions",
    response_model=List[TranscriptionResponse],
    summary="List Session Transcriptions",
)
def list_session_transcriptions(
    session_id: str,
    question_id: Optional[str] = Query(None, description="Filter by question ID"),
    question_index: Optional[int] = Query(None, ge=0, description="Filter by question index"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns all speech-to-text transcriptions stored for an interview session."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's transcriptions.")

    query = db.query(InterviewTranscription).filter(InterviewTranscription.session_id == session.id)
    if question_id:
        query = query.filter(InterviewTranscription.question_key == question_id)
    if question_index is not None:
        query = query.filter(InterviewTranscription.question_index == question_index)

    records = query.order_by(InterviewTranscription.question_index.asc(), InterviewTranscription.created_at.asc()).all()
    return [
        TranscriptionResponse(
            id=tx.id,
            session_id=tx.session_id,
            question_key=tx.question_key,
            question_index=tx.question_index,
            question_text=tx.question_text,
            transcript_text=tx.transcript_text,
            audio_filename=tx.audio_filename,
            audio_mime_type=tx.audio_mime_type,
            audio_size_bytes=tx.audio_size_bytes,
            duration_seconds=tx.duration_seconds,
            language=tx.language,
            stt_provider=tx.stt_provider,
            confidence_score=tx.confidence_score,
            word_count=tx.word_count,
            status=tx.status,
            message=None,
            error_message=tx.error_message,
            created_at=tx.created_at,
        )
        for tx in records
    ]


@router.get(
    "/transcriptions/{transcription_id}",
    response_model=TranscriptionResponse,
    summary="Get Single Transcription",
)
def get_transcription(
    transcription_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetches a single transcription record by ID."""
    tx = db.query(InterviewTranscription).filter(InterviewTranscription.id == transcription_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transcription not found.")

    session = db.query(InterviewSession).filter(InterviewSession.id == tx.session_id).first()
    if not session or (
        session.user_id != current_user.id
        and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this transcription.")

    return TranscriptionResponse(
        id=tx.id,
        session_id=tx.session_id,
        question_key=tx.question_key,
        question_index=tx.question_index,
        question_text=tx.question_text,
        transcript_text=tx.transcript_text,
        audio_filename=tx.audio_filename,
        audio_mime_type=tx.audio_mime_type,
        audio_size_bytes=tx.audio_size_bytes,
        duration_seconds=tx.duration_seconds,
        language=tx.language,
        stt_provider=tx.stt_provider,
        confidence_score=tx.confidence_score,
        word_count=tx.word_count,
        status=tx.status,
        message=None,
        error_message=tx.error_message,
        created_at=tx.created_at,
    )


@router.delete(
    "/transcriptions/{transcription_id}",
    summary="Delete Transcription",
)
def delete_transcription(
    transcription_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a transcription record belonging to the current candidate (or admin)."""
    tx = db.query(InterviewTranscription).filter(InterviewTranscription.id == transcription_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transcription not found.")

    session = db.query(InterviewSession).filter(InterviewSession.id == tx.session_id).first()
    if not session or (
        session.user_id != current_user.id
        and current_user.role != UserRole.ADMIN.value
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to delete this transcription.")

    db.delete(tx)
    db.commit()
    return {"deleted": True, "transcription_id": transcription_id}


# =====================================================================
# AI Filler Word Detection Endpoints
# =====================================================================

def _serialize_filler_analysis(row: FillerWordAnalysis) -> FillerWordAnalysisResponse:
    return FillerWordAnalysisResponse(
        id=row.id,
        session_id=row.session_id,
        answer_id=row.answer_id,
        analysis_scope=row.analysis_scope,
        total_words=row.total_words,
        total_filler_words=row.total_filler_words,
        filler_percentage=row.filler_percentage,
        fillers_per_minute=row.fillers_per_minute,
        severity_level=row.severity_level,
        filler_frequency=json.loads(row.filler_frequency or "{}"),
        most_frequent_fillers=json.loads(row.most_frequent_fillers or "[]"),
        suggestions=json.loads(row.suggestions or "[]"),
        ai_summary=row.ai_summary,
        created_at=row.created_at,
    )


@router.post(
    "/filler-analysis/analyze-text",
    response_model=FillerWordAnalysisResponse,
    summary="Analyze Text for Filler Words",
)
def analyze_text_for_fillers(payload: FillerWordAnalyzeTextRequest):
    """Analyzes a standalone transcript snippet for filler words without storing it."""
    res = FillerWordDetectionService.analyze_text(
        transcript=payload.transcript,
        duration_seconds=payload.duration_seconds,
    )
    return FillerWordAnalysisResponse(
        analysis_scope="text",
        total_words=res["total_words"],
        total_filler_words=res["total_filler_words"],
        filler_percentage=res["filler_percentage"],
        fillers_per_minute=res["fillers_per_minute"],
        severity_level=res["severity_level"],
        filler_frequency=res["filler_frequency"],
        most_frequent_fillers=res["most_frequent_fillers"],
        suggestions=res["suggestions"],
        ai_summary=res["ai_summary"],
    )


@router.post(
    "/sessions/{session_id}/filler-analysis",
    response_model=FillerWordAnalysisResponse,
    summary="Run & Store Session Filler Word Analysis",
)
def run_session_filler_analysis(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Analyzes all transcribed/submitted answers for an interview session,
    persists (or updates) both session-level and answer-level filler-word
    analyses in PostgreSQL/SQLite, and returns the aggregate report.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    answers = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == session.id
    ).order_by(InterviewAnswer.created_at.asc()).all()

    # Fallback to completed STT transcriptions if answers haven't been submitted yet
    source_items = []
    if answers:
        for ans in answers:
            source_items.append({"transcript": ans.transcript, "duration_seconds": ans.duration_seconds})
            fw_ans = FillerWordDetectionService.analyze_text(ans.transcript, ans.duration_seconds)
            existing_ans_fw = db.query(FillerWordAnalysis).filter(
                FillerWordAnalysis.session_id == session.id,
                FillerWordAnalysis.answer_id == ans.id,
                FillerWordAnalysis.analysis_scope == "answer",
            ).first()
            if existing_ans_fw:
                existing_ans_fw.total_words = fw_ans["total_words"]
                existing_ans_fw.total_filler_words = fw_ans["total_filler_words"]
                existing_ans_fw.filler_percentage = fw_ans["filler_percentage"]
                existing_ans_fw.fillers_per_minute = fw_ans["fillers_per_minute"]
                existing_ans_fw.severity_level = fw_ans["severity_level"]
                existing_ans_fw.filler_frequency = json.dumps(fw_ans["filler_frequency"])
                existing_ans_fw.most_frequent_fillers = json.dumps(fw_ans["most_frequent_fillers"])
                existing_ans_fw.suggestions = json.dumps(fw_ans["suggestions"])
                existing_ans_fw.ai_summary = fw_ans["ai_summary"]
            else:
                db.add(FillerWordAnalysis(
                    session_id=session.id,
                    answer_id=ans.id,
                    analysis_scope="answer",
                    total_words=fw_ans["total_words"],
                    total_filler_words=fw_ans["total_filler_words"],
                    filler_percentage=fw_ans["filler_percentage"],
                    fillers_per_minute=fw_ans["fillers_per_minute"],
                    severity_level=fw_ans["severity_level"],
                    filler_frequency=json.dumps(fw_ans["filler_frequency"]),
                    most_frequent_fillers=json.dumps(fw_ans["most_frequent_fillers"]),
                    suggestions=json.dumps(fw_ans["suggestions"]),
                    ai_summary=fw_ans["ai_summary"],
                ))
    else:
        txs = db.query(InterviewTranscription).filter(
            InterviewTranscription.session_id == session.id,
            InterviewTranscription.status == "completed",
        ).all()
        for tx in txs:
            source_items.append({"transcript": tx.transcript_text, "duration_seconds": tx.duration_seconds})

    agg = FillerWordDetectionService.analyze_session_answers(source_items)

    session_row = db.query(FillerWordAnalysis).filter(
        FillerWordAnalysis.session_id == session.id,
        FillerWordAnalysis.analysis_scope == "session",
    ).first()
    if session_row:
        session_row.total_words = agg["total_words"]
        session_row.total_filler_words = agg["total_filler_words"]
        session_row.filler_percentage = agg["filler_percentage"]
        session_row.fillers_per_minute = agg["fillers_per_minute"]
        session_row.severity_level = agg["severity_level"]
        session_row.filler_frequency = json.dumps(agg["filler_frequency"])
        session_row.most_frequent_fillers = json.dumps(agg["most_frequent_fillers"])
        session_row.suggestions = json.dumps(agg["suggestions"])
        session_row.ai_summary = agg["ai_summary"]
    else:
        session_row = FillerWordAnalysis(
            session_id=session.id,
            answer_id=None,
            analysis_scope="session",
            total_words=agg["total_words"],
            total_filler_words=agg["total_filler_words"],
            filler_percentage=agg["filler_percentage"],
            fillers_per_minute=agg["fillers_per_minute"],
            severity_level=agg["severity_level"],
            filler_frequency=json.dumps(agg["filler_frequency"]),
            most_frequent_fillers=json.dumps(agg["most_frequent_fillers"]),
            suggestions=json.dumps(agg["suggestions"]),
            ai_summary=agg["ai_summary"],
        )
        db.add(session_row)

    # Keep session aggregate count aligned
    session.filler_words_count = agg["total_filler_words"]
    db.commit()
    db.refresh(session_row)

    return _serialize_filler_analysis(session_row)


@router.get(
    "/sessions/{session_id}/filler-analysis",
    response_model=FillerWordAnalysisResponse,
    summary="Get Session Filler Word Analysis",
)
def get_session_filler_analysis(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves the stored filler-word analysis for an interview session.
    If not yet computed, automatically computes, stores, and returns it.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    row = db.query(FillerWordAnalysis).filter(
        FillerWordAnalysis.session_id == session.id,
        FillerWordAnalysis.analysis_scope == "session",
    ).first()
    if not row:
        return run_session_filler_analysis(session_id=session_id, current_user=current_user, db=db)

    return _serialize_filler_analysis(row)


# =====================================================================
# Vocal Characteristics / Emotion Recognition Endpoints (Consent-Gated)
# =====================================================================

def _serialize_vocal_analysis(row: VocalEmotionAnalysis) -> VocalEmotionAnalysisResponse:
    return VocalEmotionAnalysisResponse(
        id=row.id,
        session_id=row.session_id,
        answer_id=row.answer_id,
        question_index=row.question_index,
        analysis_scope=row.analysis_scope,
        consent_granted=bool(row.consent_granted),
        analysis_source=row.analysis_source,
        speaking_confidence_indicator=row.speaking_confidence_indicator,
        vocal_energy_score=row.vocal_energy_score,
        speech_variation_score=row.speech_variation_score,
        speaking_consistency_score=row.speaking_consistency_score,
        avg_energy_db=row.avg_energy_db,
        silence_ratio=row.silence_ratio,
        duration_seconds=row.duration_seconds,
        estimated_tone_indicators=json.loads(row.estimated_tone_indicators or "{}"),
        uncertainty_level=row.uncertainty_level,
        disclaimer=row.disclaimer or VOCAL_DISCLAIMER,
        feedback=json.loads(row.feedback or "[]"),
        summary=row.summary,
        created_at=row.created_at,
    )


def _refresh_session_vocal_aggregate(db: Session, session_id: str, consent_granted: bool) -> VocalEmotionAnalysis:
    answer_rows = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session_id,
        VocalEmotionAnalysis.analysis_scope == "answer",
        VocalEmotionAnalysis.consent_granted == 1,
    ).all()

    items = [
        {
            "speaking_confidence_indicator": r.speaking_confidence_indicator,
            "vocal_energy_score": r.vocal_energy_score,
            "speech_variation_score": r.speech_variation_score,
            "speaking_consistency_score": r.speaking_consistency_score,
            "avg_energy_db": r.avg_energy_db,
            "silence_ratio": r.silence_ratio,
            "duration_seconds": r.duration_seconds,
            "estimated_tone_indicators": json.loads(r.estimated_tone_indicators or "{}"),
        }
        for r in answer_rows
    ]
    agg = VocalEmotionAnalysisService.aggregate_analyses(items)

    session_row = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session_id,
        VocalEmotionAnalysis.analysis_scope == "session",
    ).first()
    if session_row:
        session_row.consent_granted = 1 if consent_granted else 0
        session_row.analysis_source = agg["analysis_source"]
        session_row.speaking_confidence_indicator = agg["speaking_confidence_indicator"]
        session_row.vocal_energy_score = agg["vocal_energy_score"]
        session_row.speech_variation_score = agg["speech_variation_score"]
        session_row.speaking_consistency_score = agg["speaking_consistency_score"]
        session_row.avg_energy_db = agg["avg_energy_db"]
        session_row.silence_ratio = agg["silence_ratio"]
        session_row.duration_seconds = agg["duration_seconds"]
        session_row.estimated_tone_indicators = json.dumps(agg["estimated_tone_indicators"])
        session_row.uncertainty_level = agg["uncertainty_level"]
        session_row.disclaimer = agg["disclaimer"]
        session_row.feedback = json.dumps(agg["feedback"])
        session_row.summary = agg["summary"]
    else:
        session_row = VocalEmotionAnalysis(
            session_id=session_id,
            answer_id=None,
            question_index=0,
            analysis_scope="session",
            consent_granted=1 if consent_granted else 0,
            analysis_source=agg["analysis_source"],
            speaking_confidence_indicator=agg["speaking_confidence_indicator"],
            vocal_energy_score=agg["vocal_energy_score"],
            speech_variation_score=agg["speech_variation_score"],
            speaking_consistency_score=agg["speaking_consistency_score"],
            avg_energy_db=agg["avg_energy_db"],
            silence_ratio=agg["silence_ratio"],
            duration_seconds=agg["duration_seconds"],
            estimated_tone_indicators=json.dumps(agg["estimated_tone_indicators"]),
            uncertainty_level=agg["uncertainty_level"],
            disclaimer=agg["disclaimer"],
            feedback=json.dumps(agg["feedback"]),
            summary=agg["summary"],
        )
        db.add(session_row)

    db.commit()
    db.refresh(session_row)
    return session_row


@router.post(
    "/sessions/{session_id}/vocal-analysis/consent",
    response_model=VocalEmotionAnalysisResponse,
    summary="Set or Revoke Vocal Analysis Consent",
)
def set_vocal_analysis_consent(
    session_id: str,
    payload: VocalConsentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Allows the candidate to explicitly opt in or revoke consent for vocal
    characteristics analysis. Revoking consent immediately deletes any stored
    vocal analysis estimates for this session.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the candidate can manage vocal analysis consent.")

    if not payload.consent_granted:
        db.query(VocalEmotionAnalysis).filter(
            VocalEmotionAnalysis.session_id == session.id
        ).delete()
        db.commit()
        return VocalEmotionAnalysisResponse(
            session_id=session.id,
            analysis_scope="session",
            consent_granted=False,
            disclaimer=VOCAL_DISCLAIMER,
            feedback=["Consent revoked. All vocal characteristics data for this session has been deleted."],
            summary="Vocal analysis consent is not enabled for this session.",
        )

    session_row = _refresh_session_vocal_aggregate(db, session.id, consent_granted=True)
    return _serialize_vocal_analysis(session_row)


@router.post(
    "/sessions/{session_id}/vocal-analysis",
    response_model=VocalEmotionAnalysisResponse,
    summary="Analyze & Store Vocal Characteristics Telemetry",
)
def submit_vocal_analysis(
    session_id: str,
    payload: VocalAnalysisSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Analyzes live Web Audio API acoustic telemetry for an interview answer.
    Strictly requires explicit candidate consent (`consent_granted=True`).
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    if not payload.consent_granted:
        existing_consent = db.query(VocalEmotionAnalysis).filter(
            VocalEmotionAnalysis.session_id == session.id,
            VocalEmotionAnalysis.analysis_scope == "session",
            VocalEmotionAnalysis.consent_granted == 1,
        ).first()
        if not existing_consent:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Explicit candidate consent is required before analyzing vocal characteristics.",
            )

    res = VocalEmotionAnalysisService.analyze_from_telemetry(
        telemetry=payload.telemetry.model_dump(),
        source="webrtc_telemetry",
    )

    row = VocalEmotionAnalysis(
        session_id=session.id,
        answer_id=payload.answer_id,
        question_index=payload.question_index,
        analysis_scope="answer",
        consent_granted=1,
        analysis_source=res["analysis_source"],
        speaking_confidence_indicator=res["speaking_confidence_indicator"],
        vocal_energy_score=res["vocal_energy_score"],
        speech_variation_score=res["speech_variation_score"],
        speaking_consistency_score=res["speaking_consistency_score"],
        avg_energy_db=res["avg_energy_db"],
        silence_ratio=res["silence_ratio"],
        duration_seconds=res["duration_seconds"],
        estimated_tone_indicators=json.dumps(res["estimated_tone_indicators"]),
        uncertainty_level=res["uncertainty_level"],
        disclaimer=res["disclaimer"],
        feedback=json.dumps(res["feedback"]),
        summary=res["summary"],
    )
    db.add(row)
    db.commit()

    session_row = _refresh_session_vocal_aggregate(db, session.id, consent_granted=True)
    return _serialize_vocal_analysis(session_row)


@router.get(
    "/sessions/{session_id}/vocal-analysis",
    response_model=VocalEmotionAnalysisResponse,
    summary="Get Session Vocal Characteristics Analysis",
)
def get_vocal_analysis(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns stored session-level vocal characteristics estimate if consent was granted."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    row = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session.id,
        VocalEmotionAnalysis.analysis_scope == "session",
        VocalEmotionAnalysis.consent_granted == 1,
    ).first()
    if not row:
        return VocalEmotionAnalysisResponse(
            session_id=session.id,
            analysis_scope="session",
            consent_granted=False,
            disclaimer=VOCAL_DISCLAIMER,
            feedback=["Opt in to Voice Tone Analysis during the mock interview to generate vocal coaching estimates."],
            summary="No vocal characteristics analysis available (consent not enabled or no voice data recorded).",
        )

    return _serialize_vocal_analysis(row)


@router.delete(
    "/sessions/{session_id}/vocal-analysis",
    summary="Delete Session Vocal Analysis Data",
)
def delete_vocal_analysis(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Privacy control: permanently deletes all vocal analysis data for the session."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the candidate or admin can delete vocal analysis data.")

    deleted_count = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session.id
    ).delete()
    db.commit()
    return {"deleted": True, "session_id": session_id, "records_removed": deleted_count}


# =====================================================================
# Eye-Contact Tracking Endpoints (Numerical Only — No Raw Video/Images)
# =====================================================================

def _serialize_eye_contact(row: EyeContactAnalysis) -> EyeContactAnalysisResponse:
    return EyeContactAnalysisResponse(
        id=row.id,
        session_id=row.session_id,
        consent_granted=bool(row.consent_granted),
        tracker_engine=row.tracker_engine,
        total_tracked_seconds=row.total_tracked_seconds,
        looking_at_camera_seconds=row.looking_at_camera_seconds,
        looking_away_seconds=row.looking_away_seconds,
        face_missing_seconds=row.face_missing_seconds,
        eye_contact_percentage=row.eye_contact_percentage,
        looking_away_count=row.looking_away_count,
        longest_away_seconds=row.longest_away_seconds,
        engagement_level=row.engagement_level,
        gaze_direction_counts=json.loads(row.gaze_direction_counts or "{}"),
        suggestions=json.loads(row.suggestions or "[]"),
        privacy_note=row.privacy_note or EYE_CONTACT_PRIVACY_NOTE,
        summary=row.summary,
        updated_at=row.updated_at,
    )


@router.post(
    "/sessions/{session_id}/eye-contact",
    response_model=EyeContactAnalysisResponse,
    summary="Save Numerical Eye-Contact Metrics",
)
def save_eye_contact_metrics(
    session_id: str,
    payload: EyeContactMetricsSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Persists strictly numerical eye-contact metrics computed locally in the browser.
    No raw webcam recordings or images are accepted or stored.
    Requires explicit candidate consent (`consent_granted=True`).
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    if not payload.consent_granted:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit webcam permission and eye-contact tracking consent are required.",
        )

    evaluated = EyeContactTrackingService.evaluate_metrics(
        total_tracked_seconds=payload.total_tracked_seconds,
        looking_at_camera_seconds=payload.looking_at_camera_seconds,
        looking_away_seconds=payload.looking_away_seconds,
        face_missing_seconds=payload.face_missing_seconds,
        looking_away_count=payload.looking_away_count,
        longest_away_seconds=payload.longest_away_seconds,
        gaze_direction_counts=payload.gaze_direction_counts,
    )

    row = db.query(EyeContactAnalysis).filter(EyeContactAnalysis.session_id == session.id).first()
    if row:
        row.consent_granted = 1
        row.tracker_engine = payload.tracker_engine
        row.total_tracked_seconds = evaluated["total_tracked_seconds"]
        row.looking_at_camera_seconds = evaluated["looking_at_camera_seconds"]
        row.looking_away_seconds = evaluated["looking_away_seconds"]
        row.face_missing_seconds = evaluated["face_missing_seconds"]
        row.eye_contact_percentage = evaluated["eye_contact_percentage"]
        row.looking_away_count = evaluated["looking_away_count"]
        row.longest_away_seconds = evaluated["longest_away_seconds"]
        row.engagement_level = evaluated["engagement_level"]
        row.gaze_direction_counts = json.dumps(evaluated["gaze_direction_counts"])
        row.suggestions = json.dumps(evaluated["suggestions"])
        row.privacy_note = evaluated["privacy_note"]
        row.summary = evaluated["summary"]
    else:
        row = EyeContactAnalysis(
            session_id=session.id,
            consent_granted=1,
            tracker_engine=payload.tracker_engine,
            total_tracked_seconds=evaluated["total_tracked_seconds"],
            looking_at_camera_seconds=evaluated["looking_at_camera_seconds"],
            looking_away_seconds=evaluated["looking_away_seconds"],
            face_missing_seconds=evaluated["face_missing_seconds"],
            eye_contact_percentage=evaluated["eye_contact_percentage"],
            looking_away_count=evaluated["looking_away_count"],
            longest_away_seconds=evaluated["longest_away_seconds"],
            engagement_level=evaluated["engagement_level"],
            gaze_direction_counts=json.dumps(evaluated["gaze_direction_counts"]),
            suggestions=json.dumps(evaluated["suggestions"]),
            privacy_note=evaluated["privacy_note"],
            summary=evaluated["summary"],
        )
        db.add(row)

    db.commit()
    db.refresh(row)
    return _serialize_eye_contact(row)


@router.get(
    "/sessions/{session_id}/eye-contact",
    response_model=EyeContactAnalysisResponse,
    summary="Get Eye-Contact Tracking Metrics",
)
def get_eye_contact_metrics(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns stored numerical eye-contact metrics for an interview session."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    row = db.query(EyeContactAnalysis).filter(
        EyeContactAnalysis.session_id == session.id,
        EyeContactAnalysis.consent_granted == 1,
    ).first()
    if not row:
        return EyeContactAnalysisResponse(
            session_id=session.id,
            consent_granted=False,
            privacy_note=EYE_CONTACT_PRIVACY_NOTE,
            suggestions=["Enable Eye-Contact Tracking with webcam permission during your mock interview to collect engagement statistics."],
            summary="No eye-contact tracking data recorded for this session.",
        )

    return _serialize_eye_contact(row)


@router.delete(
    "/sessions/{session_id}/eye-contact",
    summary="Delete Eye-Contact Tracking Data",
)
def delete_eye_contact_metrics(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Privacy control: deletes numerical eye-contact metrics for the session."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the candidate or admin can delete eye-contact data.")

    deleted = db.query(EyeContactAnalysis).filter(EyeContactAnalysis.session_id == session.id).delete()
    db.commit()
    return {"deleted": True, "session_id": session_id, "records_removed": deleted}


# =====================================================================
# Comprehensive AI Interview Scoring & Evaluation Engine Endpoints
# =====================================================================

def _serialize_evaluation(row: InterviewEvaluation) -> InterviewEvaluationResponse:
    return InterviewEvaluationResponse(
        id=row.id,
        session_id=row.session_id,
        user_id=row.user_id,
        overall_score=row.overall_score,
        performance_tier=row.performance_tier,
        scoring_weights=json.loads(row.scoring_weights or "{}"),
        category_scores={
            "answer_relevance": row.answer_relevance_score,
            "keyword_skill_match": row.keyword_skill_score,
            "answer_completeness": row.answer_completeness_score,
            "communication_clarity": row.communication_clarity_score,
            "speech_pace": row.speech_pace_score,
            "filler_word_control": row.filler_word_control_score,
        },
        question_evaluations=json.loads(row.question_evaluations or "[]"),
        strengths=json.loads(row.strengths or "[]"),
        weaknesses=json.loads(row.weaknesses or "[]"),
        recommendations=json.loads(row.recommendations or "[]"),
        optional_context_notes=json.loads(row.optional_context_notes or "[]"),
        ai_feedback=row.ai_feedback,
        updated_at=row.updated_at,
    )


def _compute_and_store_evaluation(
    db: Session,
    session: InterviewSession,
    custom_weights: Optional[Dict[str, float]] = None,
) -> InterviewEvaluation:
    answers = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == session.id
    ).order_by(InterviewAnswer.created_at.asc()).all()

    answer_dicts = [
        {
            "id": a.id,
            "question_id": a.question_id,
            "question_text": a.question_text,
            "category": a.category,
            "transcript": a.transcript,
            "duration_seconds": a.duration_seconds,
        }
        for a in answers
    ]

    try:
        req_skills = json.loads(session.required_skills or "[]")
    except Exception:
        req_skills = []

    try:
        gen_qs = json.loads(session.generated_questions or "[]")
    except Exception:
        gen_qs = []

    # Optional non-scoring coaching notes from consented modules (0% score weight!)
    context_notes: List[str] = []
    vocal_row = db.query(VocalEmotionAnalysis).filter(
        VocalEmotionAnalysis.session_id == session.id,
        VocalEmotionAnalysis.analysis_scope == "session",
        VocalEmotionAnalysis.consent_granted == 1,
    ).first()
    if vocal_row:
        context_notes.append(
            f"Optional vocal coaching context (0% weight): confidence indicator {vocal_row.speaking_confidence_indicator}/100, "
            f"energy {vocal_row.vocal_energy_score}/100 (uncertain AI estimate; excluded from score)."
        )

    eye_row = db.query(EyeContactAnalysis).filter(
        EyeContactAnalysis.session_id == session.id,
        EyeContactAnalysis.consent_granted == 1,
    ).first()
    if eye_row:
        context_notes.append(
            f"Optional camera engagement context (0% weight): {eye_row.eye_contact_percentage}% estimated eye contact "
            f"(excluded from score)."
        )

    result = InterviewEvaluationEngine.evaluate_session(
        answers=answer_dicts,
        required_skills=req_skills,
        generated_questions=gen_qs,
        custom_weights=custom_weights,
        optional_context_notes=context_notes,
    )

    cats = result["category_scores"]
    row = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session.id).first()
    if row:
        row.overall_score = result["overall_score"]
        row.performance_tier = result["performance_tier"]
        row.answer_relevance_score = cats["answer_relevance"]
        row.keyword_skill_score = cats["keyword_skill_match"]
        row.answer_completeness_score = cats["answer_completeness"]
        row.communication_clarity_score = cats["communication_clarity"]
        row.speech_pace_score = cats["speech_pace"]
        row.filler_word_control_score = cats["filler_word_control"]
        row.scoring_weights = json.dumps(result["scoring_weights"])
        row.question_evaluations = json.dumps(result["question_evaluations"])
        row.strengths = json.dumps(result["strengths"])
        row.weaknesses = json.dumps(result["weaknesses"])
        row.recommendations = json.dumps(result["recommendations"])
        row.optional_context_notes = json.dumps(result["optional_context_notes"])
        row.ai_feedback = result["ai_feedback"]
    else:
        row = InterviewEvaluation(
            session_id=session.id,
            user_id=session.user_id,
            overall_score=result["overall_score"],
            performance_tier=result["performance_tier"],
            answer_relevance_score=cats["answer_relevance"],
            keyword_skill_score=cats["keyword_skill_match"],
            answer_completeness_score=cats["answer_completeness"],
            communication_clarity_score=cats["communication_clarity"],
            speech_pace_score=cats["speech_pace"],
            filler_word_control_score=cats["filler_word_control"],
            scoring_weights=json.dumps(result["scoring_weights"]),
            question_evaluations=json.dumps(result["question_evaluations"]),
            strengths=json.dumps(result["strengths"]),
            weaknesses=json.dumps(result["weaknesses"]),
            recommendations=json.dumps(result["recommendations"]),
            optional_context_notes=json.dumps(result["optional_context_notes"]),
            ai_feedback=result["ai_feedback"],
        )
        db.add(row)

    # Sync overall score & feedback back onto the parent session record
    session.overall_score = result["overall_score"]
    session.strengths = json.dumps(result["strengths"])
    session.improvements = json.dumps(result["weaknesses"])
    session.recommendations = json.dumps(result["recommendations"])

    db.commit()
    db.refresh(row)
    return row


@router.get("/evaluation/weights", summary="Get Transparent Evaluation Scoring Weights")
def get_evaluation_weights():
    """Returns the configured scoring categories, default weights, and ethical exclusions."""
    return InterviewEvaluationEngine.get_criteria_info()


@router.post(
    "/sessions/{session_id}/evaluate",
    response_model=InterviewEvaluationResponse,
    summary="Run Comprehensive AI Interview Evaluation",
)
def run_session_evaluation(
    session_id: str,
    payload: Optional[EvaluationRunRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Evaluates all interview responses using transparent weighted criteria
    (relevance, skills, completeness, clarity, pace, filler control),
    persists results in PostgreSQL/SQLite, and returns the full breakdown.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    custom_weights = payload.custom_weights if payload else None
    row = _compute_and_store_evaluation(db, session, custom_weights=custom_weights)
    NotificationService.notify_new_feedback(db, session, row.overall_score, row.performance_tier)
    return _serialize_evaluation(row)


@router.get(
    "/sessions/{session_id}/evaluation",
    response_model=InterviewEvaluationResponse,
    summary="Get Stored Interview Evaluation",
)
def get_session_evaluation(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves stored comprehensive evaluation (auto-computes if not yet stored)."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.user_id != current_user.id and current_user.role not in (UserRole.ADMIN.value, UserRole.RECRUITER.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another candidate's session.")

    row = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session.id).first()
    if not row:
        row = _compute_and_store_evaluation(db, session)

    return _serialize_evaluation(row)


# =====================================================================
# Candidate Analytics Dashboard Endpoint (Real DB Queries — Zero Dummy Data)
# =====================================================================

@router.get(
    "/analytics/candidate",
    response_model=CandidateAnalyticsResponse,
    summary="Get Candidate Interview Analytics Dashboard Data",
)
def get_candidate_analytics(
    start_date: Optional[str] = Query(None, description="ISO date YYYY-MM-DD (inclusive)"),
    end_date: Optional[str] = Query(None, description="ISO date YYYY-MM-DD (inclusive)"),
    range_days: Optional[int] = Query(None, ge=1, le=3650, description="Quick filter for last N days"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Aggregates real interview performance statistics for the authenticated candidate
    from PostgreSQL/SQLite: completed counts, average scores, communication cadence,
    filler-word statistics, score trend over time, and evaluation skill trends.
    """
    from datetime import timedelta
    from collections import Counter

    query = db.query(InterviewSession).filter(InterviewSession.user_id == current_user.id)

    parsed_start: Optional[datetime] = None
    parsed_end: Optional[datetime] = None

    if range_days is not None and not start_date:
        parsed_start = datetime.now(timezone.utc) - timedelta(days=range_days)
    elif start_date:
        try:
            parsed_start = datetime.strptime(start_date.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="start_date must be YYYY-MM-DD.")

    if end_date:
        try:
            parsed_end = datetime.strptime(end_date.strip(), "%Y-%m-%d").replace(
                hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc
            )
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_date must be YYYY-MM-DD.")

    # SQLite stores naive UTC timestamps cleanly; strip tzinfo only if needed during Python comparison
    all_sessions = query.order_by(InterviewSession.created_at.asc()).all()

    filtered_sessions: List[InterviewSession] = []
    for s in all_sessions:
        ts = s.created_at
        if ts is None:
            continue
        ts_utc = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
        if parsed_start and ts_utc < parsed_start:
            continue
        if parsed_end and ts_utc > parsed_end:
            continue
        filtered_sessions.append(s)

    completed_sessions = [s for s in filtered_sessions if s.status == "completed"]
    total_sessions = len(filtered_sessions)
    total_completed = len(completed_sessions)
    completion_rate = round((total_completed / total_sessions) * 100.0, 1) if total_sessions > 0 else 0.0

    avg_score = round(
        sum(s.overall_score for s in completed_sessions) / total_completed, 1
    ) if total_completed > 0 else 0.0
    best_score = round(max((s.overall_score for s in completed_sessions), default=0.0), 1)
    score_delta = 0.0
    if total_completed >= 2:
        score_delta = round(completed_sessions[-1].overall_score - completed_sessions[0].overall_score, 1)

    avg_wpm = round(
        sum(s.cadence_wpm for s in completed_sessions if s.cadence_wpm > 0)
        / max(1, len([s for s in completed_sessions if s.cadence_wpm > 0])),
        1,
    ) if completed_sessions else 0.0

    avg_clarity = round(
        sum(s.clarity_score for s in completed_sessions if s.clarity_score > 0)
        / max(1, len([s for s in completed_sessions if s.clarity_score > 0])),
        1,
    ) if completed_sessions else 0.0

    avg_star = round(
        sum(s.star_score for s in completed_sessions if s.star_score > 0)
        / max(1, len([s for s in completed_sessions if s.star_score > 0])),
        1,
    ) if completed_sessions else 0.0

    # Aggregate filler-word analyses across filtered sessions
    session_ids = [s.id for s in filtered_sessions]
    filler_rows: List[FillerWordAnalysis] = []
    eval_rows: List[InterviewEvaluation] = []
    if session_ids:
        filler_rows = db.query(FillerWordAnalysis).filter(
            FillerWordAnalysis.session_id.in_(session_ids),
            FillerWordAnalysis.analysis_scope == "session",
        ).all()
        eval_rows = db.query(InterviewEvaluation).filter(
            InterviewEvaluation.session_id.in_(session_ids)
        ).all()

    eval_by_session = {e.session_id: e for e in eval_rows}
    fw_by_session = {f.session_id: f for f in filler_rows}

    total_fillers = 0
    total_words = 0
    word_counter: Counter = Counter()
    for s in filtered_sessions:
        fw = fw_by_session.get(s.id)
        if fw:
            total_fillers += int(fw.total_filler_words or 0)
            total_words += int(fw.total_words or 0)
            try:
                freq = json.loads(fw.filler_frequency or "{}")
                for k, v in freq.items():
                    word_counter[k] += int(v)
            except Exception:
                pass
        else:
            total_fillers += int(s.filler_words_count or 0)

    avg_filler_pct = round((total_fillers / max(total_words, 1)) * 100.0, 2) if total_words > 0 else 0.0
    top_fillers = [
        {"word": w, "count": c}
        for w, c in word_counter.most_common(8)
    ]

    # Category averages from stored evaluations
    cat_keys = [
        "answer_relevance",
        "keyword_skill_match",
        "answer_completeness",
        "communication_clarity",
        "speech_pace",
        "filler_word_control",
    ]
    cat_sums = {k: 0.0 for k in cat_keys}
    cat_count = len(eval_rows)
    for ev in eval_rows:
        cat_sums["answer_relevance"] += ev.answer_relevance_score
        cat_sums["keyword_skill_match"] += ev.keyword_skill_score
        cat_sums["answer_completeness"] += ev.answer_completeness_score
        cat_sums["communication_clarity"] += ev.communication_clarity_score
        cat_sums["speech_pace"] += ev.speech_pace_score
        cat_sums["filler_word_control"] += ev.filler_word_control_score

    category_averages = {
        k: (round(cat_sums[k] / cat_count, 1) if cat_count > 0 else 0.0)
        for k in cat_keys
    }

    score_trend: List[Dict[str, Any]] = []
    skill_trend: List[Dict[str, Any]] = []
    session_list: List[Dict[str, Any]] = []

    def _performance_rating(score: float) -> str:
        if score >= 90:
            return "Excellent"
        if score >= 75:
            return "Good"
        if score >= 60:
            return "Average"
        if score >= 40:
            return "Needs Improvement"
        return "Poor"

    def _compute_pillars_for_session(s: InterviewSession, ev: Optional[InterviewEvaluation], vocal: Optional[VocalEmotionAnalysis]):
        if ev:
            comm = round((ev.communication_clarity_score * 0.45) + (ev.speech_pace_score * 0.30) + (ev.filler_word_control_score * 0.25), 1)
            conf_base = (ev.answer_completeness_score * 0.55) + (ev.speech_pace_score * 0.45)
            conf = round((conf_base * 0.65) + (vocal.speaking_confidence_indicator * 0.35), 1) if vocal else round(conf_base, 1)
            tech = round((ev.answer_relevance_score * 0.55) + (ev.keyword_skill_score * 0.45), 1)
            prof = round((ev.filler_word_control_score * 0.45) + (ev.communication_clarity_score * 0.35) + (ev.answer_completeness_score * 0.20), 1)
        else:
            comm = round(float(s.clarity_score or 0.0), 1)
            conf = round(float(vocal.speaking_confidence_indicator if vocal else (s.star_score or s.overall_score or 0.0)), 1)
            tech = round(float(s.technical_score or s.overall_score or 0.0), 1)
            prof = round(float(s.clarity_score or s.overall_score or 0.0), 1)
        overall_w = round((comm * 0.30) + (conf * 0.25) + (tech * 0.30) + (prof * 0.15), 1)
        return {
            "communication": comm,
            "confidence": conf,
            "technical_relevance": tech,
            "professionalism": prof,
            "overall": overall_w,
            "rating": _performance_rating(overall_w),
        }

    # Fetch consented vocal estimates for Confidence pillar context if available
    vocal_by_session: Dict[str, VocalEmotionAnalysis] = {}
    if session_ids:
        v_rows = db.query(VocalEmotionAnalysis).filter(
            VocalEmotionAnalysis.session_id.in_(session_ids),
            VocalEmotionAnalysis.analysis_scope == "session",
            VocalEmotionAnalysis.consent_granted == 1,
        ).all()
        vocal_by_session = {v.session_id: v for v in v_rows}

    pillar_comm_list: List[float] = []
    pillar_conf_list: List[float] = []
    pillar_tech_list: List[float] = []
    pillar_prof_list: List[float] = []
    pillar_overall_list: List[float] = []
    matched_skill_counter: Counter = Counter()
    missing_skill_counter: Counter = Counter()
    rec_seen: List[str] = []

    for s in filtered_sessions:
        date_label = (s.completed_at or s.created_at).strftime("%Y-%m-%d") if (s.completed_at or s.created_at) else ""
        ev = eval_by_session.get(s.id)
        fw = fw_by_session.get(s.id)
        vocal = vocal_by_session.get(s.id)
        pillars = _compute_pillars_for_session(s, ev, vocal)

        if s.status == "completed":
            pillar_comm_list.append(pillars["communication"])
            pillar_conf_list.append(pillars["confidence"])
            pillar_tech_list.append(pillars["technical_relevance"])
            pillar_prof_list.append(pillars["professionalism"])
            pillar_overall_list.append(pillars["overall"])

            score_trend.append({
                "session_id": s.id,
                "date": date_label,
                "role_title": s.role_title,
                "overall_score": pillars["overall"],
                "communication_score": pillars["communication"],
                "confidence_score": pillars["confidence"],
                "technical_relevance_score": pillars["technical_relevance"],
                "professionalism_score": pillars["professionalism"],
                "performance_rating": pillars["rating"],
                "clarity_score": round(s.clarity_score, 1),
                "cadence_wpm": round(s.cadence_wpm, 1),
            })

        if ev:
            skill_trend.append({
                "session_id": s.id,
                "date": date_label,
                "answer_relevance": round(ev.answer_relevance_score, 1),
                "keyword_skill_match": round(ev.keyword_skill_score, 1),
                "answer_completeness": round(ev.answer_completeness_score, 1),
                "communication_clarity": round(ev.communication_clarity_score, 1),
                "speech_pace": round(ev.speech_pace_score, 1),
                "filler_word_control": round(ev.filler_word_control_score, 1),
            })
            try:
                for qev in json.loads(ev.question_evaluations or "[]"):
                    for sk in (qev.get("matched_skills") or []):
                        matched_skill_counter[sk] += 1
                    for sk in (qev.get("missing_skills") or []):
                        missing_skill_counter[sk] += 1
            except Exception:
                pass
            try:
                for r_txt in json.loads(ev.recommendations or "[]"):
                    if r_txt and r_txt not in rec_seen:
                        rec_seen.append(r_txt)
            except Exception:
                pass

        session_list.append({
            "session_id": s.id,
            "date": date_label,
            "title": s.title or f"{s.role_title} Interview",
            "role_title": s.role_title,
            "interview_type": s.interview_type or "mixed",
            "difficulty": s.difficulty,
            "status": s.status,
            "overall_score": pillars["overall"] if s.status == "completed" else round(s.overall_score, 1),
            "performance_rating": pillars["rating"] if s.status == "completed" else None,
            "communication_score": pillars["communication"] if s.status == "completed" else None,
            "confidence_score": pillars["confidence"] if s.status == "completed" else None,
            "technical_relevance_score": pillars["technical_relevance"] if s.status == "completed" else None,
            "professionalism_score": pillars["professionalism"] if s.status == "completed" else None,
            "cadence_wpm": round(s.cadence_wpm, 1),
            "filler_words_count": int(fw.total_filler_words) if fw else int(s.filler_words_count or 0),
            "filler_percentage": round(fw.filler_percentage, 2) if fw else 0.0,
        })

    # Compute overall weighted pillars across completed sessions
    n_comp = len(pillar_overall_list)
    avg_comm_p = round(sum(pillar_comm_list) / n_comp, 1) if n_comp else 0.0
    avg_conf_p = round(sum(pillar_conf_list) / n_comp, 1) if n_comp else 0.0
    avg_tech_p = round(sum(pillar_tech_list) / n_comp, 1) if n_comp else 0.0
    avg_prof_p = round(sum(pillar_prof_list) / n_comp, 1) if n_comp else 0.0
    avg_overall_p = round((avg_comm_p * 0.30) + (avg_conf_p * 0.25) + (avg_tech_p * 0.30) + (avg_prof_p * 0.15), 1) if n_comp else 0.0
    overall_rating = _performance_rating(avg_overall_p) if n_comp else "No Data"
    weighted_delta = round(pillar_overall_list[-1] - pillar_overall_list[0], 1) if n_comp >= 2 else 0.0
    weighted_best = round(max(pillar_overall_list, default=0.0), 1)

    # Strongest & Weakest skills derived from real DB data
    strongest_skills = [sk for sk, _ in matched_skill_counter.most_common(5)]
    weakest_skills = [sk for sk, _ in missing_skill_counter.most_common(5) if sk not in matched_skill_counter]
    if not strongest_skills and eval_rows:
        cat_label_map = {
            "answer_relevance": "Answer Relevance",
            "keyword_skill_match": "Technical Skill Match",
            "answer_completeness": "Answer Completeness",
            "communication_clarity": "Communication Clarity",
            "speech_pace": "Speech Pace",
            "filler_word_control": "Filler-Word Control",
        }
        sorted_cats = sorted(category_averages.items(), key=lambda x: x[1], reverse=True)
        strongest_skills = [cat_label_map[k] for k, v in sorted_cats[:3] if v > 0]
        weakest_skills = [cat_label_map[k] for k, v in sorted_cats[-2:] if v > 0 and k not in dict(sorted_cats[:3])]

    # Performance Distribution across exact project rating rubric
    rating_distribution: Dict[str, int] = {
        "Excellent": 0,
        "Good": 0,
        "Average": 0,
        "Needs Improvement": 0,
        "Poor": 0,
    }
    for sc in pillar_overall_list:
        rating_distribution[_performance_rating(sc)] += 1

    # Performance Comparison: Previous Average vs Latest Interview
    comparison: Dict[str, Any] = {"has_previous": False, "previous_avg": {}, "latest": {}}
    if n_comp >= 1:
        comparison["latest"] = {
            "overall": pillar_overall_list[-1],
            "communication": pillar_comm_list[-1],
            "confidence": pillar_conf_list[-1],
            "technical_relevance": pillar_tech_list[-1],
            "professionalism": pillar_prof_list[-1],
        }
    if n_comp >= 2:
        prev_n = n_comp - 1
        comparison["has_previous"] = True
        comparison["previous_avg"] = {
            "overall": round(sum(pillar_overall_list[:-1]) / prev_n, 1),
            "communication": round(sum(pillar_comm_list[:-1]) / prev_n, 1),
            "confidence": round(sum(pillar_conf_list[:-1]) / prev_n, 1),
            "technical_relevance": round(sum(pillar_tech_list[:-1]) / prev_n, 1),
            "professionalism": round(sum(pillar_prof_list[:-1]) / prev_n, 1),
        }

    # Communication Analysis breakdown (0-100 scale, real DB data)
    comm_clarity_val = category_averages.get("communication_clarity", 0.0) or avg_clarity
    comm_grammar_val = round((comm_clarity_val * 0.6) + (category_averages.get("answer_completeness", 0.0) * 0.4), 1) if eval_rows else comm_clarity_val
    comm_filler_ctrl = category_averages.get("filler_word_control", 0.0) if eval_rows else (round(max(0.0, 100.0 - (avg_filler_pct * 10.0)), 1) if total_words > 0 else 0.0)
    comm_pace_val = category_averages.get("speech_pace", 0.0) if eval_rows else 0.0
    communication_analysis = {
        "speech_clarity": round(comm_clarity_val, 1),
        "grammar_quality": round(comm_grammar_val, 1),
        "filler_control": round(comm_filler_ctrl, 1),
        "speaking_pace": round(comm_pace_val, 1),
    }

    # Confidence Analysis breakdown (uses ONLY real consented vocal/eye-contact data when present)
    eye_rows: List[EyeContactAnalysis] = []
    if session_ids:
        eye_rows = db.query(EyeContactAnalysis).filter(
            EyeContactAnalysis.session_id.in_(session_ids),
            EyeContactAnalysis.consent_granted == 1,
        ).all()
    vocal_vals = [v.speaking_confidence_indicator for v in vocal_by_session.values()]
    eye_vals = [e.eye_contact_percentage for e in eye_rows]
    hesitation_ctrl = round(max(0.0, min(100.0, 100.0 - (avg_filler_pct * 11.0))), 1) if total_words > 0 else 0.0
    confidence_analysis = {
        "confidence_indicator": round(sum(vocal_vals) / len(vocal_vals), 1) if vocal_vals else avg_conf_p,
        "has_vocal_data": len(vocal_vals) > 0,
        "eye_contact_consistency": round(sum(eye_vals) / len(eye_vals), 1) if eye_vals else None,
        "has_eye_contact_data": len(eye_vals) > 0,
        "hesitation_control": hesitation_ctrl,
    }

    # Reverse session list for newest-first table display
    session_list.reverse()

    return CandidateAnalyticsResponse(
        candidate_name=current_user.full_name or "Candidate",
        filter_start_date=parsed_start.strftime("%Y-%m-%d") if parsed_start else None,
        filter_end_date=parsed_end.strftime("%Y-%m-%d") if parsed_end else None,
        summary={
            "total_sessions": total_sessions,
            "total_completed": total_completed,
            "completion_rate": completion_rate,
            "average_score": avg_overall_p if n_comp else avg_score,
            "best_score": weighted_best if n_comp else best_score,
            "score_improvement": weighted_delta if n_comp >= 2 else score_delta,
            "performance_rating": overall_rating,
        },
        weighted_pillars={
            "communication_score": avg_comm_p,
            "confidence_score": avg_conf_p,
            "technical_relevance_score": avg_tech_p,
            "professionalism_score": avg_prof_p,
            "overall_weighted_score": avg_overall_p,
            "performance_rating": overall_rating,
            "weights": {
                "communication": 0.30,
                "confidence": 0.25,
                "technical_relevance": 0.30,
                "professionalism": 0.15,
            },
        },
        communication={
            "average_wpm": avg_wpm,
            "target_wpm_min": 115,
            "target_wpm_max": 160,
            "average_clarity": avg_clarity,
            "average_star": avg_star,
        },
        communication_analysis=communication_analysis,
        confidence_analysis=confidence_analysis,
        comparison=comparison,
        rating_distribution=rating_distribution,
        filler_stats={
            "total_filler_words": total_fillers,
            "total_words_analyzed": total_words,
            "average_filler_percentage": avg_filler_pct,
            "top_filler_words": top_fillers,
        },
        category_averages=category_averages,
        strongest_skills=strongest_skills,
        weakest_skills=weakest_skills,
        recommendations=rec_seen[:6],
        score_trend=score_trend,
        skill_trend=skill_trend,
        sessions=session_list,
    )


# =====================================================================
# Reports Archive & Real PDF Download Endpoints
# =====================================================================

@router.get("/reports", summary="List Previous Completed Interview Reports")
def list_candidate_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists all completed interview reports accessible to the authenticated candidate."""
    sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.user_id == current_user.id,
            InterviewSession.status == "completed",
        )
        .order_by(InterviewSession.completed_at.desc(), InterviewSession.created_at.desc())
        .all()
    )
    return [
        {
            "session_id": s.id,
            "title": s.title or f"{s.role_title} Interview",
            "role_title": s.role_title,
            "difficulty": s.difficulty,
            "overall_score": round(float(s.overall_score or 0.0), 1),
            "cadence_wpm": round(float(s.cadence_wpm or 0.0), 1),
            "filler_words_count": int(s.filler_words_count or 0),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "report_url": f"/candidate-assessment-report?session_id={s.id}",
            "pdf_url": f"/api/v1/interviews/sessions/{s.id}/report/pdf",
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}/report/pdf", summary="Download Assessment Report as PDF")
def download_assessment_report_pdf(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generates and streams a real downloadable PDF assessment report."""
    from fastapi.responses import Response

    report_obj = get_assessment_report(session_id=session_id, current_user=current_user, db=db)
    report_dict = report_obj.model_dump(mode="json")

    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if session:
        cand_user = db.query(User).filter(User.id == session.user_id).first()
        report_dict["candidate_email"] = cand_user.email if cand_user else ""
        report_dict["interview_type"] = session.interview_type or "mixed"

        ev = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session.id).first()
        vocal = db.query(VocalEmotionAnalysis).filter(
            VocalEmotionAnalysis.session_id == session.id,
            VocalEmotionAnalysis.analysis_scope == "session",
            VocalEmotionAnalysis.consent_granted == 1,
        ).first()
        if ev:
            comm = round((ev.communication_clarity_score * 0.45) + (ev.speech_pace_score * 0.30) + (ev.filler_word_control_score * 0.25), 1)
            conf_base = (ev.answer_completeness_score * 0.55) + (ev.speech_pace_score * 0.45)
            conf = round((conf_base * 0.65) + (vocal.speaking_confidence_indicator * 0.35), 1) if vocal else round(conf_base, 1)
            tech = round((ev.answer_relevance_score * 0.55) + (ev.keyword_skill_score * 0.45), 1)
            prof = round((ev.filler_word_control_score * 0.45) + (ev.communication_clarity_score * 0.35) + (ev.answer_completeness_score * 0.20), 1)
        else:
            comm = round(float(session.clarity_score or 0.0), 1)
            conf = round(float(vocal.speaking_confidence_indicator if vocal else (session.star_score or session.overall_score or 0.0)), 1)
            tech = round(float(session.technical_score or session.overall_score or 0.0), 1)
            prof = round(float(session.clarity_score or session.overall_score or 0.0), 1)
        overall_w = round((comm * 0.30) + (conf * 0.25) + (tech * 0.30) + (prof * 0.15), 1)
        rating = "Excellent" if overall_w >= 90 else ("Good" if overall_w >= 75 else ("Average" if overall_w >= 60 else ("Needs Improvement" if overall_w >= 40 else "Poor")))
        report_dict["weighted_pillars"] = {
            "communication_score": comm,
            "confidence_score": conf,
            "technical_relevance_score": tech,
            "professionalism_score": prof,
            "overall_weighted_score": overall_w,
            "performance_rating": rating,
        }

        # Derive recommended practice topics from real session skills & weaknesses
        topics: List[str] = []
        try:
            for sk in json.loads(session.required_skills or "[]")[:3]:
                topics.append(f"{sk} — core concepts, trade-offs, and practical examples")
        except Exception:
            pass
        if prof < 75:
            topics.append("Concise STAR storytelling and filler-word reduction drills")
        if comm < 75:
            topics.append("Measured speaking cadence practice (target: 115–160 WPM)")
        if tech < 75:
            topics.append("Structured technical deep-dives tailored to your target role")
        if not topics:
            topics.append("Advanced system design trade-offs and quantified business impact")
        report_dict["recommended_practice_topics"] = topics

        NotificationService.notify_report_generated(db, session)

    pdf_bytes = PDFReportService.generate_assessment_pdf(report_dict)
    safe_role = "".join(c if c.isalnum() else "_" for c in (report_obj.role_title or "Interview"))[:30]
    filename = f"SmartHire_Report_{safe_role}_{session_id[:8]}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


# =====================================================================
# Question-Wise AI Interview Answer Evaluation Endpoints
# =====================================================================

def _serialize_q_eval(row: QuestionAnswerEvaluation) -> Dict[str, Any]:
    def _jload(raw, default):
        try:
            return json.loads(raw) if raw else default
        except Exception:
            return default

    return {
        "id": row.id,
        "session_id": row.session_id,
        "question_index": row.question_index,
        "question_key": row.question_key,
        "question_text": row.question_text,
        "category": row.category,
        "difficulty": row.difficulty,
        "related_skill": row.related_skill,
        "candidate_answer": row.candidate_answer,
        "evaluation_status": row.evaluation_status,
        "score_out_of_10": row.score_out_of_10,
        "criteria_scores": _jload(row.criteria_scores, {}),
        "what_went_well": _jload(row.what_went_well, []),
        "what_was_missing": _jload(row.what_was_missing, []),
        "technical_mistakes": _jload(row.technical_mistakes, []),
        "required_concepts": _jload(row.required_concepts, []),
        "improved_sample_answer": row.improved_sample_answer,
        "improvement_suggestions": _jload(row.improvement_suggestions, []),
        "evaluation_source": row.evaluation_source,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.post(
    "/sessions/{session_id}/evaluate-answers",
    summary="Evaluate All Interview Answers Question-by-Question",
)
def evaluate_session_answers_question_wise(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Evaluates every question asked in the session against the candidate's actual submitted
    transcript/answers. Unanswered questions always receive `Unanswered` and `0.0 / 10`.
    Saves all question-wise evaluations in `question_answer_evaluations`.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this interview session.")

    try:
        generated_questions = json.loads(session.generated_questions or "[]")
    except Exception:
        generated_questions = []

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.session_id == session_id)
        .order_by(InterviewAnswer.created_at.asc())
        .all()
    )
    transcriptions = (
        db.query(InterviewTranscription)
        .filter(InterviewTranscription.session_id == session_id)
        .order_by(InterviewTranscription.created_at.asc())
        .all()
    )

    # Index actual answers/transcriptions by normalized question text or key
    ans_by_text: Dict[str, str] = {}
    for a in answers:
        key = (a.question_text or "").strip().lower()
        if key and (a.transcript or "").strip():
            ans_by_text[key] = a.transcript.strip()
    for t in transcriptions:
        key = (t.question_text or "").strip().lower()
        if key and key not in ans_by_text and (t.transcript_text or "").strip():
            ans_by_text[key] = t.transcript_text.strip()

    # Build unified question list (use generated_questions; if empty, evaluate recorded answers)
    eval_inputs: List[Dict[str, Any]] = []
    if generated_questions:
        for idx, q in enumerate(generated_questions):
            q_text = q.get("question_text") or ""
            actual_answer = ans_by_text.get(q_text.strip().lower(), "")
            eval_inputs.append({
                "question_index": idx,
                "question_key": q.get("id"),
                "question_text": q_text,
                "category": q.get("category") or "Technical",
                "difficulty": q.get("difficulty") or session.difficulty or "Intermediate",
                "related_skill": q.get("related_skill") or "",
                "expected_answer_points": q.get("expected_answer_points") or [],
                "candidate_answer": actual_answer,
            })
    else:
        for idx, a in enumerate(answers):
            eval_inputs.append({
                "question_index": idx,
                "question_key": a.question_id,
                "question_text": a.question_text,
                "category": a.category or "Technical",
                "difficulty": session.difficulty or "Intermediate",
                "related_skill": "",
                "expected_answer_points": [],
                "candidate_answer": a.transcript or "",
            })

    if not eval_inputs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No interview questions or answers found to evaluate for this session.",
        )

    # Remove previous evaluation rows for this session so re-evaluating stays idempotent
    db.query(QuestionAnswerEvaluation).filter(
        QuestionAnswerEvaluation.session_id == session_id
    ).delete(synchronize_session=False)

    saved_rows: List[QuestionAnswerEvaluation] = []
    for item in eval_inputs:
        res = QuestionAnswerEvaluatorService.evaluate_question(
            question_index=item["question_index"],
            question_key=item["question_key"],
            question_text=item["question_text"],
            candidate_answer=item["candidate_answer"],
            category=item["category"],
            difficulty=item["difficulty"],
            related_skill=item["related_skill"],
            expected_answer_points=item["expected_answer_points"],
        )
        row = QuestionAnswerEvaluation(
            session_id=session_id,
            user_id=session.user_id,
            question_index=res["question_index"],
            question_key=res.get("question_key"),
            question_text=res["question_text"],
            category=res["category"],
            difficulty=res["difficulty"],
            related_skill=res.get("related_skill"),
            candidate_answer=res["candidate_answer"],
            evaluation_status=res["evaluation_status"],
            score_out_of_10=float(res["score_out_of_10"]),
            criteria_scores=json.dumps(res["criteria_scores"]),
            what_went_well=json.dumps(res["what_went_well"]),
            what_was_missing=json.dumps(res["what_was_missing"]),
            technical_mistakes=json.dumps(res["technical_mistakes"]),
            required_concepts=json.dumps(res["required_concepts"]),
            improved_sample_answer=res["improved_sample_answer"],
            improvement_suggestions=json.dumps(res["improvement_suggestions"]),
            evaluation_source=res["evaluation_source"],
        )
        db.add(row)
        saved_rows.append(row)

    db.commit()
    for row in saved_rows:
        db.refresh(row)

    avg_score_10 = round(sum(r.score_out_of_10 for r in saved_rows) / len(saved_rows), 2)
    status_counts = {"Correct": 0, "Partially Correct": 0, "Incorrect": 0, "Unanswered": 0}
    for r in saved_rows:
        status_counts[r.evaluation_status] = status_counts.get(r.evaluation_status, 0) + 1

    provider_info = QuestionAnswerEvaluatorService.get_provider_status()

    return {
        "session_id": session_id,
        "total_questions": len(saved_rows),
        "average_score_out_of_10": avg_score_10,
        "average_score_percentage": round(avg_score_10 * 10, 1),
        "status_counts": status_counts,
        "ai_provider": provider_info["active_provider"],
        "external_ai_configured": provider_info["external_ai_configured"],
        "ai_provider_notice": provider_info["notice"],
        "evaluations": [_serialize_q_eval(r) for r in saved_rows],
    }


@router.get(
    "/sessions/{session_id}/question-evaluations",
    summary="Retrieve Saved Question-Wise Evaluations",
)
def get_session_question_evaluations(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns previously persisted question-wise evaluations for an interview session."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    if current_user.role == UserRole.CANDIDATE.value and session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this interview session.")

    rows = (
        db.query(QuestionAnswerEvaluation)
        .filter(QuestionAnswerEvaluation.session_id == session_id)
        .order_by(QuestionAnswerEvaluation.question_index.asc())
        .all()
    )
    provider_info = QuestionAnswerEvaluatorService.get_provider_status()
    avg_10 = round(sum(r.score_out_of_10 for r in rows) / len(rows), 2) if rows else 0.0

    return {
        "session_id": session_id,
        "total_questions": len(rows),
        "average_score_out_of_10": avg_10,
        "ai_provider": provider_info["active_provider"],
        "external_ai_configured": provider_info["external_ai_configured"],
        "ai_provider_notice": provider_info["notice"],
        "evaluations": [_serialize_q_eval(r) for r in rows],
    }


@router.get(
    "/analytics/performance-summary",
    summary="5-Category Performance Analytics Summary",
)
def get_performance_analytics_summary(
    candidate_id: Optional[str] = Query(None, description="Optional target candidate ID (Recruiter/Admin only)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns the complete 5-category Performance Analytics report (30/25/20/15/10 weighting)
    computed strictly from actual completed mock interviews and question-wise evaluations.
    """
    target_id = current_user.id
    if candidate_id and candidate_id != current_user.id:
        if current_user.role not in (UserRole.RECRUITER.value, UserRole.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Candidates can only view their own performance analytics.",
            )
        target_id = candidate_id

    return PerformanceAnalyticsService.build_candidate_report(db, target_id)


@router.get(
    "/analytics/progress-tracking",
    summary="Interview Progress Tracking Across Completed Sessions",
)
def get_interview_progress_tracking(
    candidate_id: Optional[str] = Query(None, description="Optional target candidate ID (Recruiter/Admin only)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Compares actual completed mock interviews with valid question-wise evaluation records.
    Does not create sample history or fabricate improvement percentages.
    """
    target_id = current_user.id
    if candidate_id and candidate_id != current_user.id:
        if current_user.role not in (UserRole.RECRUITER.value, UserRole.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Candidates can only view their own interview progress.",
            )
        target_id = candidate_id

    return InterviewProgressTrackingService.build_progress_report(db, target_id)

