
from datetime import datetime, timezone

from fastapi.responses import StreamingResponse
from fastapi import (
    APIRouter,
    Body,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.recruiter import get_approved_recruiter
from app.core.dependencies import require_roles
from app.database.database import get_db

from app.models.user import User, UserRole
from app.models.interview_template import InterviewTemplate
from app.models.interview_posting import InterviewPosting
from app.models.interview_attempt import InterviewAttempt
from app.models.interview_answer import InterviewAnswer

from app.schemas.interview_posting import (
    InterviewPostingCreate,
    InterviewPostingUpdate,
    InterviewPostingResponse,
)
from app.models.interview_report import InterviewReport
from app.services.assessment_service import generate_assessment
from app.services.report_pdf_service import generate_report_pdf


router = APIRouter(
    prefix="/recruiter/postings",
    tags=["Recruiter Interview Postings"],
)

candidate_router = APIRouter(
    prefix="/candidate",
    tags=["Candidate Interview Opportunities"],
)

require_candidate = require_roles(UserRole.CANDIDATE)


def get_owned_posting(
    posting_id: int,
    recruiter: User,
    db: Session,
):
    posting = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.id == posting_id,
            InterviewPosting.recruiter_id == recruiter.id,
        )
        .first()
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Interview posting not found",
        )

    return posting


def get_candidate_attempt(
    attempt_id: int,
    candidate: User,
    db: Session,
):
    attempt = (
        db.query(InterviewAttempt)
        .filter(
            InterviewAttempt.id == attempt_id,
            InterviewAttempt.candidate_id == candidate.id,
        )
        .first()
    )

    if attempt is None:
        raise HTTPException(
            status_code=404,
            detail="Interview attempt not found",
        )

    return attempt

def get_or_create_report(attempt: InterviewAttempt, db: Session):
    """Return an existing report or generate and persist one."""

    if attempt.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Interview must be completed before generating a report",
        )

    existing_report = (
        db.query(InterviewReport)
        .filter(InterviewReport.attempt_id == attempt.id)
        .first()
    )

    if existing_report:
        return existing_report

    posting = (
        db.query(InterviewPosting)
        .filter(InterviewPosting.id == attempt.posting_id)
        .first()
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Interview posting not found",
        )

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.attempt_id == attempt.id)
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )

    assessment = generate_assessment(
        posting.questions_snapshot or [],
        answers,
    )

    report = InterviewReport(
        attempt_id=attempt.id,
        score=assessment["score"],
        max_score=assessment["max_score"],
        percentage=assessment["percentage"],
        question_results=assessment["question_results"],
        strengths=assessment["strengths"],
        improvement_areas=assessment["improvement_areas"],
        summary=assessment["summary"],
        generated_by=assessment["generated_by"],
    )

    db.add(report)
    db.commit()
    db.refresh(report)

    return report


# =====================================================
# RECRUITER: CREATE POSTING
# =====================================================

