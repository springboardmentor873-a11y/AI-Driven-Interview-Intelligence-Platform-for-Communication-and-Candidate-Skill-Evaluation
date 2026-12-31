"""Consent-based observable webcam analysis using OpenCV (and MediaPipe FaceMesh when available).
Measures strictly observable gaze centering, head alignment, and facial visibility.
Never infers emotions, personality, competence, or hiring suitability."""
import logging
import os

log = logging.getLogger("smarthire.vision")
_face_mesh = None
_face_cascade = None
_eye_cascade = None
_profile_cascade = None


def vision_available() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except ImportError:
        return False


def _get_mesh():
    global _face_mesh
    if _face_mesh is None:
        import mediapipe as mp
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
            _face_mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=True,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
            )
    return _face_mesh


def _get_cascades():
    global _face_cascade, _eye_cascade, _profile_cascade
    if _face_cascade is None:
        import cv2
        base = cv2.data.haarcascades
        _face_cascade = cv2.CascadeClassifier(os.path.join(base, "haarcascade_frontalface_default.xml"))
        _eye_cascade = cv2.CascadeClassifier(os.path.join(base, "haarcascade_eye.xml"))
        _profile_cascade = cv2.CascadeClassifier(os.path.join(base, "haarcascade_profileface.xml"))
    return _face_cascade, _eye_cascade, _profile_cascade


LIMITATIONS_NOTE = (
    "Observable camera signals (face presence, head orientation, lighting, and framing) "
    "are approximate practice indicators only — never measures of emotion, personality, or suitability."
)


