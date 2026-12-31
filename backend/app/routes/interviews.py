from io import BytesIO
from xml.sax.saxutils import escape

from fastapi.responses import StreamingResponse

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from pathlib import Path
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import get_db

from app.models.user import User
from app.models.resume import Resume
from app.models.interview import InterviewSession, InterviewAnswer
from app.models.interview_evaluation import InterviewEvaluation
from app.models.interview_template import InterviewTemplate
from app.models.notification import Notification
from app.services.email_service import send_notification_email

from app.services.interview_scoring import evaluate_interview_answers
from app.services.interview_generator import generate_interview_questions
from app.services.resume_parser import extract_resume_text
from app.services.groq_skill_extractor import extract_skills_with_groq
from app.services.groq_experience_extractor import extract_experience_with_groq


router = APIRouter(
    prefix="/api/interviews",
    tags=["Interviews"],
)


class InterviewGenerationRequest(BaseModel):
    interview_type: Literal[
        "Technical", "HR", "Behavioral", "Aptitude"
    ]

    difficulty: Literal[
        "Beginner", "Intermediate", "Advanced"
    ]

    domain: Literal[
        "Java",
        "Python",
        "C++",
        "Web Development",
        "Database",
        "Data Structures and Algorithms",
        "AI/ML",
        "General",
    ]

    question_count: Literal[5, 10, 15] = 10
    resume_id: int | None = Field(default=None, gt=0)
    template_id: int | None = Field(default=None, gt=0)

class CameraTrackingEvidence(BaseModel):
    total_samples: int = Field(ge=0, le=1_000_000)
    face_detected_samples: int = Field(ge=0, le=1_000_000)
    valid_gaze_samples: int = Field(ge=0, le=1_000_000)
    camera_facing_samples: int = Field(ge=0, le=1_000_000)
    face_detection_rate: float = Field(ge=0, le=100)
    camera_facing_rate: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_camera_metrics(self):
        if self.face_detected_samples > self.total_samples:
            raise ValueError(
                "Face detections cannot exceed total camera samples"
            )

        if self.valid_gaze_samples > self.face_detected_samples:
            raise ValueError(
                "Valid gaze samples cannot exceed face detections"
            )

        if self.camera_facing_samples > self.valid_gaze_samples:
            raise ValueError(
                "Camera-facing samples cannot exceed valid gaze samples"
            )

        expected_face_rate = (
            self.face_detected_samples / self.total_samples * 100
            if self.total_samples > 0 else 0
        )

        expected_camera_rate = (
            self.camera_facing_samples / self.valid_gaze_samples * 100
            if self.valid_gaze_samples > 0 else 0
        )

        if abs(self.face_detection_rate - expected_face_rate) > 2:
            raise ValueError(
                "Face detection rate does not match the supplied counts"
            )

        if abs(self.camera_facing_rate - expected_camera_rate) > 2:
            raise ValueError(
                "Camera-facing rate does not match the supplied counts"
            )

        return self


class SpeechDeliveryEvidence(BaseModel):
    recorded_answer_count: int = Field(ge=0, le=15)
    total_word_count: int = Field(ge=0, le=100_000)
    filler_word_count: int = Field(ge=0, le=100_000)
    fillers_per_100_words: float = Field(ge=0, le=100_000)

    @model_validator(mode="after")
    def validate_speech_metrics(self):
        if self.filler_word_count > self.total_word_count:
            raise ValueError(
                "Filler word count cannot exceed total word count"
            )

        if self.recorded_answer_count > self.total_word_count:
            raise ValueError(
                "Recorded answer count cannot exceed total word count"
            )

        expected_filler_rate = (
            self.filler_word_count / self.total_word_count * 100
            if self.total_word_count > 0 else 0
        )

        if abs(self.fillers_per_100_words - expected_filler_rate) > 1:
            raise ValueError(
                "Filler rate does not match the supplied word counts"
            )

        return self


class InterviewDeliveryEvidence(BaseModel):
    camera_tracking: CameraTrackingEvidence
    speech: SpeechDeliveryEvidence


class AnswerSubmissionRequest(BaseModel):
    question_number: int = Field(ge=1)
    answer_text: str = Field(min_length=1, max_length=20000)
    delivery_evidence: InterviewDeliveryEvidence | None = None

