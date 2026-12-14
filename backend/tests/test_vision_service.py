"""Unit tests for Stage 3: vision service, MediaPipe compatibility, eye contact, and quality."""

from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.candidate import vision_service
from app.candidate.vision_service import (
    MIN_VALID_OBSERVATION_FRAMES,
    _estimate_eye_contact_and_expression,
    _extract_head_pose_angles,
    aggregate_session_vision_metrics,
    analyze_video_frame,
    analyze_video_frame_sync,
)


def _encode_jpeg(bgr_image: np.ndarray) -> bytes:
    ok, encoded = cv2.imencode(".jpg", bgr_image)
    assert ok
    return encoded.tobytes()


def test_mediapipe_face_landmarker_loads_on_host():
    detector = vision_service._get_face_landmarker()
    assert detector is not None


async def test_vision_rejects_empty_oversized_and_invalid_bytes():
    with pytest.raises(ValueError, match="empty"):
        await analyze_video_frame(b"")

    with pytest.raises(ValueError, match="exceeds"):
        await analyze_video_frame(b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024), max_size_mb=1)

    with pytest.raises(ValueError, match="Invalid or corrupted image"):
        await analyze_video_frame(b"not-a-valid-jpeg-image")


async def test_vision_detects_camera_obstruction_and_dark_frames():
    # Solid uniform frame -> camera_obstructed
    solid = np.full((120, 160, 3), 20, dtype=np.uint8)
    obstructed = await analyze_video_frame(_encode_jpeg(solid))
    assert obstructed["frame_status"] == "camera_obstructed"
    assert obstructed["lighting_status"] == "camera_obstructed"
    assert obstructed["eye_contact_in_frame"] is None

    # Dark noisy frame (std >= 6, mean < 35) -> poor_lighting_dark
    rng = np.random.default_rng(42)
    dark_noisy = rng.integers(5, 35, size=(120, 160, 3), dtype=np.uint8)
    dark_res = analyze_video_frame_sync(_encode_jpeg(dark_noisy))
    assert dark_res["lighting_status"] == "poor_lighting_dark"
    assert dark_res["eye_contact_in_frame"] is None


async def test_vision_detects_no_face_on_blank_textured_frame():
    # Textured room background with zero faces
    rng = np.random.default_rng(7)
    bg = rng.integers(80, 180, size=(240, 320, 3), dtype=np.uint8)
    res = await analyze_video_frame(_encode_jpeg(bg))
    assert res["face_detected"] is False
    assert res["face_count"] == 0
    assert res["frame_status"] == "face_not_detected"
    assert res["eye_contact_in_frame"] is None
    assert res["observable_expression"] is None


def test_eye_contact_and_observable_expression_rules():
    # Centered neutral gaze within natural head movement tolerance
    ec, expr = _estimate_eye_contact_and_expression(
        {"eyeLookInLeft": 0.1, "eyeLookOutRight": 0.12, "mouthSmileLeft": 0.05},
        head_yaw_deg=12.0,
        head_pitch_deg=-8.0,
    )
    assert ec is True
    assert expr == "attentive_neutral"

    # Smiling engaged
    ec_smile, expr_smile = _estimate_eye_contact_and_expression(
        {"mouthSmileLeft": 0.45, "mouthSmileRight": 0.42},
        head_yaw_deg=3.0,
        head_pitch_deg=0.0,
    )
    assert ec_smile is True
    assert expr_smile == "smiling_engaged"

    # Looking away
    ec_away, expr_away = _estimate_eye_contact_and_expression(
        {"eyeLookOutLeft": 0.72},
        head_yaw_deg=5.0,
        head_pitch_deg=0.0,
    )
    assert ec_away is False
    assert expr_away == "looking_away_or_distracted"

    # Large head turn beyond tolerance
    ec_turn, expr_turn = _estimate_eye_contact_and_expression(
        {},
        head_yaw_deg=34.0,
        head_pitch_deg=0.0,
    )
    assert ec_turn is False
    assert expr_turn == "looking_away_or_distracted"


def test_extract_head_pose_identity_matrix():
    yaw, pitch = _extract_head_pose_angles(np.eye(4))
    assert abs(yaw) < 1e-6
    assert abs(pitch) < 1e-6


def test_vision_multiple_faces_and_aggregation(monkeypatch):
    class FakeDetector:
        def __init__(self, mode="single"):
            self.mode = mode

        def detect(self, mp_image):
            if self.mode == "multi":
                return SimpleNamespace(
                    face_landmarks=[["lm1"], ["lm2"]],
                    face_blendshapes=[],
                    facial_transformation_matrixes=[],
                )
            cats = [
                SimpleNamespace(category_name="mouthSmileLeft", score=0.4),
                SimpleNamespace(category_name="mouthSmileRight", score=0.45),
            ]
            return SimpleNamespace(
                face_landmarks=[["lm1"]],
                face_blendshapes=[cats],
                facial_transformation_matrixes=[np.eye(4)],
            )

    rng = np.random.default_rng(1)
    frame_bytes = _encode_jpeg(rng.integers(90, 170, size=(120, 160, 3), dtype=np.uint8))

    monkeypatch.setattr(
        vision_service, "_get_face_landmarker", lambda _p=None: FakeDetector("multi")
    )
    multi_res = analyze_video_frame_sync(frame_bytes)
    assert multi_res["frame_status"] == "multiple_faces"
    assert multi_res["face_count"] == 2
    assert multi_res["eye_contact_in_frame"] is None

    monkeypatch.setattr(
        vision_service, "_get_face_landmarker", lambda _p=None: FakeDetector("single")
    )
    agg = None
    for _i in range(MIN_VALID_OBSERVATION_FRAMES - 1):
        r = analyze_video_frame_sync(frame_bytes)
        agg = aggregate_session_vision_metrics(agg, r)
    # Insufficient valid frames (< 3) must remain unavailable (None), not zero
    assert agg is not None
    assert agg["status"] == "insufficient_observations"
    assert agg["eye_contact_percentage"] is None
    assert agg["facial_engagement_score"] is None

    # 3rd valid frame unlocks metrics
    r3 = analyze_video_frame_sync(frame_bytes)
    agg = aggregate_session_vision_metrics(agg, r3)
    assert agg["status"] == "completed"
    assert agg["eye_contact_percentage"] == 100.0
    assert agg["facial_engagement_score"] is not None
    assert agg["dominant_observable_expression"] == "smiling_engaged"
    assert "do not infer internal emotions" in agg["observation_note"]
