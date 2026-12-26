"""Webcam frame quality checks, MediaPipe Face Landmarker eye-contact, and expression signals."""

import asyncio
import atexit
import contextlib
import logging
import math
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.core.clock import utcnow

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "mplconfig"))

logger = logging.getLogger(__name__)

MIN_VALID_OBSERVATION_FRAMES = 3
DEFAULT_MODEL_RELATIVE_PATH = "app/ai/assets/face_landmarker.task"

OBSERVABLE_EXPRESSIONS = (
    "attentive_neutral",
    "smiling_engaged",
    "focused_brow_furrow",
    "speaking_active",
    "looking_away_or_distracted",
)

OBSERVATION_DISCLAIMER = (
    "Metrics reflect indicative visual presentation signals (camera framing, approximate gaze "
    "alignment, and observable facial movements) and do not infer internal emotions, "
    "honesty, or personality traits."
)

_MODEL_LOCK = threading.Lock()
_VISION_PROCESS_LOCK = threading.Lock()  # serialize frame decode + inference under 512MB limit
_LANDMARKER_CACHE: dict[str, Any] = {}
_HAAR_LOCK = threading.Lock()
_HAAR_CASCADE: cv2.CascadeClassifier | None = None


def _close_cached_landmarkers() -> None:
    """Release cached MediaPipe detectors cleanly before Python interpreter shutdown."""
    with _MODEL_LOCK:
        for detector in list(_LANDMARKER_CACHE.values()):
            with contextlib.suppress(Exception):
                detector.close()
        _LANDMARKER_CACHE.clear()


atexit.register(_close_cached_landmarkers)


def _resolve_model_path(model_path: str | None = None) -> Path | None:
    candidate = Path(model_path or DEFAULT_MODEL_RELATIVE_PATH)
    if candidate.is_file():
        return candidate
    backend_root = Path(__file__).resolve().parents[2]
    resolved = backend_root / candidate
    if resolved.is_file():
        return resolved
    return None


def _get_face_landmarker(model_path: str | None = None) -> Any | None:
    """Lazily load and cache a single CPU MediaPipe FaceLandmarker instance."""
    resolved = _resolve_model_path(model_path)
    if resolved is None:
        return None

    key = str(resolved)
    with _MODEL_LOCK:
        if key in _LANDMARKER_CACHE:
            return _LANDMARKER_CACHE[key]
        try:
            from mediapipe.tasks.python import BaseOptions
            from mediapipe.tasks.python.vision import (
                FaceLandmarker,
                FaceLandmarkerOptions,
                RunningMode,
            )

            options = FaceLandmarkerOptions(
                base_options=BaseOptions(
                    model_asset_path=key,
                    delegate=BaseOptions.Delegate.CPU,
                ),
                running_mode=RunningMode.IMAGE,
                num_faces=2,
                min_face_detection_confidence=0.45,
                min_face_presence_confidence=0.45,
                min_tracking_confidence=0.45,
                output_face_blendshapes=True,
                output_facial_transformation_matrixes=True,
            )
            detector = FaceLandmarker.create_from_options(options)
            _LANDMARKER_CACHE[key] = detector
            return detector
        except Exception as exc:
            logger.warning("Failed to load MediaPipe FaceLandmarker: %s", exc)
            return None


def _get_haar_cascade() -> cv2.CascadeClassifier | None:
    global _HAAR_CASCADE
    with _HAAR_LOCK:
        if _HAAR_CASCADE is not None:
            return _HAAR_CASCADE
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        if cascade_path.is_file():
            _HAAR_CASCADE = cv2.CascadeClassifier(str(cascade_path))
        return _HAAR_CASCADE


def _assess_frame_quality(bgr_frame: np.ndarray) -> tuple[str, float, float]:
    """Assess illumination and possible camera obstruction from frame luminance and contrast."""
    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    mean_luminance = float(np.mean(gray))
    std_contrast = float(np.std(gray))

    if std_contrast < 6.0:
        return "camera_obstructed", round(mean_luminance, 1), round(std_contrast, 1)
    if mean_luminance < 35.0:
        return "poor_lighting_dark", round(mean_luminance, 1), round(std_contrast, 1)
    if mean_luminance > 245.0:
        return "poor_lighting_overexposed", round(mean_luminance, 1), round(std_contrast, 1)
    return "adequate", round(mean_luminance, 1), round(std_contrast, 1)


