import base64
import logging
import math

logger = logging.getLogger(__name__)


def analyze_webcam_frame(image_bytes):
    """
    Analyzes a single webcam JPEG/PNG image frame using OpenCV Haar cascades.
    Detects face presence, eye-contact center alignment, eye visibility, and smile engagement.
    Returns dict: { face_detected, eye_contact, attention, engagement, emotion, confidence }
    """
    try:
        import cv2
        import numpy as np
    except ImportError as e:
        logger.warning(f"OpenCV not available for frame inspection: {e}")
        return {
            "face_detected": False,
            "eye_contact": False,
            "attention": 0.0,
            "engagement": 0.0,
            "emotion": "Neutral",
            "confidence": 50.0,
            "backend_cv": False,
        }

    if not image_bytes:
        return {
            "face_detected": False,
            "eye_contact": False,
            "attention": 0.0,
            "engagement": 0.0,
            "emotion": "Away",
            "confidence": 0.0,
            "backend_cv": True,
        }

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        return {
            "face_detected": False,
            "eye_contact": False,
            "attention": 0.0,
            "engagement": 0.0,
            "emotion": "Away",
            "confidence": 0.0,
            "backend_cv": True,
        }

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]

    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    smile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_smile.xml")

    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(50, 50))
    if len(faces) == 0:
        return {
            "face_detected": False,
            "eye_contact": False,
            "attention": 10.0,
            "engagement": 15.0,
            "emotion": "No Face Detected",
            "confidence": 20.0,
            "backend_cv": True,
        }

    # Take largest primary face
    fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
    face_cx = fx + fw / 2.0
    face_cy = fy + fh / 2.0

    # Center offset (0 = dead center, 1 = edge)
    dx = abs(face_cx - w / 2.0) / max(w / 2.0, 1.0)
    dy = abs(face_cy - h / 2.0) / max(h / 2.0, 1.0)
    center_dist = math.sqrt(dx * dx + dy * dy)

    roi_gray = gray[fy : fy + fh, fx : fx + fw]
    eyes = eye_cascade.detectMultiScale(roi_gray, scaleFactor=1.1, minNeighbors=6, minSize=(18, 18))
    smiles = smile_cascade.detectMultiScale(roi_gray[fh // 2 :, :], scaleFactor=1.6, minNeighbors=18, minSize=(25, 20))

    eyes_visible = len(eyes) >= 2
    centered = center_dist < 0.35
    eye_contact = bool(centered and (eyes_visible or len(eyes) >= 1))

    attention = round(max(30.0, min(100.0, 100.0 - center_dist * 65.0)), 1)
    smiling = len(smiles) > 0

    if smiling and eye_contact:
        emotion = "Happy"
        engagement = 92.0
        confidence = 90.0
    elif eye_contact:
        emotion = "Confident"
        engagement = 82.0
        confidence = 86.0
    elif centered:
        emotion = "Focused"
        engagement = 74.0
        confidence = 75.0
    else:
        emotion = "Distracted"
        engagement = 48.0
        confidence = 52.0

    return {
        "face_detected": True,
        "eye_contact": eye_contact,
        "eyes_detected": int(len(eyes)),
        "smile_detected": smiling,
        "attention": attention,
        "engagement": engagement,
        "emotion": emotion,
        "confidence": round((attention * 0.4 + engagement * 0.3 + confidence * 0.3), 1),
        "backend_cv": True,
    }


def decode_base64_frame(frame_data):
    """Decodes a data:image/...;base64, payload into raw bytes."""
    if not frame_data or not isinstance(frame_data, str):
        return b""
    if "," in frame_data:
        frame_data = frame_data.split(",", 1)[1]
    try:
        return base64.b64decode(frame_data)
    except Exception:
        return b""


def aggregate_monitoring_metrics(existing_metrics, new_samples):
    """
    Merges newly collected behavioral telemetry points (from MediaPipe FaceLandmarker and/or OpenCV)
    into existing session monitoring_metrics without overflowing storage.
    """
    existing = existing_metrics if isinstance(existing_metrics, dict) else {}
    prior_total = int(existing.get("total_frames_analyzed", 0))
    prior_face = int(existing.get("face_detected_frames", 0))
    prior_eye_sum = float(existing.get("_eye_contact_sum", 0.0))
    prior_att_sum = float(existing.get("_attention_sum", 0.0))
    prior_eng_sum = float(existing.get("_engagement_sum", 0.0))
    prior_conf_sum = float(existing.get("_confidence_sum", 0.0))
    emotion_counts = dict(existing.get("_emotion_counts", {}))
    timeline = list(existing.get("timeline", []))

    for sample in new_samples:
        if not isinstance(sample, dict):
            continue
        prior_total += 1
        face_ok = bool(sample.get("face_detected", True))
        if face_ok:
            prior_face += 1

        eye_val = 100.0 if sample.get("eye_contact") is True else (
            0.0 if sample.get("eye_contact") is False else float(sample.get("eye_contact", 75.0))
        )
        att_val = float(sample.get("attention", 80.0))
        eng_val = float(sample.get("engagement", 75.0))
        conf_val = float(sample.get("confidence", (eye_val * 0.5 + att_val * 0.3 + eng_val * 0.2)))
        emo = str(sample.get("emotion", "Neutral")).strip() or "Neutral"

        prior_eye_sum += eye_val
        prior_att_sum += att_val
        prior_eng_sum += eng_val
        prior_conf_sum += conf_val
        emotion_counts[emo] = emotion_counts.get(emo, 0) + 1

        timeline.append({
            "t": int(sample.get("t", len(timeline) * 2)),
            "eye_contact": round(eye_val, 1),
            "attention": round(att_val, 1),
            "engagement": round(eng_val, 1),
            "emotion": emo,
        })

    # Keep timeline compact (at most 60 recent/sampled points)
    if len(timeline) > 60:
        step = len(timeline) / 60.0
        timeline = [timeline[int(i * step)] for i in range(60)]

    if prior_total == 0:
        return {
            "total_frames_analyzed": 0,
            "face_detected_frames": 0,
            "face_presence_percentage": 0.0,
            "eye_contact_percentage": 0.0,
            "attention_percentage": 0.0,
            "engagement_score": 0.0,
            "confidence_index": 0.0,
            "dominant_emotion": "Neutral",
            "emotion_distribution": {},
            "timeline": [],
            "_eye_contact_sum": 0.0,
            "_attention_sum": 0.0,
            "_engagement_sum": 0.0,
            "_confidence_sum": 0.0,
            "_emotion_counts": {},
        }

    emotion_distribution = {
        k: round((v / prior_total) * 100.0, 1)
        for k, v in sorted(emotion_counts.items(), key=lambda x: -x[1])
    }
    dominant_emotion = max(emotion_counts.items(), key=lambda x: x[1])[0] if emotion_counts else "Neutral"

    return {
        "total_frames_analyzed": prior_total,
        "face_detected_frames": prior_face,
        "face_presence_percentage": round((prior_face / prior_total) * 100.0, 1),
        "eye_contact_percentage": round(prior_eye_sum / prior_total, 1),
        "attention_percentage": round(prior_att_sum / prior_total, 1),
        "engagement_score": round(prior_eng_sum / prior_total, 1),
        "confidence_index": round(prior_conf_sum / prior_total, 1),
        "dominant_emotion": dominant_emotion,
        "emotion_distribution": emotion_distribution,
        "timeline": timeline,
        "_eye_contact_sum": prior_eye_sum,
        "_attention_sum": prior_att_sum,
        "_engagement_sum": prior_eng_sum,
        "_confidence_sum": prior_conf_sum,
        "_emotion_counts": emotion_counts,
    }
