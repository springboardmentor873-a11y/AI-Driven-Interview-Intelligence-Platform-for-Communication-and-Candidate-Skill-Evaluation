from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models.user import User, UserRole
from app.models.interview import InterviewTemplate, InterviewSession, SessionStatus
from app.models.resume import Resume
from app.schemas.interview import (
    InterviewTemplateCreate, InterviewTemplateOut,
    InterviewSessionCreate, InterviewSessionOut,
    GenerateQuestionsRequest, QuestionResponseIn
)
from app.services.interview_generator import generate_interview_questions
from app.services.scoring_engine import compute_session_scores
from app.api.deps import get_current_user, require_roles, log_activity

router = APIRouter()

# ----------------- AI QUESTION GENERATION -----------------

@router.post("/generate-questions")
def generate_questions_api(
    req: GenerateQuestionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate dynamic mock interview questions based on interview type, difficulty,
    domain, and optionally extracted skills from a candidate's resume.
    """
    skills = []
    summary = None
    if req.resume_id:
        resume = db.query(Resume).filter(Resume.id == req.resume_id).first()
        if resume:
            skills = resume.skills or []
            summary = resume.summary
    elif current_user.role == UserRole.CANDIDATE:
        # Pick latest resume if available
        latest_resume = db.query(Resume).filter(Resume.user_id == current_user.id).order_by(Resume.uploaded_at.desc()).first()
        if latest_resume:
            skills = latest_resume.skills or []
            summary = latest_resume.summary

    questions = generate_interview_questions(
        interview_type=req.interview_type.value if hasattr(req.interview_type, 'value') else str(req.interview_type),
        difficulty=req.difficulty.value if hasattr(req.difficulty, 'value') else str(req.difficulty),
        domain=req.domain,
        skills=skills,
        candidate_summary=summary,
        num_questions=req.num_questions
    )
    return {
        "interview_type": req.interview_type,
        "difficulty": req.difficulty,
        "domain": req.domain,
        "skills_considered": skills,
        "questions": questions
    }

# ----------------- TEMPLATES (Recruiter & Admin) -----------------

@router.post("/templates", response_model=InterviewTemplateOut, status_code=status.HTTP_201_CREATED)
def create_template(
    template_in: InterviewTemplateCreate,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.RECRUITER, UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new reusable interview template."""
    questions = template_in.questions
    if not questions:
        questions = generate_interview_questions(
            interview_type=template_in.interview_type.value if hasattr(template_in.interview_type, 'value') else str(template_in.interview_type),
            difficulty=template_in.difficulty.value if hasattr(template_in.difficulty, 'value') else str(template_in.difficulty),
            domain=template_in.domain,
            num_questions=5
        )

    template = InterviewTemplate(
        title=template_in.title,
        description=template_in.description,
        interview_type=template_in.interview_type,
        difficulty=template_in.difficulty,
        domain=template_in.domain,
        duration_minutes=template_in.duration_minutes,
        questions=questions,
        created_by=current_user.id
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    log_activity(db, "TEMPLATE_CREATE", user_id=current_user.id, details={"template_id": template.id}, request=request)
    return InterviewTemplateOut.model_validate(template)

@router.get("/templates", response_model=List[InterviewTemplateOut])
def list_templates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List available interview templates."""
    templates = db.query(InterviewTemplate).order_by(InterviewTemplate.created_at.desc()).all()
    return [InterviewTemplateOut.model_validate(t) for t in templates]

# ----------------- SESSIONS (Candidate & Recruiter) -----------------

@router.post("/sessions", response_model=InterviewSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    session_in: InterviewSessionCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create or schedule a mock interview session for the candidate with dynamic question generation."""
    questions = []
    # If template is selected, adopt template questions
    if session_in.template_id:
        tmpl = db.query(InterviewTemplate).filter(InterviewTemplate.id == session_in.template_id).first()
        if tmpl and tmpl.questions:
            questions = tmpl.questions

    # If no questions from template, generate dynamically
    if not questions:
        skills = []
        summary = None
        if session_in.resume_id:
            resume = db.query(Resume).filter(Resume.id == session_in.resume_id).first()
            if resume:
                skills = resume.skills or []
                summary = resume.summary
        else:
            latest_resume = db.query(Resume).filter(Resume.user_id == current_user.id).order_by(Resume.uploaded_at.desc()).first()
            if latest_resume:
                skills = latest_resume.skills or []
                summary = latest_resume.summary

        questions = generate_interview_questions(
            interview_type=session_in.interview_type.value if hasattr(session_in.interview_type, 'value') else str(session_in.interview_type),
            difficulty=session_in.difficulty.value if hasattr(session_in.difficulty, 'value') else str(session_in.difficulty),
            domain=session_in.title or "Software Engineering",
            skills=skills,
            candidate_summary=summary,
            num_questions=5
        )

    session = InterviewSession(
        candidate_id=current_user.id,
        template_id=session_in.template_id,
        title=session_in.title,
        status=SessionStatus.PENDING,
        interview_type=session_in.interview_type,
        difficulty=session_in.difficulty,
        questions=questions,
        responses=[],
        scheduled_at=session_in.scheduled_at,
        communication_score=0.0,
        confidence_score=0.0,
        technical_score=0.0,
        professionalism_score=0.0,
        overall_score=0.0
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    log_activity(db, "SESSION_CREATE", user_id=current_user.id, details={"session_id": session.id}, request=request)
    return InterviewSessionOut.model_validate(session)

@router.get("/sessions", response_model=List[InterviewSessionOut])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List mock interview sessions."""
    if current_user.role in [UserRole.RECRUITER, UserRole.ADMIN]:
        sessions = db.query(InterviewSession).order_by(InterviewSession.created_at.desc()).all()
    else:
        sessions = db.query(InterviewSession).filter(InterviewSession.candidate_id == current_user.id).order_by(InterviewSession.created_at.desc()).all()
    return [InterviewSessionOut.model_validate(s) for s in sessions]

@router.get("/sessions/{session_id}", response_model=InterviewSessionOut)
def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get single interview session details."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and session.candidate_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this session")

    return InterviewSessionOut.model_validate(session)

@router.post("/sessions/{session_id}/start", response_model=InterviewSessionOut)
def start_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Start an interview session, updating its state to IN_PROGRESS."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and session.candidate_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to start this session")

    session.status = SessionStatus.IN_PROGRESS
    db.commit()
    db.refresh(session)
    log_activity(db, "SESSION_START", user_id=current_user.id, details={"session_id": session.id}, request=request)
    return InterviewSessionOut.model_validate(session)

@router.post("/sessions/{session_id}/answer")
def submit_question_answer(
    session_id: int,
    answer_in: QuestionResponseIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit candidate response and telemetry for a specific question."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and session.candidate_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    responses = list(session.responses or [])
    # Update or append response
    existing_idx = next((i for i, r in enumerate(responses) if r.get("question_id") == answer_in.question_id), None)
    response_entry = {
        "question_id": answer_in.question_id,
        "answer_text": answer_in.answer_text,
        "duration_seconds": answer_in.duration_seconds or 0,
        "audio_present": answer_in.audio_present,
        "video_present": answer_in.video_present,
        "submitted_at": datetime.now(timezone.utc).isoformat()
    }
    if existing_idx is not None:
        responses[existing_idx] = response_entry
    else:
        responses.append(response_entry)

    session.responses = responses
    flag_modified(session, "responses")
    db.commit()
    db.refresh(session)
    return {"message": "Answer recorded successfully", "responses_count": len(responses)}

@router.post("/sessions/{session_id}/complete", response_model=InterviewSessionOut)
def complete_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Complete an interview session and compute AI-driven evaluation metrics."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and session.candidate_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to complete this session")

    session.status = SessionStatus.COMPLETED
    session.completed_at = datetime.now(timezone.utc)

    # Compute scores using the AI scoring engine
    scores = compute_session_scores(
        questions=session.questions or [],
        responses=session.responses or []
    )

    session.communication_score = scores["communication_score"]
    session.confidence_score = scores["confidence_score"]
    session.technical_score = scores["technical_score"]
    session.professionalism_score = scores["professionalism_score"]
    session.overall_score = scores["overall_score"]
    session.strengths = scores["strengths"]
    session.weaknesses = scores["weaknesses"]
    session.improvement_suggestions = scores["improvement_suggestions"]
    session.detailed_metrics = scores["detailed_metrics"]

    flag_modified(session, "strengths")
    flag_modified(session, "weaknesses")
    flag_modified(session, "improvement_suggestions")
    flag_modified(session, "detailed_metrics")

    db.commit()
    db.refresh(session)
    log_activity(db, "SESSION_COMPLETE", user_id=current_user.id, details={"session_id": session.id, "overall_score": session.overall_score}, request=request)
    return InterviewSessionOut.model_validate(session)


@router.post("/sessions/{session_id}/reattempt", response_model=InterviewSessionOut)
def reattempt_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reset a completed interview session so the candidate can reattempt it."""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and session.candidate_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to reattempt this session")

    session.status = SessionStatus.PENDING
    session.responses = []
    session.communication_score = 0.0
    session.confidence_score = 0.0
    session.technical_score = 0.0
    session.professionalism_score = 0.0
    session.overall_score = 0.0
    session.strengths = []
    session.weaknesses = []
    session.improvement_suggestions = []
    session.detailed_metrics = {}
    session.completed_at = None

    flag_modified(session, "responses")
    flag_modified(session, "strengths")
    flag_modified(session, "weaknesses")
    flag_modified(session, "improvement_suggestions")
    flag_modified(session, "detailed_metrics")

    db.commit()
    db.refresh(session)
    log_activity(db, "SESSION_REATTEMPT", user_id=current_user.id, details={"session_id": session.id}, request=request)
    return InterviewSessionOut.model_validate(session)