# Generate interview and save session
@router.post("/generate")
def generate_interview(
    request: InterviewGenerationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    # Default settings: candidate's own mock interview configuration
    interview_type = request.interview_type
    difficulty = request.difficulty
    domain = request.domain
    question_count = request.question_count

    # If a recruiter template is selected, use its saved settings
    if request.template_id is not None:
        template = (
            db.query(InterviewTemplate)
            .filter(
                InterviewTemplate.id == request.template_id
            )
            .first()
        )
        
        if template is None:
            raise HTTPException(
                status_code=404,
                detail="Interview template not found",
            )

        # Check whether this candidate has already completed this template.
        completed_session = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.user_id == current_user.id,
                InterviewSession.template_id == template.id,
                InterviewSession.status == "completed",
            )
            .first()
        )

        if completed_session is not None:
            raise HTTPException(
                status_code=409,
                detail="You have already completed this interview template. Only one attempt is allowed.",
            )

        # Resume the latest active session if one exists.
        active_session = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.user_id == current_user.id,
                InterviewSession.template_id == template.id,
                InterviewSession.status == "active",
            )
            .order_by(InterviewSession.created_at.desc())
            .first()
        )

        if active_session is not None:
            return {
                "message": "An active interview already exists. Resume your interview.",
                "session_id": active_session.id,
                "template_id": active_session.template_id,
                "interview_type": active_session.interview_type,
                "difficulty": active_session.difficulty,
                "domain": active_session.domain,
                "question_count": active_session.question_count,
                "resume_id": active_session.resume_id,
                "questions": active_session.questions,
                "status": active_session.status,
            }


            raise HTTPException(
                status_code=409,
                detail="You have already attempted this interview template. Only one attempt is allowed.",
            )

        interview_type = template.interview_type


        interview_type = template.interview_type
        difficulty = template.difficulty
        domain = template.domain
        question_count = template.question_count

    resume_skills = []
    resume_experience = []

    # Existing candidate resume processing
    if request.resume_id is not None:
        resume = (
            db.query(Resume)
            .filter(
                Resume.id == request.resume_id,
                Resume.user_id == current_user.id,
            )
            .first()
        )

        if resume is None:
            raise HTTPException(
                status_code=404,
                detail="Resume not found",
            )

        upload_dir = (
            Path(__file__).resolve().parents[2]
            / "uploads"
            / "resumes"
        )

        file_path = Path(resume.file_path).resolve()

        try:
            file_path.relative_to(upload_dir.resolve())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid resume storage path",
            )

        if not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Resume file not found",
            )

        try:
            resume_text = extract_resume_text(
                str(file_path),
                resume.file_type,
            )

            if not resume_text or not resume_text.strip():
                raise ValueError("No readable resume text found")

        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail=str(error),
            )

        except Exception:
            raise HTTPException(
                status_code=422,
                detail="Unable to parse the selected resume",
            )

        try:
            skill_result = extract_skills_with_groq(resume_text)

            resume_skills = [
                skill["name"]
                for skill in skill_result["skills"]
            ]

        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Resume skill extraction is temporarily unavailable",
            )

        try:
            experience_result = extract_experience_with_groq(resume_text)

            resume_experience = experience_result["experiences"]

        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Resume experience extraction is temporarily unavailable",
            )

    # Generate questions using the selected configuration
    try:
        result = generate_interview_questions(
            interview_type=interview_type,
            difficulty=difficulty,
            domain=domain,
            question_count=question_count,
            resume_skills=resume_skills,
            resume_experience=resume_experience,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Interview question generation is temporarily unavailable. Please try again.",
        )

    # Save interview session, including selected template ID
    session = InterviewSession(
        user_id=current_user.id,
        resume_id=request.resume_id,
        template_id=request.template_id,
        interview_type=interview_type,
        difficulty=difficulty,
        domain=domain,
        question_count=question_count,
        questions=result["questions"],
        status="active",
    )

    try:
        db.add(session)
        db.commit()
        db.refresh(session)

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save interview session",
        )

    return {
        "message": "Interview questions generated successfully",
        "session_id": session.id,
        "template_id": session.template_id,
        "interview_type": interview_type,
        "difficulty": difficulty,
        "domain": domain,
        "question_count": question_count,
        "resume_id": request.resume_id,
        "questions": result["questions"],
    }

