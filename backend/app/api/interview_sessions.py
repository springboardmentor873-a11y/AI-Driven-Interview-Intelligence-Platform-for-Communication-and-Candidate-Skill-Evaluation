from datetime import datetime, timezone
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.api.recruiter import get_approved_recruiter
from app.database.database import get_db
from app.models.user import User, UserRole
from app.models.interview_template import InterviewTemplate
from app.models.interview_session import InterviewSession
from app.models.interview_answer import InterviewAnswer
from app.schemas.interview_session import (
    InterviewSessionCreate,
    InterviewSessionUpdate,
    InterviewSessionResponse,
)


router = APIRouter(
    prefix="/recruiter/sessions",
    tags=["Interview Sessions"]
)
candidate_router = APIRouter(
    prefix="/candidate",
    tags=["Candidate Interviews"]
)

require_candidate = require_roles(UserRole.CANDIDATE)

def get_recruiter_session(
    session_id: int,
    recruiter: User,
    db: Session
):
    interview = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.recruiter_id == recruiter.id
        )
        .first()
    )

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found"
        )

    return interview


# ==========================================
# CREATE AND ASSIGN INTERVIEW SESSION
# ==========================================

@router.post(
    "",
    response_model=InterviewSessionResponse,
    status_code=status.HTTP_201_CREATED
)
def create_session(
    session_data: InterviewSessionCreate,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    candidate = db.query(User).filter(
        User.id == session_data.candidate_id,
        User.role == UserRole.CANDIDATE,
        User.is_active.is_(True)
    ).first()

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active candidate not found"
        )

    if session_data.template_id is not None:
        template = db.query(InterviewTemplate).filter(
            InterviewTemplate.id == session_data.template_id,
            InterviewTemplate.recruiter_id == recruiter.id
        ).first()

        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview template not found"
            )

    interview = InterviewSession(
        recruiter_id=recruiter.id,
        candidate_id=candidate.id,
        template_id=session_data.template_id,
        title=session_data.title,
        scheduled_at=session_data.scheduled_at,
        duration_minutes=session_data.duration_minutes,
        notes=session_data.notes,
        status="scheduled"
    )

    db.add(interview)
    db.commit()
    db.refresh(interview)

    return interview


# ==========================================
# LIST SESSIONS AND INTERVIEW HISTORY
# ==========================================

@router.get(
    "",
    response_model=list[InterviewSessionResponse]
)
def list_sessions(
    session_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(scheduled|in_progress|completed|cancelled)$"
    ),
    candidate_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    query = db.query(InterviewSession).filter(
        InterviewSession.recruiter_id == recruiter.id
    )

    if session_status:
        query = query.filter(
            InterviewSession.status == session_status
        )

    if candidate_id:
        query = query.filter(
            InterviewSession.candidate_id == candidate_id
        )

    return query.order_by(
        InterviewSession.scheduled_at.desc()
    ).all()


# ==========================================
# VIEW SESSION DETAILS
# ==========================================

@router.get(
    "/{session_id}",
    response_model=InterviewSessionResponse
)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    return get_recruiter_session(
        session_id, recruiter, db
    )


# ==========================================
# UPDATE / RESCHEDULE / TRACK STATUS
# ==========================================

@router.put(
    "/{session_id}",
    response_model=InterviewSessionResponse
)
def update_session(
    session_id: int,
    session_data: InterviewSessionUpdate,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    interview = get_recruiter_session(
        session_id, recruiter, db
    )

    updates = session_data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update fields provided"
        )

    for field, value in updates.items():
        setattr(interview, field, value)

    db.commit()
    db.refresh(interview)

    return interview


# ==========================================
# CANCEL SESSION (PRESERVE HISTORY)
# ==========================================

@router.delete(
    "/{session_id}",
    status_code=status.HTTP_200_OK
)
def cancel_session(
    session_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    interview = get_recruiter_session(
        session_id, recruiter, db
    )

    if interview.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Completed interviews cannot be cancelled"
        )

    interview.status = "cancelled"

    db.commit()

    return {
        "message": "Interview session cancelled successfully",
        "session_id": interview.id,
        "status": interview.status
    }


# ==========================================
# PERMANENTLY DELETE SESSION
# ==========================================

@router.delete(
    "/{session_id}/permanent",
    status_code=status.HTTP_200_OK
)
def permanently_delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    recruiter: User = Depends(get_approved_recruiter)
):
    interview = get_recruiter_session(
        session_id, recruiter, db
    )

    db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == session_id
    ).delete(synchronize_session=False)

    db.delete(interview)
    db.commit()

    return {
        "message": "Interview session permanently deleted",
        "session_id": session_id
    }

# ==========================================
# CANDIDATE: VIEW RECRUITER-CREATED TEMPLATES
# ==========================================

