
from pathlib import Path
import math

import cv2
import mediapipe as mp


# MediaPipe model location:
# backend/app/assets/face_landmarker.task
MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "assets"
    / "face_landmarker.task"
)

BaseOptions = mp.tasks.BaseOptions
FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode


def _average(values):
    """Return average of numeric values, or None when unavailable."""
    return round(sum(values) / len(values), 4) if values else None


def _get_face_center(landmarks):
    """Calculate normalized face center from facial landmarks."""
    x_values = [point.x for point in landmarks]
    y_values = [point.y for point in landmarks]

    return (
        (min(x_values) + max(x_values)) / 2,
        (min(y_values) + max(y_values)) / 2,
    )


def _get_eye_gaze_proxy(landmarks):
    """
    Estimate iris position relative to eye corners.

    This is an approximate visual indicator, NOT reliable eye-contact
    or psychological attention detection.
    """

    # Left eye corners and iris center.
    left_outer = landmarks[33]
    left_inner = landmarks[133]
    left_iris = landmarks[468]

    # Right eye corners and iris center.
    right_inner = landmarks[362]
    right_outer = landmarks[263]
    right_iris = landmarks[473]

    def horizontal_ratio(outer, inner, iris):
        width = inner.x - outer.x

        if abs(width) < 0.0001:
            return None

        return round((iris.x - outer.x) / width, 4)

    left_ratio = horizontal_ratio(
        left_outer, left_inner, left_iris
    )

    right_ratio = horizontal_ratio(
        right_inner, right_outer, right_iris
    )

    available = [
        value for value in [left_ratio, right_ratio]
        if value is not None
    ]

    return {
        "left_eye_iris_position": left_ratio,
        "right_eye_iris_position": right_ratio,
        "average_iris_position": _average(available),
    }


def _get_blendshape_indicators(blendshapes):
    """
    Extract observable facial movement indicators from MediaPipe
    blendshape scores. These are not emotion or confidence diagnoses.
    """

    scores = {
        category.category_name: category.score
        for category in blendshapes
    }

    def get_score(name):
        return round(float(scores.get(name, 0.0)), 4)

    return {
        "left_eye_blink": get_score("eyeBlinkLeft"),
        "right_eye_blink": get_score("eyeBlinkRight"),
        "jaw_open": get_score("jawOpen"),
        "mouth_smile_left": get_score("mouthSmileLeft"),
        "mouth_smile_right": get_score("mouthSmileRight"),
        "brow_inner_up": get_score("browInnerUp"),
        "brow_down_left": get_score("browDownLeft"),
        "brow_down_right": get_score("browDownRight"),
    }


