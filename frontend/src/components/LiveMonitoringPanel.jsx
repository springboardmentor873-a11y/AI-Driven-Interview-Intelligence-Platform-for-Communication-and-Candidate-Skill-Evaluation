import LiveEyeTrackingWidget from "./LiveEyeTrackingWidget";

/**
 * Live webcam, microphone, recording duration, and local face/head/gaze
 * monitoring panel. Reuses the parent's existing MediaStream and video element.
 */
export default function LiveMonitoringPanel({
  mediaRecordingEnabled,
  isStartingMedia,
  startMediaRoom,
  videoPreviewRef,
  cameraEnabled,
  toggleCamera,
  microphoneEnabled,
  toggleMicrophone,
  isRecording,
  isPaused,
  recordingSeconds,
  recordingSizeBytes,
  formatRoomTime,
  cameraPermissionStatus,
  micPermissionStatus,
  cameraFramingOptIn,
  onToggleFramingOptIn,
  trackingActive,
  onStartTracking,
  onStopTracking,
  liveMetrics,
  faceDetectorSupported,
  gazeVectorRef,
}) {
  return (
    <div className="monitoring-stack">
      <div className="media-preview">
        {mediaRecordingEnabled ? (
          <div className="media-video-stage">
            <video
              autoPlay
              muted
              playsInline
              ref={videoPreviewRef}
            />
            <LiveEyeTrackingWidget
              gazeState={
                !cameraEnabled || !trackingActive
                  ? "unavailable"
                  : liveMetrics.gazeState || "unavailable"
              }
              gazeVectorRef={gazeVectorRef}
              details={{
                trackingStatus: !cameraEnabled
                  ? "Camera off"
                  : trackingActive
                    ? liveMetrics.irisActive
                      ? "Eye tracking active"
                      : "Framing only"
                    : "Inactive",
                gazeDirectionLabel: liveMetrics.gazeStatus,
                faceDetection: liveMetrics.faceStatus,
                irisQuality: liveMetrics.irisQualityLabel || (liveMetrics.irisActive ? "Live MediaPipe" : "Unavailable"),
              }}
            />
          </div>
        ) : (
          <div className="media-placeholder">
            <span>Camera preview</span>
            <button
              className="secondary-button"
              disabled={isStartingMedia}
              onClick={startMediaRoom}
              type="button"
            >
              {isStartingMedia
                ? "Connecting..."
                : "Enable camera and microphone"}
            </button>
          </div>
        )}

        {mediaRecordingEnabled && (
          <div className="media-device-actions">
            <button
              className="secondary-button"
              onClick={toggleCamera}
              type="button"
            >
              {cameraEnabled ? "Turn camera off" : "Turn camera on"}
            </button>
            <button
              className="secondary-button"
              onClick={toggleMicrophone}
              type="button"
            >
              {microphoneEnabled ? "Mute microphone" : "Unmute microphone"}
            </button>
          </div>
        )}

        <div className="permission-status-row">
          <span>
            Camera: <strong>{cameraPermissionStatus}</strong>
          </span>
          <span>
            Mic: <strong>{micPermissionStatus}</strong>
          </span>
          <span>
            Rec:{" "}
            <strong>
              {isRecording
                ? isPaused
                  ? `Paused (${formatRoomTime(recordingSeconds)})`
                  : `Active (${formatRoomTime(recordingSeconds)})`
                : "Off"}
            </strong>
          </span>
          {recordingSizeBytes > 0 && (
            <span>
              Size:{" "}
              <strong>
                {(recordingSizeBytes / (1024 * 1024)).toFixed(1)} MB
              </strong>
            </span>
          )}
        </div>
        {recordingSizeBytes >= 90 * 1024 * 1024 && (
          <p className="muted" style={{ fontSize: 11.5, color: "#fde68a", margin: "6px 0 0" }}>
            Recording size is large; chunked upload (up to 250 MB) will be used automatically.
          </p>
        )}

        <label className="consent-field">
          <input
            checked={cameraFramingOptIn}
            onChange={(event) => onToggleFramingOptIn(event.target.checked)}
            type="checkbox"
          />
          <span>
            Optional: enable local live iris &amp; face-framing tracking in your
            browser (no raw video frames stored; neutral practice indicators only).
            {!faceDetectorSupported &&
              " (Using MediaPipe / local framing fallback.)"}
          </span>
        </label>
      </div>

      <div className="room-side-card" aria-label="Live face and framing monitoring">
        <div className="monitoring-header">
          <div>
            <p className="eyebrow">LIVE EYE-GAZE &amp; FRAMING</p>
            <span className="muted" style={{ fontSize: 12 }}>
              {liveMetrics.engineLabel}
            </span>
          </div>
          <span
            className={`monitoring-badge ${
              !mediaRecordingEnabled || !cameraEnabled
                ? "unavailable"
                : trackingActive
                  ? "active"
                  : "inactive"
            }`}
          >
            {!mediaRecordingEnabled || !cameraEnabled
              ? "Tracking unavailable"
              : trackingActive
                ? liveMetrics.irisActive
                  ? "Eye tracking active"
                  : "Tracking active"
                : "Tracking inactive"}
          </span>
        </div>

        <div className="monitoring-controls-row">
          {!trackingActive ? (
            <button
              type="button"
              className="secondary-button"
              disabled={!mediaRecordingEnabled || !cameraEnabled}
              onClick={onStartTracking}
            >
              Start Tracking
            </button>
          ) : (
            <button
              type="button"
              className="secondary-button"
              onClick={onStopTracking}
            >
              Stop Tracking
            </button>
          )}
        </div>

        <div className="monitoring-grid">
          <div className="monitoring-row">
            <span>Face visibility</span>
            <strong>{liveMetrics.faceStatus}</strong>
          </div>
          <div className="monitoring-row">
            <span>Face position</span>
            <strong>{liveMetrics.facePosition}</strong>
          </div>
          <div className="monitoring-row">
            <span>Framing orientation</span>
            <strong>{liveMetrics.headOrientation}</strong>
          </div>
          <div className="monitoring-row">
            <span>Live eye-gaze</span>
            <strong>{liveMetrics.gazeStatus}</strong>
          </div>
          <div className="monitoring-row">
            <span>Lighting</span>
            <strong>{liveMetrics.lightingStatus}</strong>
          </div>
          {liveMetrics.validTrackingLabel && (
            <div className="monitoring-row">
              <span>Valid tracking</span>
              <strong>{liveMetrics.validTrackingLabel}</strong>
            </div>
          )}
        </div>
        <p className="muted" style={{ fontSize: 11.5, margin: "8px 0 0" }}>
          Live iris eye-gaze runs locally on your existing webcam stream without
          storing raw frames. Post-interview MediaPipe analysis also runs
          independently on the uploaded recording.
        </p>
      </div>
    </div>
  );
}
