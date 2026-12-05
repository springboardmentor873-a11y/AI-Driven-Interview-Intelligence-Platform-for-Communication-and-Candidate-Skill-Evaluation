
from fastapi import APIRouter, Depends, File, UploadFile

from app.core.dependencies import require_role
from app.models.user import User
from app.services.speech_to_text import transcribe_audio
from app.services.filler_word_detector import detect_filler_words


router = APIRouter(
    prefix="/api/speech",
    tags=["Speech"],
)


@router.post("/transcribe")
async def transcribe_speech(
    audio: UploadFile = File(...),
    current_user: User = Depends(require_role("job_seeker")),
):
    content_type = audio.content_type or ""
    audio_data = await audio.read()

    transcript = await transcribe_audio(
        audio_data=audio_data,
        filename=audio.filename or "recording.webm",
        content_type=content_type,
    )

    filler_analysis = detect_filler_words(transcript)

    return {
        "transcript": transcript,
        "filler_analysis": filler_analysis,
    }
