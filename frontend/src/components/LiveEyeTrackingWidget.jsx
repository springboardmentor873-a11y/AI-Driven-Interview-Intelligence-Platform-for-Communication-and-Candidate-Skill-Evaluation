import { useEffect, useRef, useState } from "react";

const STATE_CONFIG = {
  center: { label: "Looking at screen", tone: "active" },
  down: { label: "Looking down", tone: "away" },
  left: { label: "Looking left", tone: "away" },
  right: { label: "Looking right", tone: "away" },
  up: { label: "Looking up", tone: "away" },
  off_center: { label: "Looking away", tone: "away" },
  not_detected: { label: "Eyes not detected", tone: "unavailable" },
  unavailable: { label: "Tracking unavailable", tone: "unavailable" },
};

const MAX_PUPIL_OFFSET_PX = 4.2;

/**
 * Compact floating SVG eye-tracking widget for the webcam preview.
 * Updates pupil transforms via DOM refs to avoid unnecessary React re-renders.
 */
export default function LiveEyeTrackingWidget({
  gazeState = "unavailable",
  gazeVectorRef,
  details = null,
}) {
  const [expanded, setExpanded] = useState(false);
  const leftPupilRef = useRef(null);
  const rightPupilRef = useRef(null);

  const config = STATE_CONFIG[gazeState] || STATE_CONFIG.unavailable;
  const isEyeOff = gazeState === "not_detected";
  const isUnavailable = gazeState === "unavailable";
  const isTrackingLive = !isEyeOff && !isUnavailable;

  useEffect(() => {
    let rafId = null;
    let lastX = null;
    let lastY = null;

    const applyPupilTransform = () => {
      const vec = isTrackingLive
        ? gazeVectorRef?.current || { x: 0, y: 0 }
        : { x: 0, y: 0 };
      const px = Number((vec.x * MAX_PUPIL_OFFSET_PX).toFixed(2));
      const py = Number((vec.y * MAX_PUPIL_OFFSET_PX).toFixed(2));

      if (px !== lastX || py !== lastY) {
        lastX = px;
        lastY = py;
        const transform = `translate(${px}px, ${py}px)`;
        if (leftPupilRef.current) {
          leftPupilRef.current.style.transform = transform;
        }
        if (rightPupilRef.current) {
          rightPupilRef.current.style.transform = transform;
        }
      }
      if (isTrackingLive) {
        rafId = window.requestAnimationFrame(applyPupilTransform);
      }
    };

    applyPupilTransform();
    return () => {
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
    };
  }, [gazeState, gazeVectorRef, isTrackingLive]);

  return (
    <div
      className={`eye-widget eye-widget--${config.tone}`}
      aria-label="Live eye tracking widget"
    >
      <button
        type="button"
        className="eye-widget__trigger"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        title="Toggle live eye-tracking details"
      >
        <span className={`eye-widget__dot eye-widget__dot--${config.tone}`} />
        <svg
          className={`eye-widget__svg${isTrackingLive ? " eye-widget__svg--live" : ""}`}
          viewBox="0 0 64 26"
          width="46"
          height="20"
          aria-hidden="true"
        >
          {isEyeOff ? (
            <g className="eye-widget__eye-off">
              <path
                d="M6 13 Q16 20 26 13"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
              />
              <path
                d="M38 13 Q48 20 58 13"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
              />
              <line
                x1="10"
                y1="5"
                x2="54"
                y2="21"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                opacity="0.7"
              />
            </g>
          ) : (
            <g className={isTrackingLive ? "eye-widget__blink-group" : ""}>
              {/* Left eye */}
              <ellipse
                cx="16"
                cy="13"
                rx="11"
                ry="8.5"
                className="eye-widget__sclera"
              />
              <g ref={leftPupilRef} className="eye-widget__pupil-group">
                <circle
                  cx="16"
                  cy="13"
                  r="4.6"
                  className={
                    isUnavailable
                      ? "eye-widget__iris eye-widget__iris--muted"
                      : "eye-widget__iris"
                  }
                />
                <circle cx="16" cy="13" r="2.3" className="eye-widget__pupil" />
                <circle cx="17.5" cy="11.4" r="0.9" className="eye-widget__glint" />
              </g>

              {/* Right eye */}
              <ellipse
                cx="48"
                cy="13"
                rx="11"
                ry="8.5"
                className="eye-widget__sclera"
              />
              <g ref={rightPupilRef} className="eye-widget__pupil-group">
                <circle
                  cx="48"
                  cy="13"
                  r="4.6"
                  className={
                    isUnavailable
                      ? "eye-widget__iris eye-widget__iris--muted"
                      : "eye-widget__iris"
                  }
                />
                <circle cx="48" cy="13" r="2.3" className="eye-widget__pupil" />
                <circle cx="49.5" cy="11.4" r="0.9" className="eye-widget__glint" />
              </g>
            </g>
          )}
        </svg>
        <span className="eye-widget__label">{config.label}</span>
      </button>

      {expanded && details && (
        <div className="eye-widget__details" role="region" aria-label="Eye tracking details">
          <div className="eye-widget__detail-row">
            <span>Status</span>
            <strong>{details.trackingStatus || config.label}</strong>
          </div>
          <div className="eye-widget__detail-row">
            <span>Gaze</span>
            <strong>{details.gazeDirectionLabel || config.label}</strong>
          </div>
          <div className="eye-widget__detail-row">
            <span>Face</span>
            <strong>{details.faceDetection || "Unavailable"}</strong>
          </div>
          <div className="eye-widget__detail-row">
            <span>Iris quality</span>
            <strong>{details.irisQuality || "Unavailable"}</strong>
          </div>
        </div>
      )}
    </div>
  );
}
