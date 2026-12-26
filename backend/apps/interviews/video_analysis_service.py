import logging
from pathlib import Path
import tempfile
import urllib.request

from django.conf import settings


logger = logging.getLogger(__name__)
_FACE_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)

# MediaPipe 478-point FaceLandmarker indices
_LEFT_EYE_OUTER = 33
_LEFT_EYE_INNER = 133
_LEFT_EYE_TOP = 159
_LEFT_EYE_BOTTOM = 145
_LEFT_IRIS_CENTER = 468

_RIGHT_EYE_INNER = 362
_RIGHT_EYE_OUTER = 263
_RIGHT_EYE_TOP = 386
_RIGHT_EYE_BOTTOM = 374
_RIGHT_IRIS_CENTER = 473


def _get_face_landmarker_model_path():
    configured = getattr(settings, "MEDIAPIPE_FACE_LANDMARKER_PATH", "")
    if configured:
        path = Path(configured)
        if path.exists():
            return path
    cache_dir = Path.home() / ".cache" / "smarthire"
    cache_dir.mkdir(parents=True, exist_ok=True)
    model_path = cache_dir / "face_landmarker.task"
    if not model_path.exists():
        urllib.request.urlretrieve(_FACE_LANDMARKER_URL, model_path)
    return model_path


def _create_face_landmarker():
    try:
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
    except ImportError as exc:
        raise RuntimeError(
            "MediaPipe is not installed. Install mediapipe and opencv-python-headless."
        ) from exc

    model_path = _get_face_landmarker_model_path()
    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        output_face_blendshapes=True,
        num_faces=2,
    )
    return vision.FaceLandmarker.create_from_options(options)


def _normalize_eye_iris(landmarks, outer_idx, inner_idx, top_idx, bottom_idx, iris_idx):
    outer = landmarks[outer_idx]
    inner = landmarks[inner_idx]
    top = landmarks[top_idx]
    bottom = landmarks[bottom_idx]
    iris = landmarks[iris_idx]
    width = abs(inner.x - outer.x)
    height = abs(bottom.y - top.y)
    if width < 1e-4 or height < 1e-4:
        return None
    h_ratio = (iris.x - min(outer.x, inner.x)) / width
    v_ratio = (iris.y - min(top.y, bottom.y)) / height
    if not (-0.2 <= h_ratio <= 1.2 and -0.2 <= v_ratio <= 1.2):
        return None
    return h_ratio, v_ratio


def _classify_eye_gaze(landmarks):
    """Classify gaze direction ('center', 'left', 'right', 'up', 'down', or 'invalid') from 478-point iris landmarks."""
    if len(landmarks) <= _RIGHT_IRIS_CENTER:
        return "invalid"

    left = _normalize_eye_iris(
        landmarks,
        _LEFT_EYE_OUTER,
        _LEFT_EYE_INNER,
        _LEFT_EYE_TOP,
        _LEFT_EYE_BOTTOM,
        _LEFT_IRIS_CENTER,
    )
    right = _normalize_eye_iris(
        landmarks,
        _RIGHT_EYE_INNER,
        _RIGHT_EYE_OUTER,
        _RIGHT_EYE_TOP,
        _RIGHT_EYE_BOTTOM,
        _RIGHT_IRIS_CENTER,
    )
    if left is None or right is None:
        return "invalid"

    left_h, left_v = left
    right_h, right_v = right
    h_avg = (left_h + right_h) / 2.0
    v_avg = (left_v + right_v) / 2.0

    if (
        0.30 <= left_h <= 0.70
        and 0.30 <= right_h <= 0.70
        and 0.22 <= left_v <= 0.78
        and 0.22 <= right_v <= 0.78
    ):
        return "center"
    if h_avg < 0.30:
        return "left"
    if h_avg > 0.70:
        return "right"
    if v_avg < 0.22:
        return "up"
    if v_avg > 0.78:
        return "down"
    return "off_center"


def _iris_gaze_centered(landmarks):
    """Return True when both iris centers fall within the central eye region."""
    return _classify_eye_gaze(landmarks) == "center"


def _classify_blendshapes(blendshapes):
    """Map MediaPipe 52 ARKit blendshapes to coarse facial expression categories."""
    scores = {item.category_name: item.score for item in blendshapes}
    smile = (scores.get("mouthSmileLeft", 0.0) + scores.get("mouthSmileRight", 0.0)) / 2
    brow_down = (scores.get("browDownLeft", 0.0) + scores.get("browDownRight", 0.0)) / 2
    brow_up = scores.get("browInnerUp", 0.0)
    eye_wide = (scores.get("eyeWideLeft", 0.0) + scores.get("eyeWideRight", 0.0)) / 2
    frown = (scores.get("mouthFrownLeft", 0.0) + scores.get("mouthFrownRight", 0.0)) / 2

    if smile >= 0.35:
        return "positive_smile"
    if frown >= 0.25:
        return "tense_or_concerned"
    if brow_up >= 0.35 or eye_wide >= 0.35:
        return "surprised_or_alert"
    if brow_down >= 0.30:
        return "focused"
    return "neutral"