# Submit interview answer and generate evaluation
@router.post("/sessions/{session_id}/answers")
def submit_interview_answer(
    session_id: int,
    request: AnswerSubmissionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found",
        )

    if session.status != "active":
        raise HTTPException(
            status_code=400,
            detail="This interview session is not active",
        )

    answer_text = request.answer_text.strip()

    if not answer_text:
        raise HTTPException(
            status_code=422,
            detail="Answer cannot be empty",
        )

    selected_question = next(
        (
            question for question in session.questions
            if question["question_number"] == request.question_number
        ),
        None,
    )

    if selected_question is None:
        raise HTTPException(
            status_code=404,
            detail="Question not found in this interview",
        )

    existing_answer = (
        db.query(InterviewAnswer)
        .filter(
            InterviewAnswer.session_id == session_id,
            InterviewAnswer.question_number == request.question_number,
        )
        .first()
    )

    if existing_answer:
        existing_answer.answer_text = answer_text
        existing_answer.submitted_at = datetime.now(timezone.utc)
    else:
        db.add(
            InterviewAnswer(
                session_id=session_id,
                question_number=request.question_number,
                question=selected_question["question"],
                answer_text=answer_text,
            )
        )

    # First transaction: save answer and completion status.
    try:
        db.flush()

        submitted_count = (
            db.query(InterviewAnswer)
            .filter(
                InterviewAnswer.session_id == session_id
            )
            .count()
        )

        interview_completed = (
            submitted_count == session.question_count
        )

        if interview_completed:
            session.status = "completed"
            session.completed_at = datetime.now(timezone.utc)

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Unable to save the interview answer. Please try again.",
        )

    evaluation_status = "not_started"

    # Second transaction: generate and save AI evaluation.
    if interview_completed:
        evaluation_status = "pending"

        try:
            evaluation = (
                db.query(InterviewEvaluation)
                .filter(
                    InterviewEvaluation.session_id == session_id
                )
                .first()
            )

            if evaluation is not None:
                evaluation_status = evaluation.evaluation_status

            else:
                answers = (
                    db.query(InterviewAnswer)
                    .filter(
                        InterviewAnswer.session_id == session_id
                    )
                    .order_by(InterviewAnswer.question_number)
                    .all()
                )

                delivery_evidence = (
                    request.delivery_evidence.model_dump()
                    if request.delivery_evidence is not None
                    else None
                )

                evaluation_result = evaluate_interview_answers(
                    questions=session.questions,
                    answers=[
                        {
                            "question_number": answer.question_number,
                            "answer_text": answer.answer_text,
                        }
                        for answer in answers
                    ],
                    interview_type=session.interview_type,
                    delivery_evidence=delivery_evidence,
                )

                evaluation = InterviewEvaluation(
                    session_id=session_id,
                    communication_score=evaluation_result["communication_score"],
                    confidence_score=evaluation_result["confidence_score"],
                    technical_relevance_score=evaluation_result["technical_relevance_score"],
                    professionalism_score=evaluation_result["professionalism_score"],
                    overall_score=evaluation_result["overall_score"],
                    evaluation_status="completed",
                    strengths=evaluation_result["strengths"],
                    weaknesses=evaluation_result["weaknesses"],
                    improvement_suggestions=evaluation_result["improvement_suggestions"],
                    practice_recommendations=evaluation_result["practice_recommendations"],
                    question_feedback=evaluation_result["question_feedback"],
                )

                db.add(evaluation)
                db.commit()

                evaluation_status = "completed"

        except Exception:
            import logging

            logging.exception(
                "Interview evaluation failed for session_id=%s",
                session_id,
            )

            db.rollback()
            evaluation_status = "failed"

    # Notify recruiter when a template-based interview is completed.
    if interview_completed and session.template_id:
        try:
            template = (
                db.query(InterviewTemplate)
                .filter(
                    InterviewTemplate.id == session.template_id
                )
                .first()
            )

            if template is not None:
                recruiter = (
                    db.query(User)
                    .filter(
                        User.id == template.recruiter_id,
                        User.role == "recruiter",
                    )
                    .first()
                )

                if recruiter is not None:
                    notification = Notification(
                        user_id=recruiter.id,
                        title="Candidate Completed Interview",
                        message=(
                            f"{current_user.full_name} completed "
                            f"the interview '{template.title}'. "
                            "Review it in your Recruiter Dashboard."
                        ),
                        notification_type="interview_completed",
                        template_id=template.id,
                        session_id=session.id,
                    )

                    db.add(notification)
                    db.commit()

                    background_tasks.add_task(
                        send_notification_email,
                        recruiter.email,
                        "SmartHire AI - Interview Completed",
                        (
                            f"Hello {recruiter.full_name},\n\n"
                            f"{current_user.full_name} has completed "
                            f"your interview: {template.title}.\n\n"
                            f"Session ID: {session.id}\n\n"
                            "Log in to SmartHire AI and open your "
                            "Recruiter Dashboard to review the session.\n\n"
                            "Regards,\nSmartHire AI Team"
                        ),
                    )

        except Exception:
            import logging

            logging.exception(
                "Could not create recruiter notification "
                "for session_id=%s",
                session.id,
            )
            db.rollback()

    # Return response after notification processing.
    return {
        "message": "Answer submitted successfully",
        "session_id": session_id,
        "question_number": request.question_number,
        "submitted_count": submitted_count,
        "total_questions": session.question_count,
        "status": session.status,
        "evaluation_status": evaluation_status,
    }



