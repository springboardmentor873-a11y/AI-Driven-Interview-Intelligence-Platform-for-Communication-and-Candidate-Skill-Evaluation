
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import subprocess
import tempfile

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    UploadFile,
    File,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.models import InterviewSession, User
from app.schemas import (
    InterviewSessionCreate,
    InterviewSessionUpdate,
    InterviewSessionResponse,
    RecruiterInterviewSessionResponse,
)
from app.dependencies import require_roles

from app.services.video_analysis import analyze_interview_video
from app.services.audio_analysis import (
    analyze_interview_audio,
    FFMPEG_PATH,
)


router = APIRouter(
    prefix="/api/interview-sessions",
    tags=["Interview Sessions"]
)


# =========================================================
# RECORDING CONFIGURATION
# =========================================================

BACKEND_DIR = Path(__file__).resolve().parents[2]

RECORDING_DIR = BACKEND_DIR / "storage" / "interview_recordings"

MAX_RECORDING_SIZE = 100 * 1024 * 1024  # 100 MB
CHUNK_SIZE = 1024 * 1024  # 1 MB

ALLOWED_MIME_TYPES = {
    "video/webm": "webm",
    "video/mp4": "mp4",
}


def ensure_recording_table(db: Session):
    """
    Creates a separate recording metadata table.
    Existing application tables are not modified.
    """

    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS interview_recordings (
                id BIGSERIAL PRIMARY KEY,
                session_id BIGINT NOT NULL UNIQUE
                    REFERENCES interview_sessions(id)
                    ON DELETE CASCADE,
                candidate_id BIGINT NOT NULL
                    REFERENCES users(id)
                    ON DELETE CASCADE,
                storage_path VARCHAR(500) NOT NULL,
                original_filename VARCHAR(255),
                mime_type VARCHAR(100) NOT NULL,
                file_size BIGINT NOT NULL,
                uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
    )


# =========================================================
# 1. CREATE INTERVIEW SESSION
# =========================================================

@router.post(
    "/",
    response_model=InterviewSessionResponse,
    status_code=status.HTTP_201_CREATED
)
def create_interview_session(
    session_data: InterviewSessionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    new_session = InterviewSession(
        candidate_id=current_user.id,
        interview_type=session_data.interview_type,
        difficulty=session_data.difficulty,
        questions=session_data.questions,
        answers=[],
        status="in_progress"
    )

    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return new_session


# =========================================================
# 2. GET ALL SESSIONS OF LOGGED-IN CANDIDATE
# =========================================================

@router.get(
    "/my-sessions",
    response_model=list[InterviewSessionResponse]
)
def get_my_sessions(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.candidate_id == current_user.id
        )
        .order_by(InterviewSession.started_at.desc())
        .all()
    )

    return sessions


# =========================================================
# 3. RECRUITER: GET ALL CANDIDATE INTERVIEW SESSIONS
# =========================================================

@router.get(
    "/recruiter/all-sessions",
    response_model=list[RecruiterInterviewSessionResponse]
)
def get_all_candidate_sessions(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("recruiter"))
):
    sessions = (
        db.query(InterviewSession, User.full_name, User.email)
        .join(
            User,
            InterviewSession.candidate_id == User.id
        )
        .order_by(InterviewSession.started_at.desc())
        .all()
    )

    result = []

    for session, candidate_name, candidate_email in sessions:

        session_data = {
            column.name: getattr(session, column.name)
            for column in InterviewSession.__table__.columns
        }

        session_data["candidate_name"] = candidate_name
        session_data["candidate_email"] = candidate_email

        result.append(session_data)

    return result


# =========================================================
# 4. GET SINGLE INTERVIEW SESSION
# =========================================================

@router.get(
    "/{session_id}",
    response_model=InterviewSessionResponse
)
def get_interview_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.candidate_id == current_user.id
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    return session


# =========================================================
# 5. UPDATE INTERVIEW SESSION
# =========================================================