def analyze_frame(image_bytes: bytes) -> dict:
    """Analyze a single JPEG/PNG webcam frame for observable gaze, head alignment, and lighting."""
    if not vision_available():
        return {
            "available": False,
            "status": "unavailable",
            "face_present": False,
            "head_orientation": "unavailable",
            "confidence": 0.0,
            "eye_contact_ratio": None,
            "attention": None,
            "engagement": None,
            "limitations": LIMITATIONS_NOTE,
        }

    import cv2
    import numpy as np

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return {
            "available": True,
            "status": "invalid_image",
            "face_present": False,
            "head_orientation": "unavailable",
            "confidence": 0.0,
            "eye_contact_ratio": None,
            "attention": None,
            "engagement": None,
            "limitations": LIMITATIONS_NOTE,
        }

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    mean_luma = float(gray.mean())
    if mean_luma < 35.0:
        return {
            "available": True,
            "status": "poor_lighting",
            "face_present": False,
            "head_orientation": "unavailable",
            "confidence": 0.15,
            "lighting_luma": round(mean_luma, 1),
            "eye_contact_ratio": None,
            "attention": None,
            "engagement": None,
            "limitations": LIMITATIONS_NOTE,
        }

    head_roll_deg = None
    mesh = _get_mesh()
    if mesh is not None:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        res = mesh.process(rgb)
        if not res.multi_face_landmarks:
            return {
                "available": True,
                "status": "no_face",
                "face_present": False,
                "head_orientation": "unavailable",
                "confidence": 0.25,
                "lighting_luma": round(mean_luma, 1),
                "eye_contact_ratio": None,
                "attention": None,
                "engagement": None,
                "limitations": LIMITATIONS_NOTE,
            }

        lm = res.multi_face_landmarks[0].landmark
        lx, rx, nx = lm[234].x, lm[454].x, lm[1].x
        span = max(0.05, abs(rx - lx))
        mid_x = (lx + rx) / 2.0
        yaw_offset = abs(nx - mid_x) / (span / 2.0)
        attention = round(max(0.0, min(1.0, 1.0 - yaw_offset * 0.85)), 3)

        try:
            left_iris_x = lm[468].x
            left_ratio = (left_iris_x - lm[33].x) / max(0.01, (lm[133].x - lm[33].x))
            right_iris_x = lm[473].x
            right_ratio = (right_iris_x - lm[362].x) / max(0.01, (lm[263].x - lm[362].x))
            gaze_dev = (abs(left_ratio - 0.5) + abs(right_ratio - 0.5)) / 2.0
            eye_contact = round(max(0.0, min(1.0, 1.0 - gaze_dev * 2.2)), 3)
        except IndexError:
            eye_contact = attention

        face_centered_y = 1.0 - min(1.0, abs(lm[1].y - 0.5) * 1.4)
        framing = min(1.0, span / 0.22)
        engagement = round(max(0.0, min(1.0, 0.5 * face_centered_y + 0.5 * framing)), 3)
    else:
        import math
        face_cascade, eye_cascade, profile_cascade = _get_cascades()
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
        if len(faces) > 1:
            return {
                "available": True,
                "status": "multiple_faces",
                "face_present": True,
                "head_orientation": "unavailable",
                "confidence": 0.3,
                "face_count": int(len(faces)),
                "lighting_luma": round(mean_luma, 1),
                "eye_contact_ratio": None,
                "attention": None,
                "engagement": None,
                "limitations": LIMITATIONS_NOTE,
            }
        if len(faces) == 0:
            profiles = profile_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
            if len(profiles) > 0:
                return {
                    "available": True,
                    "status": "head_turned",
                    "face_present": True,
                    "head_orientation": "turned",
                    "confidence": 0.55,
                    "face_count": int(len(profiles)),
                    "lighting_luma": round(mean_luma, 1),
                    "eye_contact_ratio": 0.15,
                    "attention": 0.25,
                    "engagement": 0.35,
                    "limitations": LIMITATIONS_NOTE,
                }
            return {
                "available": True,
                "status": "no_face",
                "face_present": False,
                "head_orientation": "unavailable",
                "confidence": 0.25,
                "face_count": 0,
                "lighting_luma": round(mean_luma, 1),
                "eye_contact_ratio": None,
                "attention": None,
                "engagement": None,
                "limitations": LIMITATIONS_NOTE,
            }
        x, y, w, h = faces[0]
        img_h, img_w = gray.shape[:2]
        cx = (x + w / 2.0) / max(1, img_w)
        cy = (y + h / 2.0) / max(1, img_h)
        attention = round(max(0.0, min(1.0, 1.0 - abs(cx - 0.5) * 1.6)), 3)

        upper_face = gray[y : y + int(h * 0.55), x : x + w]
        eyes = eye_cascade.detectMultiScale(upper_face, scaleFactor=1.1, minNeighbors=4, minSize=(16, 16))
        head_roll_deg = None
        if len(eyes) >= 2:
            eyes_sorted = sorted(eyes, key=lambda e: e[2] * e[3], reverse=True)[:2]
            eyes_lr = sorted(eyes_sorted, key=lambda e: e[0])
            e1x, e1y = eyes_lr[0][0] + eyes_lr[0][2] / 2.0, eyes_lr[0][1] + eyes_lr[0][3] / 2.0
            e2x, e2y = eyes_lr[1][0] + eyes_lr[1][2] / 2.0, eyes_lr[1][1] + eyes_lr[1][3] / 2.0
            head_roll_deg = round(math.degrees(math.atan2(e2y - e1y, max(1.0, e2x - e1x))), 1)
            ex_centers = [((ex + ew / 2.0) / max(1, w)) for (ex, _ey, ew, _eh) in eyes_sorted]
            sym = 1.0 - min(1.0, abs(sum(ex_centers) / 2.0 - 0.5) * 3.0)
            eye_contact = round(max(0.4, min(1.0, 0.55 * attention + 0.45 * sym)), 3)
        elif len(eyes) == 1:
            eye_contact = round(max(0.25, attention * 0.65), 3)
        else:
            eye_contact = round(max(0.2, attention * 0.45), 3)

        face_centered_y = 1.0 - min(1.0, abs(cy - 0.5) * 1.4)
        framing = min(1.0, (w / max(1, img_w)) / 0.24)
        engagement = round(max(0.0, min(1.0, 0.5 * face_centered_y + 0.5 * framing)), 3)

    orientation = "centered" if attention >= 0.7 else ("slightly_turned" if attention >= 0.4 else "turned")
    conf = round(max(0.35, min(0.95, (0.9 if mesh is not None else 0.72) * (0.85 if mean_luma >= 60 else 0.65))), 2)
    return {
        "available": True,
        "status": "ok",
        "analyzer": "mediapipe_facemesh" if mesh is not None else "opencv_haar",
        "face_present": True,
        "head_orientation": orientation,
        "confidence": conf,
        "lighting_luma": round(mean_luma, 1),
        "eye_contact_ratio": eye_contact,
        "attention": attention,
        "engagement": engagement,
        "head_roll_deg": head_roll_deg,
        "limitations": LIMITATIONS_NOTE,
    }