# Get interview history
@router.get("/history")
def get_interview_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.user_id == current_user.id
        )
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    history = []

    for session in sessions:
        history.append({
            "session_id": session.id,
            "interview_type": session.interview_type,
            "difficulty": session.difficulty,
            "domain": session.domain,
            "question_count": session.question_count,
            "submitted_count": len(session.answers),
            "status": session.status,
            "created_at": (
                session.created_at.isoformat()
                if session.created_at else None
            ),
            "completed_at": (
                session.completed_at.isoformat()
                if session.completed_at else None
            ),
        })

    return {
        "total_interviews": len(history),
        "interviews": history,
    }


# Get a particular saved interview session and its evaluation
@router.get("/sessions/{session_id}")
def get_interview_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found",
        )

    answers = [
        {
            "question_number": answer.question_number,
            "question": answer.question,
            "answer_text": answer.answer_text,
            "submitted_at": (
                answer.submitted_at.isoformat()
                if answer.submitted_at else None
            ),
        }
        for answer in session.answers
    ]

    evaluation = (
        db.query(InterviewEvaluation)
        .filter(
            InterviewEvaluation.session_id == session_id
        )
        .first()
    )

    evaluation_data = None

    if evaluation:
        evaluation_data = {
            "communication_score": evaluation.communication_score,
            "confidence_score": evaluation.confidence_score,
            "technical_relevance_score": evaluation.technical_relevance_score,
            "professionalism_score": evaluation.professionalism_score,
            "overall_score": evaluation.overall_score,
            "evaluation_status": evaluation.evaluation_status,
            "strengths": evaluation.strengths,
            "weaknesses": evaluation.weaknesses,
            "improvement_suggestions": evaluation.improvement_suggestions,
            "practice_recommendations": evaluation.practice_recommendations,
            "question_feedback": evaluation.question_feedback or [],
            "created_at": (
                evaluation.created_at.isoformat()
                if evaluation.created_at else None
            ),
        }

    return {
        "session_id": session.id,
        "interview_type": session.interview_type,
        "difficulty": session.difficulty,
        "domain": session.domain,
        "question_count": session.question_count,
        "status": session.status,
        "created_at": (
            session.created_at.isoformat()
            if session.created_at else None
        ),
        "completed_at": (
            session.completed_at.isoformat()
            if session.completed_at else None
        ),
        "questions": session.questions,
        "answers": answers,
        "evaluation": evaluation_data,
    }


# Candidate-only performance analytics
@router.get("/analytics")
def get_candidate_performance_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    records = (
        db.query(InterviewSession, InterviewEvaluation)
        .join(
            InterviewEvaluation,
            InterviewEvaluation.session_id == InterviewSession.id,
        )
        .filter(
            InterviewSession.user_id == current_user.id,
            InterviewEvaluation.evaluation_status == "completed",
        )
        .order_by(InterviewSession.created_at.asc())
        .all()
    )

    def calculate_average(values):
        valid_values = [
            value for value in values if value is not None
        ]

        if not valid_values:
            return None

        return round(sum(valid_values) / len(valid_values), 2)

    score_history = []

    for session, evaluation in records:
        score_history.append({
            "session_id": session.id,
            "date": (
                evaluation.created_at.isoformat()
                if evaluation.created_at
                else (
                    session.created_at.isoformat()
                    if session.created_at else None
                )
            ),
            "interview_type": session.interview_type,
            "domain": session.domain,
            "overall_score": evaluation.overall_score,
            "communication_score": evaluation.communication_score,
            "technical_relevance_score": (
                evaluation.technical_relevance_score
            ),
            "professionalism_score": (
                evaluation.professionalism_score
            ),
            "experimental_delivery_indicator": (
                evaluation.confidence_score
            ),
        })

    return {
        "total_evaluated_interviews": len(records),

        "average_overall_score": calculate_average([
            evaluation.overall_score
            for _, evaluation in records
        ]),

        "average_communication_score": calculate_average([
            evaluation.communication_score
            for _, evaluation in records
        ]),

        "average_technical_relevance_score": calculate_average([
            evaluation.technical_relevance_score
            for _, evaluation in records
        ]),

        "average_professionalism_score": calculate_average([
            evaluation.professionalism_score
            for _, evaluation in records
        ]),

        "average_experimental_delivery_indicator": calculate_average([
            evaluation.confidence_score
            for _, evaluation in records
        ]),

        "score_history": score_history,
    }