def _extract_head_pose_angles(matrix: Any) -> tuple[float, float]:
    """Extract approximate yaw and pitch (degrees) from 4x4 facial transformation matrix."""
    arr = np.asarray(matrix, dtype=float)
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return 0.0, 0.0
    yaw = math.degrees(math.atan2(float(arr[0, 2]), float(arr[2, 2])))
    sin_pitch = max(-1.0, min(1.0, -float(arr[1, 2])))
    pitch = math.degrees(math.asin(sin_pitch))
    return yaw, pitch


def _estimate_eye_contact_and_expression(
    blendshape_map: dict[str, float],
    head_yaw_deg: float,
    head_pitch_deg: float,
) -> tuple[bool, str]:
    """Estimate camera eye-contact alignment and classify observable facial presentation."""
    # Allow natural slight head movement (+/-24 deg yaw, +/-20 deg pitch)
    head_aligned = abs(head_yaw_deg) <= 24.0 and abs(head_pitch_deg) <= 20.0

    left_blink = blendshape_map.get("eyeBlinkLeft", 0.0)
    right_blink = blendshape_map.get("eyeBlinkRight", 0.0)
    is_blinking = left_blink > 0.65 and right_blink > 0.65

    horiz_gaze = max(
        blendshape_map.get("eyeLookInLeft", 0.0),
        blendshape_map.get("eyeLookOutLeft", 0.0),
        blendshape_map.get("eyeLookInRight", 0.0),
        blendshape_map.get("eyeLookOutRight", 0.0),
    )
    vert_gaze = max(
        blendshape_map.get("eyeLookUpLeft", 0.0),
        blendshape_map.get("eyeLookUpRight", 0.0),
        blendshape_map.get("eyeLookDownLeft", 0.0),
        blendshape_map.get("eyeLookDownRight", 0.0),
    )

    if is_blinking:
        # Do not penalize natural eye blinks when head is aligned toward camera
        eye_contact = head_aligned
    else:
        eye_contact = head_aligned and horiz_gaze <= 0.48 and vert_gaze <= 0.52

    if not eye_contact:
        return False, "looking_away_or_distracted"

    smile_avg = 0.5 * (
        blendshape_map.get("mouthSmileLeft", 0.0) + blendshape_map.get("mouthSmileRight", 0.0)
    )
    brow_down_avg = 0.5 * (
        blendshape_map.get("browDownLeft", 0.0) + blendshape_map.get("browDownRight", 0.0)
    )
    jaw_open = blendshape_map.get("jawOpen", 0.0)

    if smile_avg >= 0.30:
        expression = "smiling_engaged"
    elif jaw_open >= 0.18:
        expression = "speaking_active"
    elif brow_down_avg >= 0.35:
        expression = "focused_brow_furrow"
    else:
        expression = "attentive_neutral"

    return True, expression


