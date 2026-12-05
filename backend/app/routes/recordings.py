
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.interview import InterviewSession
from app.models.interview_recording import InterviewRecording


router = APIRouter(
    prefix="/api/recordings",
    tags=["Interview Recordings"]
)


RECORDING_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "interview_recordings"
)

MAX_VIDEO_SIZE = 100 * 1024 * 1024
MAX_AUDIO_SIZE = 25 * 1024 * 1024

VIDEO_TYPES = {
    "video/webm": ".webm",
    "video/mp4": ".mp4",
}

AUDIO_TYPES = {
    "audio/webm": ".webm",
    "audio/mp4": ".mp4",
    "audio/wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/ogg": ".ogg",
}


async def save_recording_file(
    upload: UploadFile,
    allowed_types: dict,
    max_size: int,
    prefix: str,
):
    content_type = (
        (upload.content_type or "")
        .split(";")[0]
        .strip()
        .lower()
    )

    if content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported {prefix} recording format."
        )

    extension = allowed_types[content_type]
    filename = f"{uuid4().hex}_{prefix}{extension}"

    RECORDING_DIR.mkdir(parents=True, exist_ok=True)

    file_path = RECORDING_DIR / filename
    total_size = 0

    try:
        with file_path.open("wb") as destination:
            while True:
                chunk = await upload.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > max_size:
                    raise HTTPException(
                        status_code=413,
                        detail=f"{prefix.capitalize()} recording exceeds the size limit."
                    )

                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail=f"{prefix.capitalize()} recording is empty."
            )

        return file_path

    except Exception:
        file_path.unlink(missing_ok=True)
        raise

    finally:
        await upload.close()


@router.post(
    "/{session_id}/upload",
    status_code=status.HTTP_201_CREATED
)
async def upload_interview_recordings(
    session_id: int,
    video_file: UploadFile = File(...),
    audio_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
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
            detail="Interview session not found."
        )

    existing = (
        db.query(InterviewRecording)
        .filter(InterviewRecording.session_id == session_id)
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Recordings already exist for this interview."
        )

    video_path = None
    audio_path = None

    try:
        video_path = await save_recording_file(
            video_file,
            VIDEO_TYPES,
            MAX_VIDEO_SIZE,
            "video",
        )

        audio_path = await save_recording_file(
            audio_file,
            AUDIO_TYPES,
            MAX_AUDIO_SIZE,
            "audio",
        )

        recording = InterviewRecording(
            session_id=session_id,
            user_id=current_user.id,
            video_path=str(video_path.relative_to(RECORDING_DIR.parent.parent)),
            audio_path=str(audio_path.relative_to(RECORDING_DIR.parent.parent)),
        )

        db.add(recording)
        db.commit()
        db.refresh(recording)

        return {
            "message": "Interview recordings uploaded successfully.",
            "recording_id": recording.id,
            "session_id": session_id,
        }

    except Exception:
        db.rollback()

        if video_path:
            video_path.unlink(missing_ok=True)

        if audio_path:
            audio_path.unlink(missing_ok=True)

        raise