@candidate_router.get("/interview-templates")
def get_candidate_interview_templates(
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    templates = (
        db.query(InterviewTemplate)
        .join(User, User.id == InterviewTemplate.recruiter_id)
        .filter(User.is_active.is_(True))
        .order_by(InterviewTemplate.created_at.desc())
        .all()
    )

    return [
        {
            "id": template.id,
            "title": template.title,
            "description": template.description,
            "category": template.category,
            "difficulty": template.difficulty,
            "duration_minutes": template.duration_minutes,
            "recruiter_name": db.query(User.full_name).filter(
                User.id == template.recruiter_id
            ).scalar(),
            "questions": [
                {"question": q.get("question", "")}
                for q in (template.questions or [])
                if isinstance(q, dict)
            ]
        }
        for template in templates
    ]


# ==========================================
# CANDIDATE: LIST ASSIGNED INTERVIEW SESSIONS
# ==========================================

@candidate_router.get("/sessions")
def get_candidate_sessions(
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.candidate_id == candidate.id)
        .order_by(InterviewSession.scheduled_at.desc())
        .all()
    )

    results = []

    for interview in sessions:
        template = None

        if interview.template_id is not None:
            template = db.query(InterviewTemplate).filter(
                InterviewTemplate.id == interview.template_id
            ).first()

        results.append({
            "id": interview.id,
            "title": interview.title,
            "template_id": interview.template_id,
            "template_title": template.title if template else None,
            "category": template.category if template else None,
            "difficulty": template.difficulty if template else None,
            "duration_minutes": interview.duration_minutes,
            "scheduled_at": interview.scheduled_at,
            "status": interview.status,
            "questions_count": len(template.questions or []) if template else 0
        })

    return results


# ==========================================
# CANDIDATE: LOAD INTERVIEW ROOM
# ==========================================

@candidate_router.get("/sessions/{session_id}/room")
def get_candidate_interview_room(
    session_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    interview = db.query(InterviewSession).filter(
        InterviewSession.id == session_id,
        InterviewSession.candidate_id == candidate.id
    ).first()

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found"
        )

    if interview.template_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview template is not available"
        )

    template = db.query(InterviewTemplate).filter(
        InterviewTemplate.id == interview.template_id
    ).first()

    if template is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview template not found"
        )

    saved_answers = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == interview.id
    ).order_by(InterviewAnswer.question_index).all()

    return {
        "session_id": interview.id,
        "template_id": template.id,
        "title": interview.title,
        "category": template.category,
        "difficulty": template.difficulty,
        "duration_minutes": interview.duration_minutes,
        "status": interview.status,
        "started_at": interview.started_at.isoformat() if interview.started_at else None,
        "questions": [
            {
                "question": question.get("question", "")
            }
            for question in (template.questions or [])
            if isinstance(question, dict)
        ],
        "answers": [
            {
                "question_index": answer.question_index,
                "question_text": answer.question_text,
                "answer_text": answer.answer_text
            }
            for answer in saved_answers
        ]
    }


# ==========================================
# CANDIDATE: START INTERVIEW
# ==========================================

@candidate_router.post("/sessions/{session_id}/start")
def start_candidate_interview(
    session_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    interview = db.query(InterviewSession).filter(
        InterviewSession.id == session_id,
        InterviewSession.candidate_id == candidate.id
    ).first()

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found"
        )

    if interview.status in ["completed", "cancelled"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot start an interview with status: {interview.status}"
        )

    if interview.status == "scheduled":
        interview.status = "in_progress"
        interview.started_at = datetime.now(timezone.utc)
    elif interview.started_at is None:
        interview.started_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(interview)

    return {
        "message": "Interview started successfully",
        "session_id": interview.id,
        "status": interview.status,
        "duration_minutes": interview.duration_minutes,
        "started_at": interview.started_at.isoformat()
    }



# ==========================================
# CANDIDATE: SAVE / UPDATE INTERVIEW ANSWER
# ==========================================

@candidate_router.put("/sessions/{session_id}/answers/{question_index}")
def save_candidate_interview_answer(
    session_id: int,
    question_index: int,
    answer_text: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    interview = db.query(InterviewSession).filter(
        InterviewSession.id == session_id,
        InterviewSession.candidate_id == candidate.id
    ).first()

    if interview is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if interview.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail="Interview is not currently in progress"
        )

    template = db.query(InterviewTemplate).filter(
        InterviewTemplate.id == interview.template_id
    ).first()

    if template is None:
        raise HTTPException(
            status_code=404,
            detail="Interview template not found"
        )

    questions = [
        question for question in (template.questions or [])
        if isinstance(question, dict) and question.get("question")
    ]

    if question_index < 0 or question_index >= len(questions):
        raise HTTPException(
            status_code=400,
            detail="Invalid question index"
        )

    question_text = questions[question_index]["question"]

    answer = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == interview.id,
        InterviewAnswer.question_index == question_index
    ).first()

    if answer is None:
        answer = InterviewAnswer(
            session_id=interview.id,
            question_index=question_index,
            question_text=question_text,
            answer_text=answer_text
        )
        db.add(answer)
    else:
        answer.question_text = question_text
        answer.answer_text = answer_text

    db.commit()
    db.refresh(answer)

    return {
        "message": "Answer saved successfully",
        "question_index": answer.question_index,
        "answer_id": answer.id
    }


# ==========================================
# CANDIDATE: SUBMIT INTERVIEW
# ==========================================

@candidate_router.post("/sessions/{session_id}/submit")
def submit_candidate_interview(
    session_id: int,
    db: Session = Depends(get_db),
    candidate: User = Depends(require_candidate)
):
    interview = db.query(InterviewSession).filter(
        InterviewSession.id == session_id,
        InterviewSession.candidate_id == candidate.id
    ).first()

    if interview is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if interview.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail="Only an in-progress interview can be submitted"
        )

    answers_count = db.query(InterviewAnswer).filter(
        InterviewAnswer.session_id == interview.id
    ).count()

    interview.status = "completed"

    db.commit()
    db.refresh(interview)

    return {
        "message": "Interview submitted successfully",
        "session_id": interview.id,
        "status": interview.status,
        "answers_saved": answers_count
    }