@router.patch(
    "/{session_id}",
    response_model=InterviewSessionResponse
)
def update_interview_session(
    session_id: int,
    session_data: InterviewSessionUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.candidate_id == current_user.id
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if session.status == "completed":
        raise HTTPException(
            status_code=400,
            detail="Completed interview cannot be modified"
        )

    update_data = session_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(session, field, value)

    if update_data.get("status") == "completed":
        session.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(session)

    return session


# =========================================================
# 6. UPLOAD INTERVIEW RECORDING
# =========================================================

@router.post("/{session_id}/recording")
async def upload_interview_recording(
    session_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.candidate_id == current_user.id
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if session.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail="Recording can only be uploaded for an in-progress interview."
        )

    mime_type = (
        (file.content_type or "")
        .split(";")[0]
        .strip()
        .lower()
    )

    if mime_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported recording format. Please upload WebM or MP4."
        )

    extension = ALLOWED_MIME_TYPES[mime_type]

    RECORDING_DIR.mkdir(parents=True, exist_ok=True)

    generated_filename = f"{uuid4().hex}.{extension}"

    final_path = RECORDING_DIR / generated_filename

    temporary_path = RECORDING_DIR / f"{generated_filename}.part"

    total_size = 0
    old_storage_path = None

    try:

        # Stream upload in chunks instead of loading
        # the full recording into memory.

        with open(temporary_path, "wb") as destination:

            while True:

                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_RECORDING_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Recording is too large. Maximum allowed size is 100 MB."
                    )

                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded recording is empty."
            )

        # Rename after complete upload.

        temporary_path.replace(final_path)

        ensure_recording_table(db)

        existing = db.execute(
            text(
                """
                SELECT storage_path
                FROM interview_recordings
                WHERE session_id = :session_id
                """
            ),
            {"session_id": session_id}
        ).first()

        if existing:
            old_storage_path = existing.storage_path

        safe_original_filename = (
            Path(file.filename or "interview-recording").name[:255]
        )

        relative_storage_path = (
            Path("storage")
            / "interview_recordings"
            / generated_filename
        ).as_posix()

        db.execute(
            text(
                """
                INSERT INTO interview_recordings (
                    session_id,
                    candidate_id,
                    storage_path,
                    original_filename,
                    mime_type,
                    file_size,
                    uploaded_at
                )
                VALUES (
                    :session_id,
                    :candidate_id,
                    :storage_path,
                    :original_filename,
                    :mime_type,
                    :file_size,
                    NOW()
                )
                ON CONFLICT (session_id)
                DO UPDATE SET
                    candidate_id = EXCLUDED.candidate_id,
                    storage_path = EXCLUDED.storage_path,
                    original_filename = EXCLUDED.original_filename,
                    mime_type = EXCLUDED.mime_type,
                    file_size = EXCLUDED.file_size,
                    uploaded_at = NOW()
                """
            ),
            {
                "session_id": session_id,
                "candidate_id": current_user.id,
                "storage_path": relative_storage_path,
                "original_filename": safe_original_filename,
                "mime_type": mime_type,
                "file_size": total_size,
            }
        )

        db.commit()

        # Delete previous recording only after DB commit succeeds.

        if old_storage_path:

            old_path = (
                BACKEND_DIR / old_storage_path
            ).resolve()

            if old_path.is_relative_to(RECORDING_DIR.resolve()):

                if old_path.exists() and old_path != final_path:
                    old_path.unlink()

        return {
            "message": "Interview recording uploaded successfully.",
            "session_id": session_id,
            "filename": safe_original_filename,
            "mime_type": mime_type,
            "file_size": total_size,
        }

    except Exception:

        db.rollback()

        if final_path.exists():
            final_path.unlink()

        raise

    finally:

        if temporary_path.exists():
            temporary_path.unlink()

        await file.close()


# =========================================================
# 7. PLAY / DOWNLOAD INTERVIEW RECORDING
# =========================================================

@router.get("/{session_id}/recording")
def get_interview_recording(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.candidate_id == current_user.id
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    ensure_recording_table(db)

    recording = db.execute(
        text(
            """
            SELECT storage_path, original_filename, mime_type
            FROM interview_recordings
            WHERE session_id = :session_id
              AND candidate_id = :candidate_id
            """
        ),
        {
            "session_id": session_id,
            "candidate_id": current_user.id,
        }
    ).first()

    if not recording:
        raise HTTPException(
            status_code=404,
            detail="Recording not found for this interview."
        )

    recording_path = (
        BACKEND_DIR / recording.storage_path
    ).resolve()

    if not recording_path.is_relative_to(RECORDING_DIR.resolve()):
        raise HTTPException(
            status_code=403,
            detail="Invalid recording path."
        )

    if not recording_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Recording file is missing from storage."
        )

    return FileResponse(
        path=str(recording_path),
        media_type=recording.mime_type,
        filename=recording.original_filename,
    )


# =========================================================
# 8. ANALYZE COMPLETED INTERVIEW VIDEO + AUDIO
# =========================================================