def analyze_interview_video(interview, *, ai_consent=False, max_samples=20):
    from .assessment_service import recompute_assessment
    from .models import BehavioralMetrics

    if not interview.recording:
        raise ValueError("No interview recording is available for video analysis.")
    if not interview.recording.storage.exists(interview.recording.name):
        raise ValueError("The interview recording file could not be found in storage.")

    try:
        import cv2
        import mediapipe as mp
    except ImportError as exc:
        raise RuntimeError(
            "OpenCV and MediaPipe are required for local video analysis."
        ) from exc

    with tempfile.NamedTemporaryFile(
        suffix=Path(interview.recording.name).suffix,
        delete=False,
    ) as temporary:
        with interview.recording.open("rb") as recording_file:
            for chunk in recording_file.chunks():
                temporary.write(chunk)
        temporary_path = temporary.name

    samples = 0
    face_samples = 0
    multiple_face_samples = 0
    poor_lighting_samples = 0
    valid_gaze_samples = 0
    gaze_centered_samples = 0
    gaze_direction_counts = {
        "center": 0,
        "left": 0,
        "right": 0,
        "up": 0,
        "down": 0,
        "off_center": 0,
    }
    seen_frame_indices = set()
    sampled_timestamps_seconds = []
    expression_counts = {
        "neutral": 0,
        "positive_smile": 0,
        "focused": 0,
        "surprised_or_alert": 0,
        "tense_or_concerned": 0,
    }

    landmarker = _create_face_landmarker()
    try:
        cap = cv2.VideoCapture(temporary_path)
        if not cap.isOpened():
            raise RuntimeError("Could not open the interview video recording.")
        try:
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            step = max(1, total_frames // max_samples) if total_frames > 0 else 15
            frame_idx = 0
            while samples < max_samples:
                ok, frame = cap.read()
                if not ok or frame is None or getattr(frame, "size", 0) == 0:
                    break
                if frame_idx % step == 0 and frame_idx not in seen_frame_indices:
                    seen_frame_indices.add(frame_idx)
                    samples += 1
                    pos_msec = cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0
                    sampled_timestamps_seconds.append(round(float(pos_msec) / 1000.0, 2))
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    mean_brightness = float(gray.mean())
                    if mean_brightness < 55.0:
                        poor_lighting_samples += 1
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    result = landmarker.detect(mp_image)
                    landmarks_list = getattr(result, "face_landmarks", None) or []
                    num_faces = len(landmarks_list)
                    if num_faces == 1:
                        face_samples += 1
                        gaze_dir = _classify_eye_gaze(landmarks_list[0])
                        if gaze_dir != "invalid":
                            valid_gaze_samples += 1
                            gaze_direction_counts[gaze_dir] = (
                                gaze_direction_counts.get(gaze_dir, 0) + 1
                            )
                            if gaze_dir == "center":
                                gaze_centered_samples += 1
                        if getattr(result, "face_blendshapes", None):
                            label = _classify_blendshapes(result.face_blendshapes[0])
                            expression_counts[label] += 1
                    elif num_faces > 1:
                        multiple_face_samples += 1
                frame_idx += 1
        finally:
            cap.release()
    finally:
        landmarker.close()
        Path(temporary_path).unlink(missing_ok=True)

    if samples == 0:
        raise RuntimeError("No video frames could be decoded from the recording.")

    face_visible_pct = round((face_samples / samples) * 100, 2)
    eye_gaze_supported = valid_gaze_samples > 0
    eye_contact_pct = (
        round((gaze_centered_samples / valid_gaze_samples) * 100, 2)
        if eye_gaze_supported
        else None
    )
    attention_pct = round(max(0.0, ((face_samples - multiple_face_samples) / samples) * 100), 2)
    tracking_status = (
        "AVAILABLE"
        if face_samples > 0 and eye_gaze_supported
        else "PARTIAL"
        if face_samples > 0
        else "UNAVAILABLE"
    )
    gaze_direction_summary = (
        {
            k: round((v / valid_gaze_samples) * 100, 1)
            for k, v in gaze_direction_counts.items()
            if v > 0
        }
        if valid_gaze_samples > 0
        else {}
    )

    emotion_summary = {}
    dominant_expression = "unavailable"
    if face_samples > 0:
        emotion_summary = {
            key: round((count / face_samples) * 100, 1)
            for key, count in expression_counts.items()
            if count > 0
        }
        dominant_expression = max(expression_counts, key=expression_counts.get)

    existing_metrics = BehavioralMetrics.objects.filter(interview=interview).first()
    existing_obs = (existing_metrics.observations or {}) if existing_metrics else {}
    live_tracking = existing_obs.get("live_tracking")

    post_interview_summary = {
        "eye_gaze_supported": eye_gaze_supported,
        "eye_contact_percentage": eye_contact_pct,
        "face_visible_percentage": face_visible_pct,
        "attention_percentage": attention_pct,
        "sampled_frames": samples,
        "valid_gaze_samples": valid_gaze_samples,
        "gaze_direction_summary": gaze_direction_summary,
        "dominant_expression": dominant_expression,
        "emotion_summary": emotion_summary,
        "tracking_status": tracking_status,
    }

    live_vs_post_comparison = None
    if isinstance(live_tracking, dict):
        live_gaze = live_tracking.get("looking_at_screen_percentage")
        live_face = live_tracking.get("face_detection_rate")
        live_vs_post_comparison = {
            "live_screen_gaze_pct": live_gaze,
            "post_screen_gaze_pct": eye_contact_pct,
            "gaze_difference_pct": (
                round(abs(float(live_gaze) - float(eye_contact_pct)), 2)
                if live_gaze is not None and eye_contact_pct is not None
                else None
            ),
            "live_face_visible_pct": live_face,
            "post_face_visible_pct": face_visible_pct,
        }

    observations = {
        "camera_tracking": True,
        "sampled_frames": samples,
        "valid_gaze_samples": valid_gaze_samples,
        "sampled_timestamps_seconds": sampled_timestamps_seconds,
        "gaze_method": "mediapipe_iris_landmarks",
        "eye_gaze_supported": eye_gaze_supported,
        "gaze_direction_summary": gaze_direction_summary,
        "low_lighting_warning": poor_lighting_samples > 0,
        "emotion_method": "mediapipe_face_blendshapes",
        "emotion_recognition_supported": face_samples > 0,
        "dominant_expression": dominant_expression,
        "emotion_summary": emotion_summary,
        "post_interview": post_interview_summary,
        "disclaimer": (
            "Eye-gaze and facial expression signals are computed locally from MediaPipe "
            "iris landmarks and ARKit blendshapes as practice indicators only; glasses glare, "
            "low lighting, or head angles can reduce accuracy."
        ),
    }
    if live_tracking is not None:
        observations["live_tracking"] = live_tracking
    if live_vs_post_comparison is not None:
        observations["live_vs_post_comparison"] = live_vs_post_comparison

    metrics, _ = BehavioralMetrics.objects.update_or_create(
        interview=interview,
        defaults={
            "face_visible_percentage": face_visible_pct,
            "eye_contact_percentage": eye_contact_pct,
            "facial_engagement_percentage": face_visible_pct,
            "attention_percentage": attention_pct,
            "face_detected_samples": face_samples,
            "multiple_face_samples": multiple_face_samples,
            "poor_lighting_samples": poor_lighting_samples,
            "tracking_status": tracking_status,
            "observations": observations,
        },
    )
    recompute_assessment(interview, ai_consent=ai_consent)
    return metrics


from celery import shared_task
from django.db import transaction


@shared_task(bind=True, max_retries=1, default_retry_delay=15, reject_on_worker_lost=True)
def run_video_analysis_task(
    self,
    interview_id: int,
    ai_consent: bool = False,
    max_samples: int = 20,
):
    from .models import Interview, TaskStatus

    logger.info("Starting MediaPipe video analysis task %s for interview %s", self.request.id, interview_id)
    task_record = TaskStatus.objects.filter(task_id=self.request.id).first()
    if task_record:
        task_record.status = TaskStatus.State.PROCESSING
        task_record.save(update_fields=["status", "updated_at"])

    try:
        interview = Interview.objects.get(pk=interview_id)
        metrics = analyze_interview_video(
            interview,
            ai_consent=ai_consent,
            max_samples=max_samples,
        )
        with transaction.atomic():
            if task_record:
                task_record.status = TaskStatus.State.COMPLETED
                task_record.error_message = ""
                task_record.save(update_fields=["status", "error_message", "updated_at"])
        logger.info(
            "Finished MediaPipe video analysis task %s for interview %s (tracking_status=%s)",
            self.request.id,
            interview_id,
            metrics.tracking_status,
        )
        return {
            "behavioral_metrics_id": metrics.pk,
            "tracking_status": metrics.tracking_status,
        }
    except Exception as exc:
        logger.exception("MediaPipe video analysis task %s failed for interview %s", self.request.id, interview_id)
        will_retry = self.request.retries < self.max_retries and not isinstance(exc, (ValueError,))
        if task_record:
            task_record.status = (
                TaskStatus.State.PENDING if will_retry else TaskStatus.State.FAILED
            )
            task_record.error_message = str(exc)[:1000]
            task_record.save(update_fields=["status", "error_message", "updated_at"])
        if will_retry:
            raise self.retry(exc=exc)
        raise