# Download candidate interview report as PDF
@router.get("/sessions/{session_id}/report")
def download_interview_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("job_seeker")),
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found",
        )

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Report is available only for completed interviews",
        )

    evaluation = (
        db.query(InterviewEvaluation)
        .filter(
            InterviewEvaluation.session_id == session_id,
            InterviewEvaluation.evaluation_status == "completed",
        )
        .first()
    )

    if evaluation is None:
        raise HTTPException(
            status_code=404,
            detail="Interview evaluation is not available yet",
        )

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.session_id == session_id)
        .order_by(InterviewAnswer.question_number.asc())
        .all()
    )

    def safe_text(value):
        if value is None or value == "":
            return "N/A"

        if isinstance(value, (list, tuple)):
            return ", ".join(str(item) for item in value) or "N/A"

        if isinstance(value, dict):
            return ", ".join(
                f"{key}: {item}" for key, item in value.items()
            )

        return str(value)

    def make_paragraph(value, style):
        return Paragraph(
            escape(safe_text(value)).replace("\n", "<br/>"),
            style,
        )

    buffer = BytesIO()

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#123B5D"),
        spaceAfter=8,
    )

    heading_style = ParagraphStyle(
        "ReportHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#087E8B"),
        spaceBefore=14,
        spaceAfter=7,
    )

    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
    )

    small_style = ParagraphStyle(
        "ReportSmall",
        parent=body_style,
        fontSize=8,
        leading=11,
    )

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Interview Report - Session {session.id}",
        author="SmartHire AI",
    )

    story = []

    story.append(
        Paragraph("SmartHire AI", title_style)
    )

    story.append(
        Paragraph("AI Mock Interview Performance Report", heading_style)
    )

    story.append(Spacer(1, 8))

    candidate_data = [
        ["Candidate", safe_text(current_user.full_name)],
        ["Email", safe_text(current_user.email)],
        ["Session ID", str(session.id)],
        ["Interview Type", safe_text(session.interview_type)],
        ["Domain", safe_text(session.domain)],
        ["Difficulty", safe_text(session.difficulty)],
        ["Status", safe_text(session.status)],
        [
            "Interview Date",
            safe_text(
                session.created_at.isoformat()
                if session.created_at else None
            ),
        ],
        [
            "Completed Date",
            safe_text(
                session.completed_at.isoformat()
                if session.completed_at else None
            ),
        ],
        [
            "Questions",
            f"{len(answers)} / {session.question_count}",
        ],
    ]

    candidate_table = Table(
        [
            [
                make_paragraph(label, body_style),
                make_paragraph(value, body_style),
            ]
            for label, value in candidate_data
        ],
        colWidths=[45 * mm, 115 * mm],
    )

    candidate_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF2F8")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )

    story.append(
        Paragraph("Interview Details", heading_style)
    )
    story.append(candidate_table)

    story.append(
        Paragraph("Performance Evaluation", heading_style)
    )

    score_data = [
        ["Evaluation Metric", "Score"],
        ["Communication", safe_text(evaluation.communication_score) + "/100"],
        [
            "Technical Relevance",
            safe_text(evaluation.technical_relevance_score) + "/100",
        ],
        [
            "Professionalism",
            safe_text(evaluation.professionalism_score) + "/100",
        ],
        [
            "Experimental Delivery Indicator",
            safe_text(evaluation.confidence_score) + "/100",
        ],
        [
            "Overall Score",
            (
                safe_text(evaluation.overall_score) + "/100"
                if evaluation.overall_score is not None
                else "N/A"
            ),
        ],
    ]

    score_table = Table(
        [
            [
                make_paragraph(cell, body_style)
                for cell in row
            ]
            for row in score_data
        ],
        colWidths=[110 * mm, 50 * mm],
    )

    score_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123B5D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )

    story.append(score_table)

    feedback_sections = [
        ("Strengths", evaluation.strengths),
        ("Weaknesses", evaluation.weaknesses),
        ("Improvement Suggestions", evaluation.improvement_suggestions),
        ("Practice Recommendations", evaluation.practice_recommendations),
    ]

    for heading, content in feedback_sections:
        story.append(
            Paragraph(heading, heading_style)
        )

        if isinstance(content, (list, tuple)) and content:
            for item in content:
                story.append(
                    make_paragraph(f"• {item}", body_style)
                )
                story.append(Spacer(1, 3))
        else:
            story.append(
                make_paragraph(content, body_style)
            )

    story.append(
        Paragraph("Interview Questions and Answers", heading_style)
    )

  
    question_feedback_map = {
        item.get("question_number"): item
        for item in (evaluation.question_feedback or [])
        if isinstance(item, dict)
    }

    for answer in answers:
        story.append(
            make_paragraph(
                f"Question {answer.question_number}",
                body_style,
            )
        )

        story.append(
            make_paragraph(answer.question, body_style)
        )

        story.append(Spacer(1, 4))

        story.append(
            make_paragraph("Candidate Answer:", small_style)
        )

        story.append(
            make_paragraph(answer.answer_text, body_style)
        )

        feedback = question_feedback_map.get(answer.question_number)

        if feedback:
            story.append(Spacer(1, 5))
            story.append(
                make_paragraph(
                    f"Assessment: {feedback.get('assessment', 'N/A')}",
                    small_style,
                )
            )
            story.append(
                make_paragraph(
                    f"Feedback: {feedback.get('feedback', 'N/A')}",
                    body_style,
                )
            )

            for heading, key in [
                ("Missing Points", "missing_points"),
                ("Suggested Answer", "suggested_answer"),
                ("Answer Improvements", "answer_improvements"),
            ]:
                story.append(
                    make_paragraph(heading + ":", small_style)
                )
                story.append(
                    make_paragraph(feedback.get(key), body_style)
                )

        story.append(Spacer(1, 10))


        story.append(Spacer(1, 10))

    story.append(Spacer(1, 15))

    story.append(
        make_paragraph(
            "Generated by SmartHire AI. "
            "The experimental delivery indicator is based on "
            "available interview delivery evidence and is not "
            "a psychological confidence measurement.",
            small_style,
        )
    )

    document.build(story)

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="SmartHire_Interview_Report_{session.id}.pdf"'
            )
        },
    )