def analyze_video_frame_sync(
    image_bytes: bytes,
    *,
    model_path: str | None = None,
    max_size_mb: int = 2,
) -> dict[str, Any]:
    """Decode and analyze a single webcam JPEG/PNG frame in memory without persisting raw bytes."""
    if not image_bytes:
        raise ValueError("Video frame payload is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(image_bytes) > max_bytes:
        raise ValueError(f"Video frame exceeds {max_size_mb} MB size limit.")

    buf = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr_frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if bgr_frame is None or bgr_frame.size == 0:
        raise ValueError("Invalid or corrupted image frame.")

    lighting_status, luminance, contrast = _assess_frame_quality(bgr_frame)

    if lighting_status == "camera_obstructed":
        return {
            "frame_status": "camera_obstructed",
            "face_detected": False,
            "face_count": 0,
            "lighting_status": lighting_status,
            "mean_luminance": luminance,
            "contrast": contrast,
            "eye_contact_in_frame": None,
            "observable_expression": None,
            "analysis_engine": "pixel_quality_guard",
        }

    detector = _get_face_landmarker(model_path)
    if detector is not None:
        import mediapipe as mp

        rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        with _MODEL_LOCK:
            detection = detector.detect(mp_image)

        face_count = len(detection.face_landmarks or [])
        if face_count == 0:
            return {
                "frame_status": (
                    lighting_status if lighting_status != "adequate" else "face_not_detected"
                ),
                "face_detected": False,
                "face_count": 0,
                "lighting_status": lighting_status,
                "mean_luminance": luminance,
                "contrast": contrast,
                "eye_contact_in_frame": None,
                "observable_expression": None,
                "analysis_engine": "mediapipe_face_landmarker",
            }

        if face_count > 1:
            return {
                "frame_status": "multiple_faces",
                "face_detected": True,
                "face_count": face_count,
                "lighting_status": lighting_status,
                "mean_luminance": luminance,
                "contrast": contrast,
                "eye_contact_in_frame": None,
                "observable_expression": None,
                "analysis_engine": "mediapipe_face_landmarker",
            }

        if lighting_status != "adequate":
            return {
                "frame_status": lighting_status,
                "face_detected": True,
                "face_count": 1,
                "lighting_status": lighting_status,
                "mean_luminance": luminance,
                "contrast": contrast,
                "eye_contact_in_frame": None,
                "observable_expression": None,
                "analysis_engine": "mediapipe_face_landmarker",
            }

        blendshapes = {}
        if detection.face_blendshapes and len(detection.face_blendshapes) > 0:
            blendshapes = {
                cat.category_name: float(cat.score) for cat in detection.face_blendshapes[0]
            }

        yaw, pitch = (0.0, 0.0)
        if (
            detection.facial_transformation_matrixes
            and len(detection.facial_transformation_matrixes) > 0
        ):
            yaw, pitch = _extract_head_pose_angles(detection.facial_transformation_matrixes[0])

        eye_contact, expression = _estimate_eye_contact_and_expression(blendshapes, yaw, pitch)
        return {
            "frame_status": "valid",
            "face_detected": True,
            "face_count": 1,
            "lighting_status": lighting_status,
            "mean_luminance": luminance,
            "contrast": contrast,
            "head_yaw_deg": round(yaw, 1),
            "head_pitch_deg": round(pitch, 1),
            "eye_contact_in_frame": eye_contact,
            "observable_expression": expression,
            "analysis_engine": "mediapipe_face_landmarker",
        }

    # OpenCV Haar Cascade degraded fallback if FaceLandmarker asset unavailable
    haar = _get_haar_cascade()
    faces = []
    if haar is not None:
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
        faces = haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))

    face_count = int(len(faces))
    frame_status = (
        "multiple_faces"
        if face_count > 1
        else ("face_not_detected" if face_count == 0 else "valid_basic_detection")
    )
    if lighting_status != "adequate" and face_count <= 1:
        frame_status = lighting_status

    return {
        "frame_status": frame_status,
        "face_detected": face_count >= 1,
        "face_count": face_count,
        "lighting_status": lighting_status,
        "mean_luminance": luminance,
        "contrast": contrast,
        "eye_contact_in_frame": None,
        "observable_expression": None,
        "analysis_engine": "opencv_haar_fallback",
    }


async def analyze_video_frame(
    image_bytes: bytes,
    *,
    model_path: str | None = None,
    max_size_mb: int = 2,
) -> dict[str, Any]:
    """Run vision analysis off the FastAPI async event loop with bounded concurrency."""
    def _locked_analyze() -> dict[str, Any]:
        with _VISION_PROCESS_LOCK:
            return analyze_video_frame_sync(
                image_bytes,
                model_path=model_path,
                max_size_mb=max_size_mb,
            )

    return await asyncio.to_thread(_locked_analyze)


