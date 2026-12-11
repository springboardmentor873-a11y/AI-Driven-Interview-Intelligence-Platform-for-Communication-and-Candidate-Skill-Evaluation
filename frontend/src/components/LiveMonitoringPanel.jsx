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
}) {
  return (
    <div className="monitoring-stack">
      <div className="media-preview">
        {mediaRecordingEnabled ? (
          <video
            autoPlay
            muted
            playsInline
            ref={videoPreviewRef}
          />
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
            Optional: sample local face-position framing (no raw frames stored;
            no emotion or true eye-gaze tracking).
            {!faceDetectorSupported &&
              " (Browser FaceDetector API unsupported; using local framing estimator.)"}
          </span>
        </label>
      </div>

      <div className="room-side-card" aria-label="Live face and framing monitoring">
        <div className="monitoring-header">
          <div>
            <p className="eyebrow">LIVE FACE &amp; FRAMING MONITORING</p>
            <span className="muted" style={{ fontSize: 12 }}>
              {liveMetrics.engineLabel}
            </span>
          </div>
          <span
            className={`monitoring-badge ${
              !mediaRecordingEnabled
                ? "unavailable"
                : trackingActive
                  ? "active"
                  : "inactive"
            }`}
          >
            {!mediaRecordingEnabled
              ? "Unavailable"
              : trackingActive
                ? "Tracking Active"
                : "Tracking Inactive"}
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
            <span>Live iris eye tracking</span>
            <strong>{liveMetrics.gazeStatus}</strong>
          </div>
          <div className="monitoring-row">
            <span>Lighting</span>
            <strong>{liveMetrics.lightingStatus}</strong>
          </div>
        </div>
        <p className="muted" style={{ fontSize: 11.5, margin: "8px 0 0" }}>
          Live framing runs locally in your browser without storing raw frames and
          does not perform iris eye tracking. Genuine MediaPipe iris-center gaze
          &amp; expression analysis runs post-interview on your uploaded recording.
        </p>
      </div>
    </div>
  );
}
