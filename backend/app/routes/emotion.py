
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.dependencies import require_role
from app.models.user import User
from app.services.emotion_recognition import analyze_facial_expression
import logging

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/emotion",
    tags=["Emotion Recognition"],
)


@router.post("/analyze-frame")
async def analyze_emotion_frame(
    image: UploadFile = File(...),
    current_user: User = Depends(require_role("job_seeker")),
):
    content_type = image.content_type or ""

    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a valid image.",
        )

    image_bytes = await image.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded image is empty.",
        )

    if len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Image size must not exceed 5 MB.",
        )

    try:
        result = analyze_facial_expression(image_bytes)
        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Emotion recognition failed: %s", error)
        raise HTTPException(
            status_code=500,
            detail="Facial-expression analysis is temporarily unavailable.",
        ) from error
