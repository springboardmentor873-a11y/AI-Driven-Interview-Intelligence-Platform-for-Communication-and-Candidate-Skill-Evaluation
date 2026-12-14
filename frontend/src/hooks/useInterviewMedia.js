import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL, authenticatedFetch } from "../services/api";

const RECORDING_MIME_TYPES = [
  "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
  "video/webm;codecs=vp8,opus",
  "video/webm;codecs=vp9,opus",
];

function chooseRecordingMimeType() {
  const supported = RECORDING_MIME_TYPES.filter((type) =>
    MediaRecorder.isTypeSupported(type),
  );
  const video = document.createElement("video");
  return supported.find((type) => video.canPlayType?.(type)) || supported[0] || "";
}

function recordingFileExtension(mimeType) {
  const container = String(mimeType || "").split(";", 1)[0].trim().toLowerCase();
  if (container === "video/mp4" || container === "audio/mp4") return "mp4";
  if (container === "video/webm" || container === "audio/webm") return "webm";
  return "";
}

export function useInterviewMedia() {
  const videoPreviewRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const recordedChunksRef = useRef([]);
  const recordingBlobRef = useRef(null);

  const [isStartingMedia, setIsStartingMedia] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [mediaError, setMediaError] = useState("");
  const [cameraEnabled, setCameraEnabled] = useState(true);
  const [microphoneEnabled, setMicrophoneEnabled] = useState(true);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordingSizeBytes, setRecordingSizeBytes] = useState(0);
  const [recordingUploadProgress, setRecordingUploadProgress] = useState(0);
  const [isUploadingRecording, setIsUploadingRecording] = useState(false);
  const [hasPendingRecording, setHasPendingRecording] = useState(false);
  const [cameraPermissionStatus, setCameraPermissionStatus] = useState("Not started");
  const [micPermissionStatus, setMicPermissionStatus] = useState("Not started");

  const stopMediaStream = useCallback(() => {
    const stream = mediaStreamRef.current;
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    if (videoPreviewRef.current) {
      videoPreviewRef.current.srcObject = null;
    }
  }, []);

  const startMediaCapture = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setMediaError("Browser media capture is unavailable.");
      return null;
    }
    setIsStartingMedia(true);
    setMediaError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      const audioTracks = stream.getAudioTracks();
      if (!audioTracks.length) {
        stream.getTracks().forEach((t) => t.stop());
        setMediaError("No microphone track was provided by the browser.");
        setMicPermissionStatus("Unavailable");
        return null;
      }
      mediaStreamRef.current = stream;
      setCameraPermissionStatus(stream.getVideoTracks().length ? "Granted" : "Unavailable");
      setMicPermissionStatus("Granted");
      if (videoPreviewRef.current) {
        videoPreviewRef.current.srcObject = stream;
      }

      const mimeType = chooseRecordingMimeType();
      const options = {
        videoBitsPerSecond: 600_000,
        audioBitsPerSecond: 64_000,
        ...(mimeType ? { mimeType } : {}),
      };
      const recorder = new MediaRecorder(stream, options);
      recordedChunksRef.current = [];
      recordingBlobRef.current = null;
      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          recordedChunksRef.current.push(event.data);
          const total = recordedChunksRef.current.reduce((sum, c) => sum + c.size, 0);
          setRecordingSizeBytes(total);
        }
      };
      recorder.onstop = () => {
        const blob = new Blob(recordedChunksRef.current, {
          type: recorder.mimeType || mimeType || "video/webm",
        });
        recordingBlobRef.current = blob;
        setRecordingSizeBytes(blob.size);
        setHasPendingRecording(blob.size > 0);
        setIsRecording(false);
      };
      recorder.start(2000);
      mediaRecorderRef.current = recorder;
      setIsRecording(true);
      setRecordingSeconds(0);
      return stream;
    } catch (error) {
      setCameraPermissionStatus("Denied");
      setMicPermissionStatus("Denied");
      setMediaError(error.message || "Camera/microphone permission denied.");
      return null;
    } finally {
      setIsStartingMedia(false);
    }
  }, []);

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        // Ignore stop errors on inactive recorder.
      }
    }
    mediaRecorderRef.current = null;
    stopMediaStream();
  }, [stopMediaStream]);

  const toggleCamera = useCallback(() => {
    const stream = mediaStreamRef.current;
    if (!stream) return;
    const next = !cameraEnabled;
    stream.getVideoTracks().forEach((track) => {
      track.enabled = next;
    });
    setCameraEnabled(next);
  }, [cameraEnabled]);

  const toggleMicrophone = useCallback(() => {
    const stream = mediaStreamRef.current;
    if (!stream) return;
    const next = !microphoneEnabled;
    stream.getAudioTracks().forEach((track) => {
      track.enabled = next;
    });
    setMicrophoneEnabled(next);
  }, [microphoneEnabled]);

  const uploadRecording = useCallback(async (interviewId) => {
    const blob = recordingBlobRef.current;
    if (!blob || blob.size === 0) return null;
    const ext = recordingFileExtension(blob.type) || "webm";
    const chunkSize = 5 * 1024 * 1024;
    const totalChunks = Math.max(1, Math.ceil(blob.size / chunkSize));
    const uploadId = `rec_${interviewId}_${Date.now()}`;

    setIsUploadingRecording(true);
    setRecordingUploadProgress(0);
    setMediaError("");
    try {
      let lastData = null;
      for (let idx = 0; idx < totalChunks; idx += 1) {
        const slice = blob.slice(idx * chunkSize, (idx + 1) * chunkSize, blob.type);
        const form = new FormData();
        form.append("upload_id", uploadId);
        form.append("chunk_index", String(idx));
        form.append("total_chunks", String(totalChunks));
        form.append("filename", `interview_${interviewId}.${ext}`);
        form.append("chunk", slice, `chunk_${idx}.${ext}`);
        const res = await authenticatedFetch(
          `/interviews/${interviewId}/recording/chunk/`,
          { method: "POST", body: form },
        );
        if (!res.ok) {
          const err = await res.json().catch(() => null);
          throw new Error(err?.detail || `Recording upload failed (${res.status}).`);
        }
        lastData = await res.json().catch(() => null);
        setRecordingUploadProgress(Math.round(((idx + 1) / totalChunks) * 100));
      }
      setHasPendingRecording(false);
      return lastData;
    } catch (error) {
      setMediaError(error.message);
      throw error;
    } finally {
      setIsUploadingRecording(false);
    }
  }, []);

  useEffect(() => {
    if (!isRecording) return undefined;
    const timer = window.setInterval(() => {
      setRecordingSeconds((s) => s + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [isRecording]);

  useEffect(() => () => stopRecording(), [stopRecording]);

  return {
    videoPreviewRef,
    mediaStreamRef,
    mediaRecorderRef,
    isStartingMedia,
    isRecording,
    mediaError,
    setMediaError,
    cameraEnabled,
    microphoneEnabled,
    recordingSeconds,
    recordingSizeBytes,
    recordingUploadProgress,
    isUploadingRecording,
    hasPendingRecording,
    cameraPermissionStatus,
    micPermissionStatus,
    startMediaCapture,
    stopRecording,
    stopMediaStream,
    toggleCamera,
    toggleMicrophone,
    uploadRecording,
    API_BASE_URL,
  };
}