# Recruiter: Monitor interview sessions created using their templates

# Recruiter: Download reports for interviews using their own templates
@router.get("/recruiter/sessions/{session_id}/report")
def download_recruiter_interview_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("recruiter")),
):
    record = (
        db.query(InterviewSession, User, InterviewTemplate)
        .join(
            InterviewTemplate,
            InterviewSession.template_id == InterviewTemplate.id,
        )
        .join(
            User,
            InterviewSession.user_id == User.id,
        )
        .filter(
            InterviewSession.id == session_id,
            InterviewTemplate.recruiter_id == current_user.id,
        )
        .first()
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found",
        )

    session, candidate, template = record

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Report is available only for completed interviews",
        )

    evaluation = (
        db.query(InterviewEvaluation)
        .filter(
            InterviewEvaluation.session_id == session_id,
            InterviewEvaluation.evaluation_status == "completed",
        )
        .first()
    )

    if evaluation is None:
        raise HTTPException(
            status_code=404,
            detail="Interview evaluation is not available yet",
        )

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.session_id == session_id)
        .order_by(InterviewAnswer.question_number.asc())
        .all()
    )

    def safe_text(value):
        if value is None or value == "":
            return "N/A"

        if isinstance(value, (list, tuple)):
            return ", ".join(str(item) for item in value) or "N/A"

        if isinstance(value, dict):
            return ", ".join(
                f"{key}: {item}" for key, item in value.items()
            )

        return str(value)

    def make_paragraph(value, style):
        return Paragraph(
            escape(safe_text(value)).replace("\n", "<br/>"),
            style,
        )

    buffer = BytesIO()
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "RecruiterReportTitle",
        parent=styles["Title"],
        fontSize=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#123B5D"),
        spaceAfter=8,
    )

    heading_style = ParagraphStyle(
        "RecruiterReportHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#087E8B"),
        spaceBefore=14,
        spaceAfter=7,
    )

    body_style = ParagraphStyle(
        "RecruiterReportBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
    )

    small_style = ParagraphStyle(
        "RecruiterReportSmall",
        parent=body_style,
        fontSize=8,
        leading=11,
    )

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Interview Report - Session {session.id}",
        author="SmartHire AI",
    )

    story = [
        Paragraph("SmartHire AI", title_style),
        Paragraph("Candidate Interview Performance Report", heading_style),
        Spacer(1, 8),
    ]

    candidate_data = [
        ["Candidate", safe_text(candidate.full_name)],
        ["Email", safe_text(candidate.email)],
        ["Session ID", str(session.id)],
        ["Template", safe_text(template.title)],
        ["Interview Type", safe_text(session.interview_type)],
        ["Domain", safe_text(session.domain)],
        ["Difficulty", safe_text(session.difficulty)],
        ["Status", safe_text(session.status)],
        [
            "Interview Date",
            safe_text(
                session.created_at.isoformat()
                if session.created_at else None
            ),
        ],
        [
            "Completed Date",
            safe_text(
                session.completed_at.isoformat()
                if session.completed_at else None
            ),
        ],
        ["Questions", f"{len(answers)} / {session.question_count}"],
    ]

    candidate_table = Table(
        [
            [
                make_paragraph(label, body_style),
                make_paragraph(value, body_style),
            ]
            for label, value in candidate_data
        ],
        colWidths=[45 * mm, 115 * mm],
    )

    candidate_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF2F8")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )

    story.extend([
        Paragraph("Interview Details", heading_style),
        candidate_table,
        Paragraph("Performance Evaluation", heading_style),
    ])

    score_data = [
        ["Evaluation Metric", "Score"],
        ["Communication", safe_text(evaluation.communication_score) + "/100"],
        [
            "Technical Relevance",
            safe_text(evaluation.technical_relevance_score) + "/100",
        ],
        [
            "Professionalism",
            safe_text(evaluation.professionalism_score) + "/100",
        ],
        [
            "Experimental Delivery Indicator",
            safe_text(evaluation.confidence_score) + "/100",
        ],
        [
            "Overall Score",
            (
                safe_text(evaluation.overall_score) + "/100"
                if evaluation.overall_score is not None
                else "N/A"
            ),
        ],
    ]

    score_table = Table(
        [
            [make_paragraph(cell, body_style) for cell in row]
            for row in score_data
        ],
        colWidths=[110 * mm, 50 * mm],
    )

    score_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123B5D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )

    story.append(score_table)

    feedback_sections = [
        ("Strengths", evaluation.strengths),
        ("Weaknesses", evaluation.weaknesses),
        ("Improvement Suggestions", evaluation.improvement_suggestions),
        ("Practice Recommendations", evaluation.practice_recommendations),
    ]

    for heading, content in feedback_sections:
        story.append(Paragraph(heading, heading_style))

        if isinstance(content, (list, tuple)) and content:
            for item in content:
                story.append(make_paragraph(f"• {item}", body_style))
                story.append(Spacer(1, 3))
        else:
            story.append(make_paragraph(content, body_style))

    story.append(Paragraph("Interview Questions and Answers", heading_style))

    question_feedback_map = {
        item.get("question_number"): item
        for item in (evaluation.question_feedback or [])
        if isinstance(item, dict)
    }

    for answer in answers:
        story.append(make_paragraph(
            f"Question {answer.question_number}", body_style
        ))
        story.append(make_paragraph(answer.question, body_style))
        story.append(Spacer(1, 4))
        story.append(make_paragraph("Candidate Answer:", small_style))
        story.append(make_paragraph(answer.answer_text, body_style))

        feedback = question_feedback_map.get(answer.question_number)

        if feedback:
            story.append(Spacer(1, 5))
            story.append(make_paragraph(
                f"Assessment: {feedback.get('assessment', 'N/A')}",
                small_style,
            ))
            story.append(make_paragraph(
                f"Feedback: {feedback.get('feedback', 'N/A')}",
                body_style,
            ))

            for heading, key in [
                ("Missing Points", "missing_points"),
                ("Suggested Answer", "suggested_answer"),
                ("Answer Improvements", "answer_improvements"),
            ]:
                story.append(make_paragraph(heading + ":", small_style))
                story.append(make_paragraph(feedback.get(key), body_style))

        story.append(Spacer(1, 10))

    story.append(Spacer(1, 15))
    story.append(make_paragraph(
        "Generated by SmartHire AI. The experimental delivery indicator "
        "uses available interview delivery evidence and is not a "
        "psychological confidence measurement.",
        small_style,
    ))

    document.build(story)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="SmartHire_Interview_Report_{session.id}.pdf"'
            )
        },
    )