@router.post(
    "",
    response_model=InterviewPostingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_posting(
    posting_data: InterviewPostingCreate,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    template = (
        db.query(InterviewTemplate)
        .filter(
            InterviewTemplate.id == posting_data.template_id,
            InterviewTemplate.recruiter_id == recruiter.id,
        )
        .first()
    )

    if template is None:
        raise HTTPException(
            status_code=404,
            detail="Interview template not found",
        )

    questions = [
        question
        for question in (template.questions or [])
        if isinstance(question, dict)
        and question.get("question")
    ]

    if not questions:
        raise HTTPException(
            status_code=400,
            detail="Template has no valid interview questions",
        )

    posting = InterviewPosting(
        recruiter_id=recruiter.id,
        template_id=template.id,
        title=posting_data.title,
        scheduled_at=posting_data.scheduled_at,
        duration_minutes=posting_data.duration_minutes,
        notes=posting_data.notes,
        questions_snapshot=questions,
        is_published=posting_data.is_published,
        status=(
            "published"
            if posting_data.is_published
            else "draft"
        ),
    )

    db.add(posting)
    db.commit()
    db.refresh(posting)

    return posting


# =====================================================
# RECRUITER: LIST OWN POSTINGS
# =====================================================

@router.get("")
def list_postings(
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    postings = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.recruiter_id == recruiter.id
        )
        .order_by(InterviewPosting.created_at.desc())
        .all()
    )

    results = []

    for posting in postings:
        total_attempts = (
            db.query(func.count(InterviewAttempt.id))
            .filter(
                InterviewAttempt.posting_id == posting.id
            )
            .scalar()
        )

        completed_attempts = (
            db.query(func.count(InterviewAttempt.id))
            .filter(
                InterviewAttempt.posting_id == posting.id,
                InterviewAttempt.status == "completed",
            )
            .scalar()
        )

        results.append({
            "id": posting.id,
            "recruiter_id": posting.recruiter_id,
            "template_id": posting.template_id,
            "title": posting.title,
            "scheduled_at": posting.scheduled_at,
            "duration_minutes": posting.duration_minutes,
            "notes": posting.notes,
            "is_published": posting.is_published,
            "status": posting.status,
            "total_attempts": total_attempts,
            "completed_attempts": completed_attempts,
        })

    return results


# =====================================================
# RECRUITER: UPDATE POSTING
# =====================================================

@router.put("/{posting_id}")
def update_posting(
    posting_id: int,
    posting_data: InterviewPostingUpdate,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    posting = get_owned_posting(
        posting_id, recruiter, db
    )

    updates = posting_data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update fields provided",
        )

    for field, value in updates.items():
        setattr(posting, field, value)

    if "is_published" in updates:
        posting.status = (
            "published"
            if posting.is_published
            else "draft"
        )

    db.commit()
    db.refresh(posting)

    return posting


# =====================================================
# RECRUITER: ARCHIVE POSTING
# =====================================================

@router.delete("/{posting_id}")
def archive_posting(
    posting_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    posting = get_owned_posting(
        posting_id, recruiter, db
    )

    posting.is_published = False
    posting.status = "archived"

    db.commit()

    return {
        "message": "Interview posting archived successfully",
        "posting_id": posting.id,
        "status": posting.status,
    }

# =====================================================
# CANDIDATE: VIEW PUBLISHED INTERVIEW OPPORTUNITIES
# =====================================================

@candidate_router.get("/postings")
def list_published_postings(
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    postings = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.is_published.is_(True),
            InterviewPosting.status == "published",
        )
        .order_by(InterviewPosting.scheduled_at.asc())
        .all()
    )

    results = []

    for posting in postings:
        existing_attempt = (
            db.query(InterviewAttempt)
            .filter(
                InterviewAttempt.posting_id == posting.id,
                InterviewAttempt.candidate_id == candidate.id,
            )
            .first()
        )

        results.append({
            "id": posting.id,
            "title": posting.title,
            "scheduled_at": posting.scheduled_at,
            "duration_minutes": posting.duration_minutes,
            "notes": posting.notes,
            "question_count": len(posting.questions_snapshot or []),
            "attempt_id": (
                existing_attempt.id
                if existing_attempt else None
            ),
            "attempt_status": (
                existing_attempt.status
                if existing_attempt else None
            ),
        })

    return results



# =====================================================
# CANDIDATE: VIEW OWN INTERVIEW HISTORY
# =====================================================

@candidate_router.get("/attempts")
def list_candidate_attempts(
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempts = (
        db.query(InterviewAttempt, InterviewPosting)
        .join(
            InterviewPosting,
            InterviewPosting.id == InterviewAttempt.posting_id,
        )
        .filter(
            InterviewAttempt.candidate_id == candidate.id
        )
        .order_by(InterviewAttempt.created_at.desc())
        .all()
    )

    results = []

    for attempt, posting in attempts:
        answered_count = (
            db.query(func.count(InterviewAnswer.id))
            .filter(
                InterviewAnswer.attempt_id == attempt.id,
            )
            .scalar()
        )

        results.append({
            "attempt_id": attempt.id,
            "posting_id": posting.id,
            "title": posting.title,
            "scheduled_at": posting.scheduled_at,
            "duration_minutes": attempt.duration_minutes,
            "status": attempt.status,
            "started_at": attempt.started_at,
            "completed_at": attempt.completed_at,
            "created_at": attempt.created_at,
            "answered_count": answered_count,
            "question_count": len(posting.questions_snapshot or []),
        })

    return results


# =====================================================
# CANDIDATE: START AN INDEPENDENT ATTEMPT
# =====================================================

@candidate_router.post(
    "/postings/{posting_id}/attempts",
    status_code=status.HTTP_201_CREATED,
)
def create_attempt(
    posting_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    posting = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.id == posting_id,
            InterviewPosting.is_published.is_(True),
            InterviewPosting.status == "published",
        )
        .first()
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Published interview posting not found",
        )

    existing = (
        db.query(InterviewAttempt)
        .filter(
            InterviewAttempt.posting_id == posting_id,
            InterviewAttempt.candidate_id == candidate.id,
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="You already have an attempt for this interview",
        )

    attempt = InterviewAttempt(
        posting_id=posting.id,
        candidate_id=candidate.id,
        status="scheduled",
        duration_minutes=posting.duration_minutes,
    )

    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return {
        "message": "Interview attempt created successfully",
        "attempt_id": attempt.id,
        "posting_id": posting.id,
        "status": attempt.status,
    }


# =====================================================
# CANDIDATE: OPEN OWN INTERVIEW ROOM
# =====================================================

@candidate_router.get("/attempts/{attempt_id}/room")
def get_attempt_room(
    attempt_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempt = get_candidate_attempt(
        attempt_id, candidate, db
    )

    posting = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.id == attempt.posting_id
        )
        .first()
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Interview posting not found",
        )

    answers = (
        db.query(InterviewAnswer)
        .filter(
            InterviewAnswer.attempt_id == attempt.id
        )
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )

    return {
        "attempt_id": attempt.id,
        "posting_id": posting.id,
        "title": posting.title,
        "questions": posting.questions_snapshot or [],
        "duration_minutes": attempt.duration_minutes,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "completed_at": attempt.completed_at,
        "answers": [
            {
                "question_index": answer.question_index,
                "question_text": answer.question_text,
                "answer_text": answer.answer_text,
                "speech_metrics": answer.speech_metrics,
            }
            for answer in answers
        ],
    }


# =====================================================
# CANDIDATE: START INTERVIEW TIMER
# =====================================================

@candidate_router.post("/attempts/{attempt_id}/start")
def start_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempt = get_candidate_attempt(
        attempt_id, candidate, db
    )

    if attempt.status == "completed":
        raise HTTPException(
            status_code=400,
            detail="This interview has already been submitted",
        )

    if attempt.status == "expired":
        raise HTTPException(
            status_code=400,
            detail="This interview attempt has expired",
        )

    if attempt.started_at is None:
        attempt.started_at = datetime.now(timezone.utc)
        attempt.status = "in_progress"
        db.commit()
        db.refresh(attempt)

    return {
        "message": "Interview started",
        "attempt_id": attempt.id,
        "started_at": attempt.started_at,
        "duration_minutes": attempt.duration_minutes,
        "status": attempt.status,
    }


# =====================================================
# CANDIDATE: SAVE ANSWER
# =====================================================

@candidate_router.put(
    "/attempts/{attempt_id}/answers/{question_index}"
)
def save_attempt_answer(
    attempt_id: int,
    question_index: int,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    answer_text = payload.get("answer_text", "")

    if not isinstance(answer_text, str):
        raise HTTPException(status_code=422, detail="answer_text must be a string")

    speech_metrics = payload.get("speech_metrics")
    eye_tracking = payload.get("eye_tracking")

    if eye_tracking is not None:
        if not isinstance(eye_tracking, dict):
            raise HTTPException(
                status_code=422,
                detail="eye_tracking must be an object",
            )
    
        allowed_eye_fields = {
            "total_samples",
            "eye_contact_percentage",
            "looking_left_percentage",
            "looking_right_percentage",
            "looking_up_percentage",
            "looking_down_percentage",
        }
    
        if set(eye_tracking) != allowed_eye_fields:
            raise HTTPException(
                status_code=422,
                detail="Invalid eye-tracking fields",
            )
    
        total_samples = eye_tracking["total_samples"]
    
        if (
            not isinstance(total_samples, int)
            or isinstance(total_samples, bool)
            or total_samples <= 0
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid eye-tracking sample count",
            )
    
        for field in allowed_eye_fields - {"total_samples"}:
            value = eye_tracking[field]
    
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not 0 <= value <= 100
            ):
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid eye-tracking value: {field}",
                )
    
        eye_tracking = {
            "total_samples": total_samples,
            **{
                field: int(eye_tracking[field])
                for field in allowed_eye_fields - {"total_samples"}
            },
        }
    
    if speech_metrics is not None:
        if not isinstance(speech_metrics, dict):
            raise HTTPException(status_code=422, detail="speech_metrics must be an object")

        transcript = speech_metrics.get("transcript", "")
        duration = speech_metrics.get("duration_seconds", 0)

        if not isinstance(transcript, str):
            raise HTTPException(status_code=422, detail="Speech transcript must be a string")

        if (
            not isinstance(duration, (int, float))
            or isinstance(duration, bool)
            or duration < 0
            or duration > 7200
        ):
            raise HTTPException(status_code=422, detail="Invalid speech duration")

        import re

        words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", transcript.lower())
        filler_patterns = {
            "um": r"\bum\b",
            "uh": r"\buh\b",
            "erm": r"\berm\b",
            "er": r"\ber\b",
            "ah": r"\bah\b",
            "basically": r"\bbasically\b",
            "actually": r"\bactually\b",
            "literally": r"\bliterally\b",
            "you know": r"\byou\s+know\b",
        }

        filler_counts = {
            label: len(re.findall(pattern, transcript.lower()))
            for label, pattern in filler_patterns.items()
        }
        filler_total = sum(filler_counts.values())
        word_count = len(words)
        duration = round(float(duration), 2)

        speech_metrics = {
            "transcript": transcript,
            "duration_seconds": duration,
            "word_count": word_count,
            "filler_word_count": filler_total,
            "filler_word_breakdown": filler_counts,
            "words_per_minute": (
                round(word_count / (duration / 60), 1)
                if duration > 0 else 0
            ),
        }

    attempt = get_candidate_attempt(
        attempt_id, candidate, db
    )

    if attempt.status != "in_progress" or attempt.started_at is None:
        raise HTTPException(
            status_code=400,
            detail="Interview is not currently in progress",
        )

    deadline = (
        attempt.started_at
        + __import__("datetime").timedelta(
            minutes=attempt.duration_minutes
        )
    )

    if datetime.now(timezone.utc) >= deadline:
        attempt.status = "expired"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Interview time has expired",
        )

    posting = (
        db.query(InterviewPosting)
        .filter(
            InterviewPosting.id == attempt.posting_id
        )
        .first()
    )

    questions = posting.questions_snapshot or []

    if question_index < 0 or question_index >= len(questions):
        raise HTTPException(
            status_code=404,
            detail="Invalid question index",
        )

    question = questions[question_index]
    question_text = question.get("question", "")

    answer = (
        db.query(InterviewAnswer)
        .filter(
            InterviewAnswer.attempt_id == attempt.id,
            InterviewAnswer.question_index == question_index,
        )
        .first()
    )

    existing_metrics = (
        answer.speech_metrics
        if answer is not None and isinstance(answer.speech_metrics, dict)
        else {}
    )

    combined_metrics = dict(existing_metrics)

    if speech_metrics is not None:
        combined_metrics.update(speech_metrics)

    if eye_tracking is not None:
        combined_metrics["eye_tracking"] = eye_tracking

    stored_metrics = combined_metrics or None

    if answer is None:
        answer = InterviewAnswer(
            attempt_id=attempt.id,
            session_id=None,
            question_index=question_index,
            question_text=question_text,
            answer_text=answer_text,
            speech_metrics=stored_metrics,
        )
        db.add(answer)
    else:
        answer.answer_text = answer_text
        answer.question_text = question_text
        answer.speech_metrics = stored_metrics

    db.commit()

    return {
        "message": "Answer saved successfully",
        "question_index": question_index,
    }


