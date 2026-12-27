from typing import Dict, Any, List


EYE_CONTACT_PRIVACY_NOTE = (
    "Processed locally in your browser using MediaPipe Face Landmarker. "
    "No raw webcam video or images are uploaded or stored—only numerical engagement metrics are saved."
)


class EyeContactTrackingService:
    """
    Numerical analytics & coaching service for Eye-Contact Tracking.
    Processes strictly numerical gaze-duration statistics computed locally on-device.
    """

    @staticmethod
    def evaluate_metrics(
        total_tracked_seconds: float,
        looking_at_camera_seconds: float,
        looking_away_seconds: float,
        face_missing_seconds: float = 0.0,
        looking_away_count: int = 0,
        longest_away_seconds: float = 0.0,
        gaze_direction_counts: Dict[str, int] = None,
    ) -> Dict[str, Any]:
        total = max(0.0, float(total_tracked_seconds))
        at_cam = max(0.0, float(looking_at_camera_seconds))
        away = max(0.0, float(looking_away_seconds))
        missing = max(0.0, float(face_missing_seconds))

        # Reconcile total if slightly smaller than sum
        computed_sum = at_cam + away + missing
        if total <= 0.0 and computed_sum > 0.0:
            total = computed_sum
        denom = max(at_cam + away, 0.001) if (at_cam + away) > 0 else max(total, 0.001)

        if total <= 0.0:
            eye_pct = 0.0
        else:
            eye_pct = round(max(0.0, min(100.0, (at_cam / denom) * 100.0)), 1)

        engagement_level = EyeContactTrackingService._classify(eye_pct)
        suggestions = EyeContactTrackingService._build_suggestions(
            eye_pct=eye_pct,
            looking_away_count=looking_away_count,
            longest_away_seconds=longest_away_seconds,
            missing_seconds=missing,
            total_seconds=total,
            gaze_direction_counts=gaze_direction_counts or {},
        )

        summary = (
            f"Estimated camera engagement: {eye_pct}% eye contact "
            f"({round(at_cam, 1)}s looking at camera, {round(away, 1)}s looking away"
            f"{f', {round(missing, 1)}s face not visible' if missing >= 1.0 else ''})."
        ) if total > 0 else "No eye-contact tracking duration recorded yet."

        return {
            "total_tracked_seconds": round(total, 2),
            "looking_at_camera_seconds": round(at_cam, 2),
            "looking_away_seconds": round(away, 2),
            "face_missing_seconds": round(missing, 2),
            "eye_contact_percentage": eye_pct,
            "looking_away_count": max(0, int(looking_away_count)),
            "longest_away_seconds": round(max(0.0, float(longest_away_seconds)), 2),
            "gaze_direction_counts": gaze_direction_counts or {},
            "engagement_level": engagement_level,
            "privacy_note": EYE_CONTACT_PRIVACY_NOTE,
            "suggestions": suggestions,
            "summary": summary,
        }

    @staticmethod
    def _classify(eye_pct: float) -> str:
        if eye_pct >= 75.0:
            return "strong"
        if eye_pct >= 55.0:
            return "good"
        if eye_pct >= 35.0:
            return "moderate"
        return "needs_focus"

    @staticmethod
    def _build_suggestions(
        eye_pct: float,
        looking_away_count: int,
        longest_away_seconds: float,
        missing_seconds: float,
        total_seconds: float,
        gaze_direction_counts: Dict[str, int],
    ) -> List[str]:
        tips: List[str] = []

        if total_seconds < 3.0:
            return ["Keep your webcam enabled for a few seconds during an answer to generate camera engagement suggestions."]

        if eye_pct >= 75.0:
            tips.append("Strong camera presence! You maintained natural, consistent eye contact toward the lens.")
        elif eye_pct >= 55.0:
            tips.append("Good eye contact overall. Try glancing directly at the camera lens when delivering your key results and metrics.")
        else:
            tips.append("Position your interview window directly below your webcam lens so reading questions feels like looking at the interviewer.")

        if longest_away_seconds >= 8.0:
            tips.append(
                f"Longest look-away period was {round(longest_away_seconds, 1)}s. "
                "When thinking or glancing at notes, return your gaze to the camera between sentences."
            )
        elif looking_away_count >= 6:
            tips.append("Frequent short glances away were detected—minimize second-monitor distractions and keep notes close to the webcam.")

        down_cnt = gaze_direction_counts.get("down", 0)
        side_cnt = gaze_direction_counts.get("left", 0) + gaze_direction_counts.get("right", 0)
        if down_cnt > side_cnt and down_cnt >= 4:
            tips.append("Downward gaze was the most common look-away direction—raising your laptop or webcam to eye level helps immediately.")
        elif side_cnt >= 4 and side_cnt > down_cnt:
            tips.append("Sideways glances were frequently detected—place your active tab centered directly beneath your camera.")

        if missing_seconds >= 5.0 and (missing_seconds / max(total_seconds, 1.0)) > 0.15:
            tips.append("Your face was periodically outside the camera frame or under-lit. Center your shoulders and ensure soft front-facing lighting.")

        return tips or ["Maintain relaxed eye contact—natural occasional glances away while thinking are completely normal."]