def analyze_interview_video(
    video_path: str,
    sample_interval_seconds: float = 2.0
) -> dict:
    """
    Analyze an interview video using MediaPipe Face Landmarker.

    Preserves existing video-analysis response fields and adds:
    - approximate iris position indicators
    - facial blendshape indicators
    - explicit measurement limitations
    """

    video_file = Path(video_path)

    if not video_file.exists():
        raise FileNotFoundError(
            f"Interview video not found: {video_file}"
        )

    if not video_file.is_file():
        raise ValueError("Provided video path is not a file.")

    if sample_interval_seconds <= 0:
        raise ValueError(
            "sample_interval_seconds must be greater than zero."
        )

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"MediaPipe model not found: {MODEL_PATH}"
        )

    cap = cv2.VideoCapture(str(video_file))

    if not cap.isOpened():
        raise ValueError("Unable to open interview video.")

    total_decoded_frames = 0
    sampled_frames = 0
    detected_frames = 0

    face_positions = []
    left_iris_positions = []
    right_iris_positions = []

    blendshape_samples = []

    video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if video_width <= 0 or video_height <= 0:
        cap.release()
        raise ValueError("Invalid video dimensions.")

    last_sample_time = -sample_interval_seconds
    last_video_timestamp_ms = -1
    last_timestamp_seconds = 0.0

    options = FaceLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=str(MODEL_PATH)
        ),
        running_mode=RunningMode.VIDEO,
        num_faces=1,
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=False,
    )

    try:
        with FaceLandmarker.create_from_options(options) as landmarker:

            while True:
                success, frame = cap.read()

                if not success:
                    break

                total_decoded_frames += 1

                # Use the video's timestamp where available.
                timestamp_seconds = (
                    cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                )

                if (
                    not math.isfinite(timestamp_seconds)
                    or timestamp_seconds < 0
                ):
                    continue

                last_timestamp_seconds = max(
                    last_timestamp_seconds,
                    timestamp_seconds
                )

                if (
                    timestamp_seconds - last_sample_time
                    < sample_interval_seconds
                    and sampled_frames > 0
                ):
                    continue

                last_sample_time = timestamp_seconds

                timestamp_ms = int(timestamp_seconds * 1000)

                # MediaPipe VIDEO mode requires increasing timestamps.
                if timestamp_ms <= last_video_timestamp_ms:
                    timestamp_ms = last_video_timestamp_ms + 1

                last_video_timestamp_ms = timestamp_ms

                sampled_frames += 1

                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                result = landmarker.detect_for_video(
                    mp_image,
                    timestamp_ms
                )

                if not result.face_landmarks:
                    continue

                detected_frames += 1

                landmarks = result.face_landmarks[0]

                # Face position and movement.
                face_positions.append(
                    _get_face_center(landmarks)
                )

                # Approximate iris positions.
                gaze = _get_eye_gaze_proxy(landmarks)

                if gaze["left_eye_iris_position"] is not None:
                    left_iris_positions.append(
                        gaze["left_eye_iris_position"]
                    )

                if gaze["right_eye_iris_position"] is not None:
                    right_iris_positions.append(
                        gaze["right_eye_iris_position"]
                    )

                # Observable facial movement indicators.
                if result.face_blendshapes:
                    blendshape_samples.append(
                        _get_blendshape_indicators(
                            result.face_blendshapes[0]
                        )
                    )

    except Exception as exc:
        raise RuntimeError(
            f"Video analysis failed: {exc}"
        ) from exc

    finally:
        cap.release()

    if sampled_frames == 0:
        raise ValueError(
            "No video frames could be sampled."
        )

    # Face visibility.
    face_visibility_percentage = round(
        (detected_frames / sampled_frames) * 100,
        2
    )

    # Average movement between consecutive face centers.
    movements = []

    for index in range(1, len(face_positions)):
        previous = face_positions[index - 1]
        current = face_positions[index]

        movement = math.sqrt(
            (current[0] - previous[0]) ** 2
            + (current[1] - previous[1]) ** 2
        )

        movements.append(movement)

    average_face_position_movement = _average(movements)

    # Preserve the existing stability indicator.
    if average_face_position_movement is not None:
        face_position_stability_score = round(
            max(
                0,
                min(
                    100,
                    100 - average_face_position_movement * 200
                )
            ),
            2
        )
    else:
        face_position_stability_score = None

    # Average blendshape indicators across detected samples.
    facial_indicators = {}

    if blendshape_samples:
        for key in blendshape_samples[0]:
            facial_indicators[key] = _average(
                [sample[key] for sample in blendshape_samples]
            )

    duration_seconds = round(last_timestamp_seconds, 2)

    # New visual indicator summary.
    visual_indicators = {
        "eye_gaze_proxy": {
            "left_eye_average_iris_position": _average(
                left_iris_positions
            ),
            "right_eye_average_iris_position": _average(
                right_iris_positions
            ),
            "interpretation": (
                "Approximate iris position relative to eye corners. "
                "Not a calibrated eye-contact measurement."
            ),
        },
        "facial_blendshape_indicators": facial_indicators,
        "facial_samples_analyzed": len(blendshape_samples),
    }

    return {
        "status": "success",

        # Existing response fields.
        "duration_seconds": duration_seconds,
        "video_width": video_width,
        "video_height": video_height,
        "sample_interval_seconds": sample_interval_seconds,
        "total_decoded_frames": total_decoded_frames,
        "sampled_frames": sampled_frames,
        "detected_frames": detected_frames,
        "face_visibility_percentage": face_visibility_percentage,
        "average_face_position_movement": (
            average_face_position_movement
        ),
        "face_position_stability_score": (
            face_position_stability_score
        ),

        # Keep existing field for frontend compatibility.
        "visual_engagement_indicator": None,

        # New MediaPipe results.
        "visual_indicators": visual_indicators,

        "limitations": [
            "Face visibility does not establish attention.",
            "Iris position is an approximate gaze proxy, "
            "not reliable eye-contact detection.",
            "Facial blendshapes describe observable facial movements, "
            "not psychological emotions or confidence.",
            "Face-position stability measures approximate movement, "
            "not attention or confidence.",
            "Lighting, camera angle, glasses and video quality "
            "can affect landmark detection.",
            "Confidence cannot be reliably determined from "
            "visual indicators alone."
        ],
    }