# =====================================================
# CANDIDATE: SUBMIT INTERVIEW
# =====================================================

@candidate_router.post("/attempts/{attempt_id}/submit")
def submit_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempt = get_candidate_attempt(attempt_id, candidate, db)

    if attempt.status != "completed":
        if attempt.status not in ["in_progress", "expired"]:
            raise HTTPException(
                status_code=400,
                detail="Interview has not been started",
            )

        # Save completion before attempting assessment generation.
        attempt.status = "completed"
        attempt.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(attempt)

    # Generate the report, or reuse the existing one.
    try:
        report = get_or_create_report(attempt, db)
        report_status = "generated"
        report_id = report.id
    except Exception:
        db.rollback()
        report_status = "pending"
        report_id = None

    return {
        "message": "Interview submitted successfully",
        "attempt_id": attempt.id,
        "status": attempt.status,
        "completed_at": attempt.completed_at,
        "report_status": report_status,
        "report_id": report_id,
    }
@candidate_router.get("/attempts/{attempt_id}/report")
def get_candidate_report(
    attempt_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempt = get_candidate_attempt(attempt_id, candidate, db)

    report = get_or_create_report(attempt, db)
    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.attempt_id == attempt.id)
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )

    answer_metrics = [
        {
            "question_index": answer.question_index,
            "speech_metrics": answer.speech_metrics,
        }
        for answer in answers
    ]

    return {
        "answer_metrics": answer_metrics,
        "id": report.id,
        "attempt_id": report.attempt_id,
        "score": report.score,
        "max_score": report.max_score,
        "percentage": report.percentage,
        "question_results": report.question_results,
        "strengths": report.strengths,
        "improvement_areas": report.improvement_areas,
        "summary": report.summary,
        "generated_by": report.generated_by,
        "generated_at": report.generated_at,
    }
