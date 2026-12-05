
import httpx

from fastapi import HTTPException

from app.core.config import settings


GROQ_TRANSCRIPTION_URL = (
    "https://api.groq.com/openai/v1/audio/transcriptions"
)

TRANSCRIPTION_MODEL = "whisper-large-v3-turbo"

MAX_AUDIO_SIZE = 25 * 1024 * 1024


async def transcribe_audio(
    audio_data: bytes,
    filename: str,
    content_type: str,
) -> str:
    if not settings.GROQ_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Groq API key is not configured.",
        )

    if not audio_data:
        raise HTTPException(
            status_code=400,
            detail="Audio file is empty.",
        )

    if len(audio_data) > MAX_AUDIO_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Audio file exceeds the 25 MB limit.",
        )

    allowed_types = {
        "audio/webm",
        "audio/wav",
        "audio/mpeg",
        "audio/mp4",
        "audio/ogg",
        "audio/mp4a-latm",
        "video/webm",
    }

    normalized_content_type = (
        content_type.split(";")[0].strip().lower()
    )

    if normalized_content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format.",
        )

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
    }

    files = {
        "file": (
            filename,
            audio_data,
            normalized_content_type,
        )
    }

    data = {
        "model": TRANSCRIPTION_MODEL,
        "response_format": "json",
        "temperature": "0",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                GROQ_TRANSCRIPTION_URL,
                headers=headers,
                files=files,
                data=data,
            )

        if response.status_code != 200:
            print(
                "Groq transcription error:",
                response.status_code,
                response.text,
            )

            raise HTTPException(
                status_code=502,
                detail="Speech transcription service failed.",
            )

        result = response.json()
        transcript = result.get("text", "").strip()

        if not transcript:
            raise HTTPException(
                status_code=422,
                detail="No speech could be transcribed from the audio.",
            )

        return transcript

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Speech transcription request timed out.",
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to speech transcription service.",
        )