def aggregate_session_vision_metrics(
    existing_vision_metrics: dict[str, Any] | None,
    frame_result: dict[str, Any],
) -> dict[str, Any]:
    """Incrementally aggregate frame-level observations into session vision_metrics."""
    base = dict(existing_vision_metrics or {})

    total_frames = int(base.get("total_frames", 0)) + 1
    valid_frames = int(base.get("valid_observation_frames", 0))
    face_detected_frames = int(base.get("face_detected_frames", 0))
    face_not_detected_frames = int(base.get("face_not_detected_frames", 0))
    poor_lighting_frames = int(base.get("poor_lighting_frames", 0))
    multiple_face_frames = int(base.get("multiple_face_frames", 0))
    obstructed_frames = int(base.get("obstructed_frames", 0))
    eye_contact_evaluated_frames = int(base.get("eye_contact_evaluated_frames", 0))
    eye_contact_frames = int(base.get("eye_contact_frames", 0))
    expression_counts = dict(base.get("expression_counts") or {})

    if frame_result.get("face_detected"):
        face_detected_frames += 1
    else:
        face_not_detected_frames += 1

    if frame_result.get("face_count", 0) > 1:
        multiple_face_frames += 1

    lighting = frame_result.get("lighting_status", "adequate")
    if lighting == "camera_obstructed":
        obstructed_frames += 1
    elif lighting != "adequate":
        poor_lighting_frames += 1

    if frame_result.get("frame_status") == "valid":
        valid_frames += 1

    eye_contact_val = frame_result.get("eye_contact_in_frame")
    if eye_contact_val is not None:
        eye_contact_evaluated_frames += 1
        if eye_contact_val:
            eye_contact_frames += 1

    expr = frame_result.get("observable_expression")
    if expr:
        expression_counts[expr] = expression_counts.get(expr, 0) + 1

    face_visibility_pct = round((face_detected_frames / total_frames) * 100, 1)

    has_sufficient = (
        valid_frames >= MIN_VALID_OBSERVATION_FRAMES
        and eye_contact_evaluated_frames >= MIN_VALID_OBSERVATION_FRAMES
    )

    if has_sufficient:
        eye_contact_pct: float | None = round(
            (eye_contact_frames / eye_contact_evaluated_frames) * 100, 1
        )
        engaged_expr_count = sum(
            expression_counts.get(k, 0)
            for k in ("attentive_neutral", "smiling_engaged", "speaking_active")
        )
        total_expr_count = max(sum(expression_counts.values()), 1)
        engaged_ratio = engaged_expr_count / total_expr_count
        clean_framing_ratio = max(
            0.0,
            1.0 - ((multiple_face_frames + obstructed_frames) / max(total_frames, 1)),
        )
        facial_engagement_score: int | None = max(
            0,
            min(
                100,
                round(
                    (
                        engaged_ratio * 0.65
                        + (face_visibility_pct / 100.0) * 0.25
                        + clean_framing_ratio * 0.10
                    )
                    * 100
                ),
            ),
        )
        status = "completed"
    else:
        eye_contact_pct = None
        facial_engagement_score = None
        status = "insufficient_observations"

    dominant_expression = (
        max(expression_counts.items(), key=lambda kv: kv[1])[0] if expression_counts else None
    )

    return {
        "status": status,
        "analysis_engine": frame_result.get("analysis_engine", "mediapipe_face_landmarker"),
        "total_frames": total_frames,
        "valid_observation_frames": valid_frames,
        "minimum_required_frames": MIN_VALID_OBSERVATION_FRAMES,
        "face_detected_frames": face_detected_frames,
        "face_not_detected_frames": face_not_detected_frames,
        "poor_lighting_frames": poor_lighting_frames,
        "multiple_face_frames": multiple_face_frames,
        "obstructed_frames": obstructed_frames,
        "face_visibility_percentage": face_visibility_pct,
        "eye_contact_evaluated_frames": eye_contact_evaluated_frames,
        "eye_contact_frames": eye_contact_frames,
        "eye_contact_percentage": eye_contact_pct,
        "facial_engagement_score": facial_engagement_score,
        "expression_counts": expression_counts,
        "dominant_observable_expression": dominant_expression,
        "last_frame_status": frame_result.get("frame_status"),
        "last_lighting_status": lighting,
        "observation_note": OBSERVATION_DISCLAIMER,
        "updated_at": utcnow().isoformat(),
    }