@router.post("/{session_id}/analyze-video")
def analyze_interview_session_video(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("candidate"))
):

    # -----------------------------------------------------
    # CHECK INTERVIEW SESSION
    # -----------------------------------------------------

    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.candidate_id == current_user.id
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found."
        )

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Video and audio analysis is available only after the interview is completed."
        )

    # -----------------------------------------------------
    # GET RECORDING INFORMATION
    # -----------------------------------------------------

    ensure_recording_table(db)

    recording = db.execute(
        text(
            """
            SELECT storage_path, mime_type
            FROM interview_recordings
            WHERE session_id = :session_id
              AND candidate_id = :candidate_id
            """
        ),
        {
            "session_id": session_id,
            "candidate_id": current_user.id,
        }
    ).first()

    if not recording:
        raise HTTPException(
            status_code=404,
            detail="Recording not found for this interview."
        )

    recording_path = (
        BACKEND_DIR / recording.storage_path
    ).resolve()

    # Prevent paths outside the dedicated recording directory.

    if not recording_path.is_relative_to(RECORDING_DIR.resolve()):
        raise HTTPException(
            status_code=403,
            detail="Invalid recording path."
        )

    if not recording_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Recording file is missing from storage."
        )

    # -----------------------------------------------------
    # 1. VIDEO ANALYSIS
    # -----------------------------------------------------

    try:

        video_result = analyze_interview_video(
            str(recording_path)
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Interview recording file was not found."
        )

    except (ValueError, RuntimeError) as exc:

        raise HTTPException(
            status_code=422,
            detail=f"Video analysis could not be completed: {str(exc)}"
        )

    # -----------------------------------------------------
    # 2. AUDIO ANALYSIS
    # -----------------------------------------------------

    audio_result = {
        "status": "unavailable",
        "reason": "Audio analysis could not be completed.",
        "limitations": [
            "Silence does not necessarily indicate hesitation.",
            "Audio pauses cannot independently establish psychological confidence."
        ]
    }

    try:

        if not FFMPEG_PATH:
            raise FileNotFoundError(
                "FFmpeg executable was not found."
            )

        # Create temporary directory.
        # Extracted WAV is automatically deleted afterward.

        with tempfile.TemporaryDirectory() as temp_dir:

            wav_path = Path(temp_dir) / "interview_audio.wav"

            # Extract mono 16 kHz WAV from video recording.

            subprocess.run(
                [
                    str(FFMPEG_PATH),
                    "-y",
                    "-i",
                    str(recording_path),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-c:a",
                    "pcm_s16le",
                    str(wav_path)
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=600
            )

            # Run audio analysis.

            audio_result = analyze_interview_audio(
                audio_path=str(wav_path)
            )

    except FileNotFoundError:

        audio_result = {
            "status": "unavailable",
            "reason": "FFmpeg executable or audio file was not found.",
            "limitations": [
                "Audio extraction could not be performed."
            ]
        }

    except subprocess.CalledProcessError:

        audio_result = {
            "status": "unavailable",
            "reason": "Audio stream could not be extracted from the recording.",
            "limitations": [
                "The recording may not contain a supported audio stream."
            ]
        }

    except subprocess.TimeoutExpired:

        audio_result = {
            "status": "failed",
            "reason": "Audio extraction timed out.",
            "limitations": [
                "The recording took too long to process."
            ]
        }

    except Exception as exc:

        audio_result = {
            "status": "failed",
            "reason": str(exc),
            "limitations": [
                "Audio analysis could not be completed.",
                "Video analysis results are still available."
            ]
        }

    # -----------------------------------------------------
    # 3. SAVE RESULTS IN EXISTING EVALUATION
    # -----------------------------------------------------

    existing_evaluation = session.evaluation or {}

    if not isinstance(existing_evaluation, dict):
        existing_evaluation = {}

    # Preserve existing AI evaluation and communication analysis.

    updated_evaluation = dict(existing_evaluation)

    updated_evaluation["video_analysis"] = video_result

    updated_evaluation["audio_analysis"] = audio_result

    session.evaluation = updated_evaluation

    # -----------------------------------------------------
    # 4. COMMIT RESULTS
    # -----------------------------------------------------

    try:

        db.commit()

        db.refresh(session)

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Audio/video analysis was completed, but saving the result failed."
        )

    # -----------------------------------------------------
    # 5. RETURN RESPONSE
    # -----------------------------------------------------

    return {
        "message": "Interview audio and video analysis completed.",
        "session_id": session_id,
        "video_analysis": video_result,
        "audio_analysis": audio_result,
        "evaluation": session.evaluation,
    }