@router.get("/{posting_id}/reports")
def get_recruiter_posting_reports(
    posting_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    posting = get_owned_posting(posting_id, recruiter, db)

    attempts = (
        db.query(InterviewAttempt)
        .filter(
            InterviewAttempt.posting_id == posting.id,
            InterviewAttempt.status == "completed",
        )
        .order_by(InterviewAttempt.completed_at.desc())
        .all()
    )

    results = []

    for attempt in attempts:
        report = get_or_create_report(attempt, db)

        answers = (
            db.query(InterviewAnswer)
            .filter(InterviewAnswer.attempt_id == attempt.id)
            .order_by(InterviewAnswer.question_index.asc())
            .all()
        )

        answer_metrics = [
            {
                "question_index": answer.question_index,
                "speech_metrics": answer.speech_metrics,
            }
            for answer in answers
        ]

        results.append({
            "answer_metrics": answer_metrics,
            "attempt_id": attempt.id,
            "candidate_id": attempt.candidate_id,
            "score": report.score,
            "max_score": report.max_score,
            "percentage": report.percentage,
            "question_results": report.question_results,
            "strengths": report.strengths,
            "improvement_areas": report.improvement_areas,
            "summary": report.summary,
            "generated_by": report.generated_by,
            "generated_at": report.generated_at,
        })

    return {
        "posting_id": posting.id,
        "posting_title": posting.title,
        "total_completed": len(results),
        "reports": results,
    }


# =====================================================
# DOWNLOAD ASSESSMENT REPORTS
# =====================================================

@candidate_router.get("/attempts/{attempt_id}/report/download")
def download_candidate_report(
    attempt_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate),
):
    attempt = get_candidate_attempt(attempt_id, candidate, db)

    if attempt.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Complete the interview before downloading its report",
        )

    report = get_or_create_report(attempt, db)

    posting = (
        db.query(InterviewPosting)
        .filter(InterviewPosting.id == attempt.posting_id)
        .first()
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Interview posting not found",
        )

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.attempt_id == attempt.id)
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )

    pdf_buffer = generate_report_pdf(
        candidate, posting, attempt, report, answers
    )

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                f'attachment; filename="smarthire_assessment_{attempt.id}.pdf"'
        },
    )

@router.get("/{posting_id}/reports/{attempt_id}/download")
def download_recruiter_candidate_report(
    posting_id: int,
    attempt_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter),
):
    posting = get_owned_posting(posting_id, recruiter, db)

    attempt = (
        db.query(InterviewAttempt)
        .filter(
            InterviewAttempt.id == attempt_id,
            InterviewAttempt.posting_id == posting.id,
            InterviewAttempt.status == "completed",
        )
        .first()
    )

    if attempt is None:
        raise HTTPException(
            status_code=404,
            detail="Completed interview attempt not found",
        )

    candidate = (
        db.query(User)
        .filter(User.id == attempt.candidate_id)
        .first()
    )

    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")

    report = get_or_create_report(attempt, db)

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.attempt_id == attempt.id)
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )

    pdf_buffer = generate_report_pdf(
        candidate, posting, attempt, report, answers
    )

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                f'attachment; filename="smarthire_assessment_{attempt.id}.pdf"'
        },
    )