@router.get("/recruiter/sessions")
def get_recruiter_interview_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("recruiter")),
):
    records = (
        db.query(
            InterviewSession,
            User,
            InterviewTemplate,
            InterviewEvaluation,
        )
        .join(
            InterviewTemplate,
            InterviewSession.template_id == InterviewTemplate.id,
        )
        .join(
            User,
            InterviewSession.user_id == User.id,
        )
        .outerjoin(
            InterviewEvaluation,
            InterviewEvaluation.session_id == InterviewSession.id,
        )
        .filter(
            InterviewTemplate.recruiter_id == current_user.id,
        )
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    sessions = []

    for session, candidate, template, evaluation in records:
        sessions.append({
            "session_id": session.id,
            "candidate_id": candidate.id,
            "candidate_name": candidate.full_name,
            "candidate_email": candidate.email,
            "template_id": template.id,
            "template_title": template.title,
            "interview_type": session.interview_type,
            "difficulty": session.difficulty,
            "domain": session.domain,
            "question_count": session.question_count,
            "submitted_count": len(session.answers),
            "status": session.status,
            "evaluation_status": (
                evaluation.evaluation_status
                if evaluation else "not_available"
            ),
            "created_at": (
                session.created_at.isoformat()
                if session.created_at else None
            ),
            "completed_at": (
                session.completed_at.isoformat()
                if session.completed_at else None
            ),
        })

    return {
        "total_sessions": len(sessions),
        "sessions": sessions,
    }
# Recruiter: Candidate analytics and performance comparison
@router.get("/recruiter/analytics")
def get_recruiter_performance_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("recruiter")),
):
    records = (
        db.query(
            InterviewSession,
            User,
            InterviewEvaluation,
        )
        .join(
            InterviewTemplate,
            InterviewSession.template_id == InterviewTemplate.id,
        )
        .join(
            User,
            InterviewSession.user_id == User.id,
        )
        .join(
            InterviewEvaluation,
            InterviewEvaluation.session_id == InterviewSession.id,
        )
        .filter(
            InterviewTemplate.recruiter_id == current_user.id,
            InterviewEvaluation.evaluation_status == "completed",
        )
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    def calculate_average(values):
        valid_values = [
            value for value in values if value is not None
        ]

        if not valid_values:
            return None

        return round(sum(valid_values) / len(valid_values), 2)

    candidate_records = {}

    for session, candidate, evaluation in records:
        candidate_id = candidate.id

        if candidate_id not in candidate_records:
            candidate_records[candidate_id] = {
                "candidate_id": candidate_id,
                "candidate_name": candidate.full_name,
                "candidate_email": candidate.email,
                "interview_count": 0,
                "communication_scores": [],
                "technical_relevance_scores": [],
                "professionalism_scores": [],
                "overall_scores": [],
                "delivery_scores": [],
            }

        item = candidate_records[candidate_id]
        item["interview_count"] += 1
        item["communication_scores"].append(
            evaluation.communication_score
        )
        item["technical_relevance_scores"].append(
            evaluation.technical_relevance_score
        )
        item["professionalism_scores"].append(
            evaluation.professionalism_score
        )
        item["overall_scores"].append(
            evaluation.overall_score
        )
        item["delivery_scores"].append(
            evaluation.confidence_score
        )

    candidates = []

    for item in candidate_records.values():
        candidates.append({
            "candidate_id": item["candidate_id"],
            "candidate_name": item["candidate_name"],
            "candidate_email": item["candidate_email"],
            "interview_count": item["interview_count"],
            "average_communication": calculate_average(
                item["communication_scores"]
            ),
            "average_technical_relevance": calculate_average(
                item["technical_relevance_scores"]
            ),
            "average_professionalism": calculate_average(
                item["professionalism_scores"]
            ),
            "average_overall": calculate_average(
                item["overall_scores"]
            ),
            "average_delivery_indicator": calculate_average(
                item["delivery_scores"]
            ),
        })

    candidates.sort(
        key=lambda item: item["candidate_name"].lower()
    )

    return {
        "total_candidates": len(candidates),
        "total_evaluated_interviews": len(records),
        "candidates": candidates,
        "recruiter_averages": {
            "communication": calculate_average([
                evaluation.communication_score
                for _, _, evaluation in records
            ]),
            "technical_relevance": calculate_average([
                evaluation.technical_relevance_score
                for _, _, evaluation in records
            ]),
            "professionalism": calculate_average([
                evaluation.professionalism_score
                for _, _, evaluation in records
            ]),
            "overall": calculate_average([
                evaluation.overall_score
                for _, _, evaluation in records
            ]),
            "delivery_indicator": calculate_average([
                evaluation.confidence_score
                for _, _, evaluation in records
            ]),
        },
    }
