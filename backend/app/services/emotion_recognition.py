
def analyze_facial_expression(image_bytes: bytes) -> dict:
    """
    Analyze a single webcam frame for facial-expression indicators.
    The frame is processed in memory and is not saved.
    """

    if not image_bytes:
        raise ValueError("No image data received.")

    # Load heavy dependencies only when emotion analysis is requested.
    import cv2
    import numpy as np
    from deepface import DeepFace

    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if frame is None:
        raise ValueError("Invalid image data.")

    results = DeepFace.analyze(
        img_path=frame,
        actions=["emotion"],
        enforce_detection=True,
        detector_backend="opencv",
        align=True,
        silent=True,
    )

    if not results:
        return {
            "face_detected": False,
            "dominant_expression": None,
            "expression_scores": {},
        }

    result = results[0] if isinstance(results, list) else results
    emotion_scores = result.get("emotion", {})

    return {
        "face_detected": True,
        "dominant_expression": result.get("dominant_emotion"),
        "expression_scores": {
            name: round(float(score), 2)
            for name, score in emotion_scores.items()
        },
    }
