"""Server-side facial expression analysis of a saved recording with OpenCV + DeepFace (TensorFlow).

Informational only: the result is shown to recruiters as context and has zero weight in every score.
Optional install: pip install -r requirements-vision.txt and set FEATURE_DEEPFACE=true.
"""
from __future__ import annotations

import time
from collections import Counter

from sqlalchemy.orm import Session

from ..models import InterviewSession, Job
from ..services import storage

MAX_FRAMES = 40


def sample_frames(path: str, max_frames: int = MAX_FRAMES) -> list:
    import cv2

    cap = cv2.VideoCapture(path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    frames = []
    if total > 0:
        step = max(1, total // max_frames)
        for i in range(0, total, step):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = cap.read()
            if ok:
                frames.append(frame)
            if len(frames) >= max_frames:
                break
    else:  # WebM from MediaRecorder often has no frame count; read sequentially
        i = 0
        while len(frames) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if i % 15 == 0:
                frames.append(frame)
            i += 1
    cap.release()
    return frames


def analyse_frames(frames: list) -> dict:
    from deepface import DeepFace

    counts: Counter = Counter()
    analysed = 0
    for f in frames:
        try:
            res = DeepFace.analyze(f, actions=["emotion"], enforce_detection=False, silent=True)
        except Exception:
            continue
        r = res[0] if isinstance(res, list) else res
        if r.get("dominant_emotion"):
            counts[r["dominant_emotion"]] += 1
            analysed += 1
    return {"frames_analysed": analysed, "dominant_expressions": dict(counts.most_common()),
            "note": "Informational only. Facial expression is never used in any score."}


def process_deepface_stage(db: Session, job: Job, stage: str) -> None:
    s = db.get(InterviewSession, job.session_id)
    if s is None or not s.recording_path:
        raise RuntimeError("no recording to analyse")
    if stage == "frames":
        return  # frames are sampled in the next stage from a temporary local copy
    t0 = time.perf_counter()
    with storage.as_local_file(s.recording_path, ".webm") as path:
        result = analyse_frames(sample_frames(path))
    import deepface

    result.update(provider="deepface", model=getattr(deepface, "__version__", "unknown"),
                  latency_ms=int((time.perf_counter() - t0) * 1000))
    s.breakdown = {**(s.breakdown or {}), "deepface": result}
    db.commit()
