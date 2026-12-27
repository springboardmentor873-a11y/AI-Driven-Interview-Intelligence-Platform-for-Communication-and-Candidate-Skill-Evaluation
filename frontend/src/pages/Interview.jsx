import { useEffect, useRef, useState } from "react";
import { useNavigate, useOutletContext, useSearchParams, Link } from "react-router-dom";
import {
  PlayCircle,
  Clock,
  Video,
  VideoOff,
  Mic,
  MicOff,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  AlertCircle,
  ShieldCheck,
  ShieldOff,
  Send,
  HelpCircle,
  Sparkles,
  FileText,
  Save,
  Check,
  ChevronRight,
  LogOut,
  ChevronDown,
  ChevronUp,
  Square,
  Radio,
  Eye,
  Loader2,
  Info,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, Modal } from "../components/UI";
import * as apiModule from "../lib/api";
import { formatStatus } from "../lib/status";

const { candidateApi } = apiModule;

const MAX_AUDIO_SIZE_BYTES = 15 * 1024 * 1024; // 15 MB backend limit
const MAX_AUDIO_DURATION_SECONDS = 300; // 5 min backend limit
const MAX_VIDEO_FRAME_SIZE_BYTES = 2 * 1024 * 1024; // 2 MB backend limit
const VIDEO_SAMPLING_INTERVAL_MS = 3000;

function getSupportedAudioOption() {
  if (typeof window === "undefined" || typeof window.MediaRecorder === "undefined") {
    return null;
  }
  const candidates = [
    { mimeType: "audio/webm;codecs=opus", ext: "webm" },
    { mimeType: "audio/webm", ext: "webm" },
    { mimeType: "audio/mp4", ext: "mp4" },
    { mimeType: "audio/ogg;codecs=opus", ext: "ogg" },
    { mimeType: "audio/wav", ext: "wav" },
  ];
  if (typeof window.MediaRecorder.isTypeSupported === "function") {
    for (const option of candidates) {
      if (window.MediaRecorder.isTypeSupported(option.mimeType)) {
        return option;
      }
    }
  }
  return { mimeType: "", ext: "webm" };
}

function hasAnyQuestionResponse(resp) {
  if (!resp) return false;
  return Boolean(
    (resp.answer && resp.answer.trim().length > 0) ||
    (resp.audio_transcript && resp.audio_transcript.trim().length > 0)
  );
}

const STANDARD_ROLES = [
  "Software Engineer",
  "Full Stack Developer",
  "Python Developer",
  "Java Developer",
  "AI/ML Engineer",
  "Data Analyst",
  "Cloud Engineer",
  "Other / Custom Role",
];

export default function Interview() {
  const navigate = useNavigate();
  const outletContext = useOutletContext() || {};
  const [demoMode, setDemoMode] = useState(Boolean(outletContext?.demoMode));
  const [searchParams, setSearchParams] = useSearchParams();

  useEffect(() => {
    if (outletContext?.demoMode !== undefined) {
      setDemoMode(Boolean(outletContext.demoMode));
      return;
    }
    if (Object.keys(apiModule).includes("authApi")) {
      apiModule.authApi
        .getPublicConfig()
        .then((res) => setDemoMode(Boolean(res?.data?.demo_mode)))
        .catch(() => {});
    }
  }, [outletContext?.demoMode]);
  const existingSessionId = searchParams.get("session_id");
  const initialRoleParam = searchParams.get("role");
  const initialCatParam = searchParams.get("category");
  const initialDiffParam = searchParams.get("difficulty");

  const isStandardRole = initialRoleParam && STANDARD_ROLES.includes(initialRoleParam);

  // Configuration state
  const [jobRole, setJobRole] = useState(
    initialRoleParam
      ? isStandardRole
        ? initialRoleParam
        : "Other / Custom Role"
      : "Software Engineer"
  );
  const [customRole, setCustomRole] = useState(
    initialRoleParam && !isStandardRole ? initialRoleParam : ""
  );
  const [category, setCategory] = useState(
    ["Technical", "Behavioral", "HR", "Mixed"].includes(initialCatParam)
      ? initialCatParam
      : "Technical"
  );
  const [difficulty, setDifficulty] = useState(
    ["Beginner", "Intermediate", "Advanced"].includes(initialDiffParam)
      ? initialDiffParam
      : "Intermediate"
  );
  const [questionCount, setQuestionCount] = useState(5);

  // Resume context
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState("");

  // Room state
  const [activeSession, setActiveSession] = useState(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [currentAnswer, setCurrentAnswer] = useState("");
  const [saveStatus, setSaveStatus] = useState("saved"); // "saved" | "saving" | "unsaved"
  const [sessionSeconds, setSessionSeconds] = useState(0);
  const [questionSeconds, setQuestionSeconds] = useState(0);
  const [showGuidance, setShowGuidance] = useState(false);
  const [submitModalOpen, setSubmitModalOpen] = useState(false);

  // Loading & error state
  const [initLoading, setInitLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  // Media preview & Milestone 3 consent/monitoring state
  const [cameraActive, setCameraActive] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [deviceError, setDeviceError] = useState("");
  const [monitoringConsent, setMonitoringConsent] = useState(false);
  const [monitoringStatus, setMonitoringStatus] = useState("not_started"); // "not_started" | "active" | "revoked"
  const [writtenOnlyChosen, setWrittenOnlyChosen] = useState(false);
  const [consentLoading, setConsentLoading] = useState(false);

  // Audio recording & transcription state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [uploadingAudio, setUploadingAudio] = useState(false);
  const [audioStatusMsg, setAudioStatusMsg] = useState("");
  const [audioErrorMsg, setAudioErrorMsg] = useState("");
  const [perQuestionAudioMeta, setPerQuestionAudioMeta] = useState({});

  // Webcam frame sampling telemetry state
  const [visionStatus, setVisionStatus] = useState("unavailable"); // "sampling" | "unavailable" | "failed" | "stopped"
  const [visionLastFrame, setVisionLastFrame] = useState(null);
  const [visionErrorMsg, setVisionErrorMsg] = useState("");

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const audioStreamRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const recordedChunksRef = useRef([]);
  const recordingTimerRef = useRef(null);
  const recordingDurationRef = useRef(0);
  const recordingQuestionRef = useRef(0);
  const discardRecordingOnStopRef = useRef(false);
  const consentActiveRef = useRef(false);
  const samplingIntervalRef = useRef(null);
  const frameInFlightRef = useRef(false);
  const audioAbortRef = useRef(null);
  const frameAbortRef = useRef(null);

  // Auto-save debounce timer
  const autoSaveTimerRef = useRef(null);

  // 1. Initial Load: Check for existing session or load resumes
  useEffect(() => {
    setInitLoading(true);

    const init = async () => {
      try {
        // Fetch candidate resumes for setup personalization
        const resumesRes = await candidateApi.getResumes().catch(() => ({ data: [] }));
        const resumeList = resumesRes.data || [];
        setResumes(resumeList);
        if (resumeList.length > 0) {
          setSelectedResumeId(resumeList[0].id);
        }

        // If resuming a session by ID
        if (existingSessionId) {
          const sessionRes = await candidateApi.getInterview(existingSessionId);
          const s = sessionRes.data;
          if (s) {
            if (s.status === "completed") {
              navigate(`/app/report?id=${s.id}`, { replace: true });
              return;
            }
            setActiveSession(s);
            const idx = s.current_question_index || 0;
            setCurrentIndex(idx);
            setCurrentAnswer(s.responses?.[idx]?.answer || "");
            setSessionSeconds(s.duration_seconds || 0);
            const restoredConsent = Boolean(s.monitoring_consent);
            setMonitoringConsent(restoredConsent);
            consentActiveRef.current = restoredConsent;
            setMonitoringStatus(s.monitoring_status || "not_started");
            if (s.speech_metrics?.per_question) {
              setPerQuestionAudioMeta(s.speech_metrics.per_question);
            }
            if (s.vision_metrics?.last_frame_status) {
              setVisionLastFrame({
                frame_status: s.vision_metrics.last_frame_status,
                lighting_status: s.vision_metrics.last_lighting_status,
                vision_metrics: s.vision_metrics,
              });
            }
          }
        }
      } catch (err) {
        setErrorMsg(err.message || "Failed to initialize interview.");
      } finally {
        setInitLoading(false);
      }
    };

    init();
  }, [existingSessionId, navigate]);

  // Keep <video> element synchronized with active MediaStream across view transitions
  useEffect(() => {
    if (videoRef.current && streamRef.current && cameraActive) {
      videoRef.current.srcObject = streamRef.current;
    } else if (videoRef.current && !cameraActive) {
      videoRef.current.srcObject = null;
    }
  }, [cameraActive, activeSession?.id]);

  // 2. Timer interval for active session
  useEffect(() => {
    if (!activeSession || activeSession.status !== "in_progress") return;
    const interval = setInterval(() => {
      setSessionSeconds((s) => s + 1);
      setQuestionSeconds((q) => q + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [activeSession?.id, activeSession?.status]);

  // Helper: immediately stop all media, timers, recorders, and in-flight uploads
  const teardownAllMonitoring = () => {
    consentActiveRef.current = false;
    discardRecordingOnStopRef.current = true;

    if (samplingIntervalRef.current) {
      clearInterval(samplingIntervalRef.current);
      samplingIntervalRef.current = null;
    }
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current);
      recordingTimerRef.current = null;
    }
    if (audioAbortRef.current) {
      audioAbortRef.current.abort();
      audioAbortRef.current = null;
    }
    if (frameAbortRef.current) {
      frameAbortRef.current.abort();
      frameAbortRef.current = null;
    }
    frameInFlightRef.current = false;

    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        // Ignore already-stopped recorder
      }
    }
    mediaRecorderRef.current = null;
    recordedChunksRef.current = [];

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (audioStreamRef.current) {
      audioStreamRef.current.getTracks().forEach((track) => track.stop());
      audioStreamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }

    setCameraActive(false);
    setMicActive(false);
    setIsRecording(false);
    setRecordingSeconds(0);
    setUploadingAudio(false);
  };

  // 3. Media & timer cleanup on component unmount
  useEffect(() => {
    return () => {
      if (autoSaveTimerRef.current) {
        clearTimeout(autoSaveTimerRef.current);
      }
      teardownAllMonitoring();
    };
  }, []);

  const enableMedia = async () => {
    setDeviceError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setDeviceError("Camera and microphone capture are not supported in this browser.");
      setCameraActive(false);
      setMicActive(false);
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      const videoTracks = stream.getVideoTracks();
      const audioTracks = stream.getAudioTracks();

      videoTracks.forEach((track) => {
        track.onended = () => {
          setCameraActive(false);
          if (samplingIntervalRef.current) {
            clearInterval(samplingIntervalRef.current);
            samplingIntervalRef.current = null;
          }
          frameAbortRef.current?.abort();
          setVisionStatus("unavailable");
          if (consentActiveRef.current) {
            setDeviceError(
              "Camera connection was interrupted. You can continue with typed or spoken answers."
            );
          }
        };
      });

      audioTracks.forEach((track) => {
        track.onended = () => {
          setMicActive(false);
          if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
            setAudioErrorMsg("Microphone connection was interrupted.");
          }
        };
      });

      setCameraActive(videoTracks.some((t) => t.enabled && t.readyState === "live"));
      setMicActive(audioTracks.some((t) => t.enabled && t.readyState === "live"));
      return true;
    } catch {
      setDeviceError(
        "Camera or microphone permission was denied. You can continue with written answers."
      );
      setCameraActive(false);
      setMicActive(false);
      return false;
    }
  };

  const toggleCamera = async () => {
    if (streamRef.current) {
      const track = streamRef.current.getVideoTracks()[0];
      if (track) {
        track.enabled = !track.enabled;
        setCameraActive(track.enabled);
        if (!track.enabled) {
          if (samplingIntervalRef.current) {
            clearInterval(samplingIntervalRef.current);
            samplingIntervalRef.current = null;
          }
          frameAbortRef.current?.abort();
          setVisionStatus("unavailable");
        }
        return;
      }
    }
    await enableMedia();
  };

  const toggleMic = async () => {
    if (streamRef.current) {
      const track = streamRef.current.getAudioTracks()[0];
      if (track) {
        track.enabled = !track.enabled;
        setMicActive(track.enabled);
        return;
      }
    }
    await enableMedia();
  };

  // Milestone 3: Explicit consent grant & immediate revocation
  const handleGrantConsent = async () => {
    if (!activeSession) return;
    setConsentLoading(true);
    setErrorMsg("");
    setAudioErrorMsg("");
    setVisionErrorMsg("");
    try {
      const res = await candidateApi.updateMonitoringConsent(activeSession.id, true);
      const granted = Boolean(res.data?.monitoring_consent);
      consentActiveRef.current = granted;
      setMonitoringConsent(granted);
      setMonitoringStatus(res.data?.monitoring_status || "active");
      setWrittenOnlyChosen(false);
      setActiveSession((prev) =>
        prev
          ? {
            ...prev,
            monitoring_consent: granted,
            monitoring_status: res.data?.monitoring_status || "active",
          }
          : prev
      );
      if (granted) {
        await enableMedia();
      }
    } catch (err) {
      setErrorMsg(err.message || "Could not update monitoring consent.");
    } finally {
      setConsentLoading(false);
    }
  };

  const handleContinueWrittenOnly = () => {
    teardownAllMonitoring();
    setMonitoringConsent(false);
    setWrittenOnlyChosen(true);
    setVisionStatus("unavailable");
  };

  const handleRevokeConsent = async () => {
    // Immediately halt local recording, tracks, sampling, and in-flight uploads synchronously
    teardownAllMonitoring();
    setMonitoringConsent(false);
    setMonitoringStatus("revoked");
    setWrittenOnlyChosen(true);
    setVisionStatus("stopped");
    setAudioStatusMsg("Audio and video monitoring stopped. Your typed answers remain saved.");
    setAudioErrorMsg("");
    setVisionErrorMsg("");

    if (activeSession) {
      setActiveSession((prev) =>
        prev
          ? {
            ...prev,
            monitoring_consent: false,
            monitoring_status: "revoked",
          }
          : prev
      );
      try {
        await candidateApi.updateMonitoringConsent(activeSession.id, false);
      } catch {
        // Local capture & uploads are already stopped; ignore transient network errors on revoke
      }
    }
  };

  // Webcam frame sampling every 3 seconds when consent & camera are both active
  useEffect(() => {
    if (
      !activeSession ||
      activeSession.status !== "in_progress" ||
      !monitoringConsent ||
      !cameraActive
    ) {
      if (samplingIntervalRef.current) {
        clearInterval(samplingIntervalRef.current);
        samplingIntervalRef.current = null;
      }
      if (!monitoringConsent && monitoringStatus === "revoked") {
        setVisionStatus("stopped");
      } else if (!cameraActive || !monitoringConsent) {
        setVisionStatus((prev) => (prev === "stopped" ? "stopped" : "unavailable"));
      }
      return;
    }

    setVisionStatus("sampling");

    const sampleAndUploadFrame = () => {
      if (!consentActiveRef.current || frameInFlightRef.current) return;
      const videoEl = videoRef.current;
      if (!videoEl || videoEl.videoWidth <= 0 || videoEl.videoHeight <= 0) return;

      const targetWidth = Math.min(480, videoEl.videoWidth);
      const targetHeight = Math.round((videoEl.videoHeight / videoEl.videoWidth) * targetWidth);
      const canvas = document.createElement("canvas");
      canvas.width = targetWidth;
      canvas.height = targetHeight;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(videoEl, 0, 0, targetWidth, targetHeight);

      canvas.toBlob(
        async (blob) => {
          if (!blob || !consentActiveRef.current) return;
          if (blob.size === 0 || blob.size > MAX_VIDEO_FRAME_SIZE_BYTES) return;

          frameInFlightRef.current = true;
          const controller = new AbortController();
          frameAbortRef.current = controller;

          try {
            const res = await candidateApi.analyzeVideoFrame(activeSession.id, {
              file: blob,
              signal: controller.signal,
            });
            if (!consentActiveRef.current) return;
            setVisionLastFrame(res.data);
            setVisionErrorMsg("");
            setVisionStatus("sampling");
            if (res.data?.vision_metrics) {
              setActiveSession((prev) =>
                prev ? { ...prev, vision_metrics: res.data.vision_metrics } : prev
              );
            }
          } catch (err) {
            if (err?.name === "CanceledError" || err?.name === "AbortError" || err?.code === "ERR_CANCELED") {
              return;
            }
            setVisionStatus("failed");
            setVisionErrorMsg("Camera analysis temporarily unavailable.");
          } finally {
            frameInFlightRef.current = false;
            if (frameAbortRef.current === controller) {
              frameAbortRef.current = null;
            }
          }
        },
        "image/jpeg",
        0.72
      );
    };

    const timerId = setInterval(sampleAndUploadFrame, VIDEO_SAMPLING_INTERVAL_MS);
    samplingIntervalRef.current = timerId;

    return () => {
      clearInterval(timerId);
      if (samplingIntervalRef.current === timerId) {
        samplingIntervalRef.current = null;
      }
    };
  }, [activeSession?.id, activeSession?.status, monitoringConsent, cameraActive, monitoringStatus]);

  // Audio recording per question
  const uploadRecordedAudio = async (blob, questionIdx, durationSec, fileExt) => {
    if (!activeSession || !consentActiveRef.current) return;
    if (!blob || blob.size === 0) {
      setAudioErrorMsg("Audio recording was empty. Please check your microphone and try again.");
      return;
    }
    if (blob.size > MAX_AUDIO_SIZE_BYTES) {
      setAudioErrorMsg("Recording exceeds the 15 MB size limit. Please keep answers concise.");
      return;
    }

    setUploadingAudio(true);
    setAudioErrorMsg("");
    setAudioStatusMsg("Transcribing your spoken response...");

    const controller = new AbortController();
    audioAbortRef.current = controller;

    try {
      const res = await candidateApi.uploadQuestionAudio(activeSession.id, {
        questionIndex: questionIdx,
        durationSeconds: durationSec,
        file: blob,
        filename: `question-${questionIdx + 1}.${fileExt}`,
        signal: controller.signal,
      });

      if (!consentActiveRef.current) return;

      const data = res.data;
      if (data.transcription_status === "completed" && data.audio_transcript) {
        setAudioStatusMsg("Spoken response transcribed and saved separately.");
      } else {
        setAudioStatusMsg("");
        setAudioErrorMsg(
          data.message || "No clear speech was detected. Your typed answer remains unaffected."
        );
      }

      // Preserve manually typed answer; update only audio transcript & speech metrics
      setActiveSession((prev) => {
        if (!prev) return prev;
        const nextResponses = [...(prev.responses || [])];
        if (nextResponses[questionIdx]) {
          nextResponses[questionIdx] = {
            ...nextResponses[questionIdx],
            audio_transcript:
              data.audio_transcript ?? nextResponses[questionIdx].audio_transcript ?? null,
            audio_duration_seconds: data.audio_duration_seconds ?? durationSec,
            transcription_status: data.transcription_status,
          };
        }
        return {
          ...prev,
          responses: nextResponses,
          speech_metrics: data.speech_metrics || prev.speech_metrics,
        };
      });

      setPerQuestionAudioMeta((prev) => ({
        ...prev,
        [String(questionIdx)]: {
          transcription_status: data.transcription_status,
          audio_transcript: data.audio_transcript,
          audio_duration_seconds: data.audio_duration_seconds,
          filler_analysis: data.filler_analysis,
          speaking_pace: data.speech_metrics?.per_question?.[String(questionIdx)]?.speaking_pace,
          pronunciation: { status: data.pronunciation_status || "unavailable" },
        },
      }));
    } catch (err) {
      if (err?.name === "CanceledError" || err?.name === "AbortError" || err?.code === "ERR_CANCELED") {
        return;
      }
      setAudioStatusMsg("");
      setAudioErrorMsg(
        err.message || "Could not upload or transcribe audio. Your typed answer is safe."
      );
    } finally {
      setUploadingAudio(false);
      if (audioAbortRef.current === controller) {
        audioAbortRef.current = null;
      }
    }
  };

  const stopAudioRecording = (discard = false) => {
    discardRecordingOnStopRef.current = discard;
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current);
      recordingTimerRef.current = null;
    }
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        // Ignore
      }
    }
    setIsRecording(false);
  };

  const startAudioRecording = async () => {
    if (!activeSession || !consentActiveRef.current || uploadingAudio) return;
    setAudioErrorMsg("");
    setAudioStatusMsg("");

    const option = getSupportedAudioOption();
    if (!option) {
      setAudioErrorMsg("Audio recording is not supported in this browser. You can type your answer.");
      return;
    }

    let micStream = null;
    try {
      const existingAudioTracks = streamRef.current
        ?.getAudioTracks()
        .filter((t) => t.readyState === "live" && t.enabled);

      if (existingAudioTracks && existingAudioTracks.length > 0) {
        micStream = new MediaStream(existingAudioTracks);
      } else if (navigator.mediaDevices?.getUserMedia) {
        const freshStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioStreamRef.current = freshStream;
        micStream = freshStream;
        setMicActive(true);
      } else {
        setAudioErrorMsg("Microphone access is not available in this browser.");
        return;
      }
    } catch {
      setAudioErrorMsg(
        "Microphone permission was denied. Enable microphone access or type your answer below."
      );
      setMicActive(false);
      return;
    }

    try {
      const recorder = option.mimeType
        ? new window.MediaRecorder(micStream, { mimeType: option.mimeType })
        : new window.MediaRecorder(micStream);

      mediaRecorderRef.current = recorder;
      recordedChunksRef.current = [];
      recordingDurationRef.current = 0;
      recordingQuestionRef.current = currentIndex;
      discardRecordingOnStopRef.current = false;

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          recordedChunksRef.current.push(ev.data);
        }
      };

      recorder.onerror = () => {
        stopAudioRecording(true);
        setAudioErrorMsg("Audio recording failed unexpectedly. Please retry or type your answer.");
      };

      recorder.onstop = () => {
        const shouldDiscard = discardRecordingOnStopRef.current || !consentActiveRef.current;
        const chunks = recordedChunksRef.current;
        const recordedSec = recordingDurationRef.current;
        const targetQuestionIdx = recordingQuestionRef.current;

        recordedChunksRef.current = [];
        if (audioStreamRef.current) {
          audioStreamRef.current.getTracks().forEach((t) => t.stop());
          audioStreamRef.current = null;
        }

        if (shouldDiscard) {
          return;
        }

        const mimeUsed = recorder.mimeType || option.mimeType || "audio/webm";
        const audioBlob = new Blob(chunks, { type: mimeUsed });
        uploadRecordedAudio(audioBlob, targetQuestionIdx, recordedSec, option.ext);
      };

      recorder.start(1000);
      setIsRecording(true);
      setRecordingSeconds(0);

      recordingTimerRef.current = setInterval(() => {
        recordingDurationRef.current += 1;
        setRecordingSeconds(recordingDurationRef.current);
        if (recordingDurationRef.current >= MAX_AUDIO_DURATION_SECONDS) {
          stopAudioRecording(false);
        }
      }, 1000);
    } catch {
      setAudioErrorMsg("Could not start audio recording. Please type your response below.");
      setIsRecording(false);
    }
  };

  // 4. Start New Interview Session
  const handleStartInterview = async () => {
    setErrorMsg("");
    setGenerating(true);

    const effectiveRole = jobRole === "Other / Custom Role" ? (customRole.trim() || "Software Engineer") : jobRole;

    try {
      const res = await candidateApi.generateInterview({
        job_role: effectiveRole,
        category,
        difficulty,
        question_count: questionCount,
        resume_id: selectedResumeId || null,
      });

      const newSession = res.data;
      teardownAllMonitoring();
      setActiveSession(newSession);
      setCurrentIndex(0);
      setCurrentAnswer(newSession.responses?.[0]?.answer || "");
      setSessionSeconds(0);
      setQuestionSeconds(0);
      setMonitoringConsent(Boolean(newSession.monitoring_consent));
      consentActiveRef.current = Boolean(newSession.monitoring_consent);
      setMonitoringStatus(newSession.monitoring_status || "not_started");
      setWrittenOnlyChosen(false);
      setPerQuestionAudioMeta({});
      setVisionLastFrame(null);
      setVisionStatus("unavailable");
      setAudioStatusMsg("");
      setAudioErrorMsg("");
      setVisionErrorMsg("");
      setSearchParams({ session_id: newSession.id });
    } catch (err) {
      setErrorMsg(err.message || "Failed to generate interview questions. Please try again.");
    } finally {
      setGenerating(false);
    }
  };

  // 5. Save Current Answer
  const saveCurrentAnswer = async (textToSave, index = currentIndex) => {
    if (!activeSession) return { ok: true };
    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
      autoSaveTimerRef.current = null;
    }
    setSaveStatus("saving");
    try {
      const res = await candidateApi.saveAnswer(activeSession.id, {
        question_index: index,
        answer: textToSave,
        duration_seconds: sessionSeconds,
      });
      setActiveSession(res.data);
      setSaveStatus("saved");
      return { ok: true, data: res.data };
    } catch (err) {
      setSaveStatus("unsaved");
      return { ok: false, error: err?.message || "Could not save your current answer." };
    }
  };

  const handleAnswerChange = (e) => {
    const text = e.target.value;
    setCurrentAnswer(text);
    setSaveStatus("unsaved");

    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
    }
    autoSaveTimerRef.current = setTimeout(() => {
      saveCurrentAnswer(text, currentIndex);
    }, 1500);
  };

  // 6. Navigation
  const navigateToQuestion = async (targetIndex) => {
    if (!activeSession || targetIndex === currentIndex) return;
    if (isRecording) {
      stopAudioRecording(false);
    }
    // Save current before switching
    await saveCurrentAnswer(currentAnswer, currentIndex);
    setCurrentIndex(targetIndex);
    const existing = activeSession.responses?.[targetIndex]?.answer || "";
    setCurrentAnswer(existing);
    setQuestionSeconds(0);
    setShowGuidance(false);
    setAudioStatusMsg("");
    setAudioErrorMsg("");
  };

  const handleNext = () => {
    if (currentIndex < (activeSession?.questions?.length || 0) - 1) {
      navigateToQuestion(currentIndex + 1);
    }
  };

  const handlePrev = () => {
    if (currentIndex > 0) {
      navigateToQuestion(currentIndex - 1);
    }
  };

  // 7. Submit Interview
  const handleOpenReviewModal = async () => {
    if (isRecording) {
      stopAudioRecording(false);
    }
    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
      autoSaveTimerRef.current = null;
    }
    if (
      activeSession &&
      (saveStatus === "unsaved" ||
        currentAnswer !== (activeSession.responses?.[currentIndex]?.answer || ""))
    ) {
      await saveCurrentAnswer(currentAnswer, currentIndex);
    }
    setSubmitModalOpen(true);
  };

  const handleSubmitInterview = async () => {
    if (!activeSession || submitting) return;
    setSubmitting(true);
    setErrorMsg("");
    teardownAllMonitoring();

    const savedAnswer = activeSession.responses?.[currentIndex]?.answer || "";
    if (saveStatus === "unsaved" || currentAnswer !== savedAnswer) {
      const flushRes = await saveCurrentAnswer(currentAnswer, currentIndex);
      if (!flushRes.ok) {
        setErrorMsg(flushRes.error || "Could not save your latest response before submitting. Please try again.");
        setSubmitting(false);
        return;
      }
    }

    try {
      const res = await candidateApi.submitInterview(activeSession.id, {
        duration_seconds: sessionSeconds,
      });
      navigate(`/app/report?id=${res.data.id}`);
    } catch (err) {
      // Recover cleanly if server already committed completion while response timed out/dropped
      try {
        const check = await candidateApi.getInterview(activeSession.id);
        if (check?.data?.status === "completed") {
          navigate(`/app/report?id=${check.data.id}`);
          return;
        }
      } catch {
        // Ignore follow-up check failure; surface original submit error cleanly
      }
      setErrorMsg(err.message || "Failed to submit interview. Your saved responses are preserved—please retry.");
      setSubmitting(false);
    }
  };

  const formatTimer = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  if (initLoading) {
    return (
      <div className="py-24 text-center text-xs text-slate-500">
        Loading interview workspace...
      </div>
    );
  }

  // =========================================================================
  // VIEW 1: INTERVIEW SETUP & LAUNCHER
  // =========================================================================
  if (!activeSession) {
    const activeResume = resumes.find((r) => r.id === selectedResumeId) || resumes[0];

    return (
      <div className="max-w-4xl mx-auto">
        <PageHeading
          eyebrow="AI-POWERED PREPARATION ENGINE"
          title="Personalized Mock Interview"
          description="Configure your practice interview session. Questions are dynamically generated based on your uploaded resume skills, target job role, and technical competencies."
        />

        {demoMode && (
          <div
            className="mb-5 px-3.5 py-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2"
            data-testid="interview-setup-fictional-notice"
          >
            <Info size={14} className="text-slate-500 flex-shrink-0 mt-0.5" />
            <span>
              <strong className="font-semibold text-slate-800">Fictional data restriction:</strong> Use non-personal roles and avoid real personal or confidential employer information.
            </span>
          </div>
        )}

        {errorMsg && (
          <div className="mb-6 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center justify-between border border-red-200">
            <div className="flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{errorMsg}</span>
            </div>
            <button onClick={() => setErrorMsg("")} className="text-red-700 font-bold hover:underline">
              Dismiss
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Configuration Panel */}
          <div className="lg:col-span-2 space-y-6">
            <div className="panel p-6 bg-white border border-slate-200">
              <SectionTitle
                title="Interview Specifications"
                subtitle="Tailor the evaluation domain, target job role, and difficulty"
              />

              {/* Job Role Selection */}
              <div className="mb-5">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                  Target Job Role
                </label>
                <select
                  value={jobRole}
                  onChange={(e) => setJobRole(e.target.value)}
                  className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-800 outline-none focus:border-indigo-600"
                >
                  {STANDARD_ROLES.map((role) => (
                    <option key={role} value={role}>
                      {role}
                    </option>
                  ))}
                </select>

                {jobRole === "Other / Custom Role" && (
                  <input
                    type="text"
                    value={customRole}
                    onChange={(e) => setCustomRole(e.target.value)}
                    placeholder="Enter custom job role (e.g. DevOps Engineer, Security Specialist)..."
                    className="w-full h-10 px-3 mt-2 border border-slate-300 rounded-lg text-xs outline-none focus:border-indigo-600"
                  />
                )}
              </div>

              {/* Track / Category */}
              <div className="mb-5">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                  Interview Track
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {["Technical", "Behavioral", "HR", "Mixed"].map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setCategory(cat)}
                      className={`py-2.5 px-3 rounded-lg text-xs font-semibold border transition-all text-center ${category === cat
                        ? "bg-indigo-50 border-indigo-600 text-indigo-700 shadow-sm"
                        : "bg-white border-slate-200 text-slate-600 hover:border-slate-300"
                        }`}
                    >
                      {cat}
                    </button>
                  ))}
                </div>
              </div>

              {/* Difficulty & Question Count */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                    Difficulty Level
                  </label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-800 outline-none focus:border-indigo-600"
                  >
                    <option value="Beginner">Beginner (Foundations)</option>
                    <option value="Intermediate">Intermediate (Real-world)</option>
                    <option value="Advanced">Advanced (Architecture & Edge Cases)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                    Number of Questions
                  </label>
                  <div className="flex items-center gap-2">
                    {[3, 5, 10, 15].map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        onClick={() => setQuestionCount(cnt)}
                        className={`flex-1 h-10 rounded-lg text-xs font-bold border transition-all ${questionCount === cnt
                          ? "bg-indigo-600 text-white border-indigo-600"
                          : "bg-white text-slate-700 border-slate-200 hover:border-slate-300"
                          }`}
                      >
                        {cnt}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Start Button */}
              <button
                type="button"
                onClick={handleStartInterview}
                disabled={generating}
                className="w-full btn-brand py-3 text-sm justify-center mt-3 shadow-md"
              >
                <Sparkles size={16} className={generating ? "animate-spin" : ""} />
                <span>{generating ? "Synthesizing AI Questions..." : "Start AI Interview"}</span>
              </button>
            </div>
          </div>

          {/* Right Column: Resume Grounding & Devices */}
          <div className="space-y-6">
            {/* Resume Personalization Grounding Card */}
            <div className="panel p-5 bg-white border border-slate-200">
              <div className="flex items-center gap-2 text-indigo-700 text-xs font-bold uppercase tracking-wider mb-3">
                <FileText size={15} />
                <span>Resume Grounding</span>
              </div>

              {activeResume ? (
                <div>
                  <div className="flex items-center gap-2 mb-2">
                    <CheckCircle2 size={16} className="text-emerald-600 flex-shrink-0" />
                    <span className="font-bold text-xs text-slate-900 truncate">
                      {activeResume.filename}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 leading-relaxed mb-3">
                    Your questions will be personalized against your extracted skills:
                  </p>
                  <div className="flex flex-wrap gap-1 mb-3">
                    {activeResume.extracted_skills?.slice(0, 6).map((sk) => (
                      <Badge key={sk} variant="slate">
                        {sk}
                      </Badge>
                    ))}
                    {(activeResume.extracted_skills?.length || 0) > 6 && (
                      <span className="text-[10px] text-slate-400 self-center">
                        +{activeResume.extracted_skills.length - 6} more
                      </span>
                    )}
                  </div>
                  <Link
                    to="/app/resume"
                    className="text-xs text-indigo-700 font-semibold hover:underline inline-flex items-center gap-1"
                  >
                    <span>Manage resume</span>
                    <ArrowRight size={12} />
                  </Link>
                </div>
              ) : (
                <div>
                  <p className="text-xs text-slate-500 leading-relaxed mb-3">
                    No resume uploaded. Standard domain questions will be generated. Upload your resume for deep personalization.
                  </p>
                  <Link to="/app/resume" className="btn-secondary text-xs w-full justify-center">
                    Upload Resume
                  </Link>
                </div>
              )}
            </div>

            {/* Media Device Check Card */}
            <div className="panel p-5 bg-white border border-slate-200">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Camera & Microphone Test
                </span>
                <Badge variant={cameraActive ? "green" : "slate"}>
                  {cameraActive ? "Live" : "Inactive"}
                </Badge>
              </div>
              <p className="text-[11px] text-slate-500 mb-3 leading-relaxed">
                Optional local hardware check. Audio and camera monitoring only start inside the interview after your explicit consent.
              </p>

              <div className="aspect-video bg-slate-900 rounded-lg overflow-hidden relative flex items-center justify-center mb-3">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${cameraActive ? "block" : "hidden"}`}
                />
                {!cameraActive && (
                  <div className="text-center text-slate-500 p-4">
                    <VideoOff size={28} className="mx-auto mb-1 opacity-50" />
                    <span className="text-[11px] block">Camera preview off</span>
                  </div>
                )}
              </div>

              {deviceError && (
                <p className="text-[11px] text-amber-700 mb-2 leading-relaxed">{deviceError}</p>
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={toggleCamera}
                  className="btn-secondary text-xs flex-1 justify-center"
                >
                  {cameraActive ? <Video size={13} /> : <VideoOff size={13} />}
                  <span>{cameraActive ? "Cam On" : "Cam Off"}</span>
                </button>
                <button
                  type="button"
                  onClick={toggleMic}
                  className="btn-secondary text-xs flex-1 justify-center"
                >
                  {micActive ? <Mic size={13} /> : <MicOff size={13} />}
                  <span>{micActive ? "Mic On" : "Mic Off"}</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // VIEW 2: INTERACTIVE INTERVIEW ROOM
  // =========================================================================
  const questions = activeSession.questions || [];
  const currentQ = questions[currentIndex] || {};
  const totalQuestions = questions.length;
  const currentResp = activeSession.responses?.[currentIndex] || {};
  const currentTranscript = currentResp.audio_transcript || "";
  const currentAudioMeta =
    perQuestionAudioMeta[String(currentIndex)] ||
    activeSession.speech_metrics?.per_question?.[String(currentIndex)] ||
    null;

  const answeredCount = (activeSession.responses || []).filter((r) =>
    hasAnyQuestionResponse(r)
  ).length;

  const totalVisionFrames = activeSession.vision_metrics?.total_frames || 0;
  const validVisionFrames = activeSession.vision_metrics?.valid_observation_frames || 0;
  const lastFrameLabel = visionLastFrame?.frame_status
    ? formatStatus(visionLastFrame.frame_status)
    : activeSession.vision_metrics?.last_frame_status
      ? formatStatus(activeSession.vision_metrics.last_frame_status)
      : null;

  return (
    <div className="max-w-5xl mx-auto">
      {/* Top Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6 pb-4 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-700">
              Active Interview Session
            </span>
            <span className="text-slate-300">•</span>
            <Badge variant="purple">{activeSession.job_role}</Badge>
            <Badge variant="slate">{activeSession.category}</Badge>
            <Badge variant="blue">{activeSession.difficulty}</Badge>
          </div>
          <h1 className="text-lg font-bold text-slate-900 tracking-tight">
            Question {currentIndex + 1} of {totalQuestions}
          </h1>
        </div>

        {/* Timers & Control Actions */}
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 rounded-lg text-xs font-mono font-bold text-slate-700">
            <Clock size={14} className="text-slate-500" />
            <span>{formatTimer(sessionSeconds)}</span>
          </div>

          <button
            type="button"
            onClick={async () => {
              teardownAllMonitoring();
              await saveCurrentAnswer(currentAnswer, currentIndex);
              navigate("/app");
            }}
            className="btn-secondary text-xs"
            title="Leave and resume later from candidate dashboard"
          >
            <LogOut size={13} />
            <span>Leave & Resume Later</span>
          </button>

          <button
            type="button"
            onClick={handleOpenReviewModal}
            className="btn-brand text-xs"
          >
            <Send size={13} />
            <span>Submit Interview</span>
          </button>
        </div>
      </div>

      {/* Monitoring Privacy Consent & Revocation Controls */}
      {!monitoringConsent && monitoringStatus !== "revoked" && !writtenOnlyChosen ? (
        <div
          className="panel mb-6 border-indigo-200 bg-indigo-50/60 p-5"
          data-testid="monitoring-consent-panel"
        >
          <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
            <div className="space-y-2 max-w-2xl">
              <div className="flex items-center gap-2 text-indigo-900 text-xs font-bold uppercase tracking-wider">
                <ShieldCheck size={16} className="text-indigo-600" />
                <span>Audio & Camera Monitoring Consent (Optional)</span>
              </div>
              <p className="text-xs text-slate-700 leading-relaxed">
                With your permission, SmartHire AI analyzes spoken delivery and camera presentation
                alongside your written answers:
              </p>
              <ul className="text-xs text-slate-600 space-y-1 list-disc pl-4 leading-relaxed">
                <li>
                  <strong>Microphone audio:</strong> Recorded per question when you press Record to
                  transcribe speech, count hesitation fillers, and estimate speaking pace. Recordings
                  are discarded after transcription.
                </li>
                <li>
                  <strong>Camera sampling:</strong> Still frames are sampled every 3 seconds in memory
                  to evaluate lighting, face visibility, camera eye-contact alignment, and observable
                  facial presentation signals. Raw frames are never saved to browser storage or disk.
                </li>
              </ul>
              <p className="text-[11px] text-slate-500">
                You can revoke consent at any time without losing your typed answers.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row md:flex-col gap-2 flex-shrink-0">
              <button
                type="button"
                onClick={handleGrantConsent}
                disabled={consentLoading}
                className="btn-brand text-xs whitespace-nowrap justify-center"
              >
                <ShieldCheck size={14} />
                <span>
                  {consentLoading ? "Enabling..." : "Enable Audio & Video Monitoring"}
                </span>
              </button>
              <button
                type="button"
                onClick={handleContinueWrittenOnly}
                disabled={consentLoading}
                className="btn-secondary text-xs whitespace-nowrap justify-center"
              >
                <span>Continue in Written-Only Mode</span>
              </button>
            </div>
          </div>
        </div>
      ) : monitoringConsent ? (
        <div
          className="mb-6 p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/70 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          data-testid="monitoring-active-banner"
        >
          <div className="flex items-center gap-2.5 text-xs text-emerald-900">
            <ShieldCheck size={16} className="text-emerald-600 flex-shrink-0" />
            <span>
              <strong>Monitoring active:</strong> Spoken recordings and 3-second camera checks are
              enabled with your consent. Typed answers remain independent.
            </span>
          </div>
          <button
            type="button"
            onClick={handleRevokeConsent}
            className="btn-danger text-xs py-1.5 px-3 whitespace-nowrap self-start sm:self-center"
          >
            <ShieldOff size={13} />
            <span>Revoke Consent & Stop Monitoring</span>
          </button>
        </div>
      ) : (
        <div
          className="mb-6 p-3.5 rounded-xl border border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          data-testid="monitoring-stopped-banner"
        >
          <div className="flex items-center gap-2.5 text-xs text-slate-700">
            <ShieldOff size={16} className="text-slate-500 flex-shrink-0" />
            <span>
              {monitoringStatus === "revoked" ? (
                <>
                  <strong>Monitoring stopped:</strong> Consent was revoked. Continuing in
                  written-only mode with all typed answers preserved.
                </>
              ) : (
                <>
                  <strong>Written-only mode:</strong> Audio and camera monitoring are disabled.
                </>
              )}
            </span>
          </div>
          <button
            type="button"
            onClick={handleGrantConsent}
            disabled={consentLoading}
            className="btn-secondary text-xs py-1.5 px-3 whitespace-nowrap self-start sm:self-center"
          >
            <ShieldCheck size={13} />
            <span>{consentLoading ? "Enabling..." : "Enable Monitoring"}</span>
          </button>
        </div>
      )}

      {/* Progress Bar & Question Palette */}
      <div className="mb-6">
        <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
          <span>{answeredCount} of {totalQuestions} questions answered</span>
          <span>{Math.round((answeredCount / totalQuestions) * 100)}% Complete</span>
        </div>
        <div className="w-full bg-slate-200 rounded-full h-2 mb-4 overflow-hidden">
          <div
            className="bg-indigo-600 h-2 rounded-full transition-all duration-300"
            style={{ width: `${(answeredCount / totalQuestions) * 100}%` }}
          />
        </div>

        {/* Clickable Question Number Palette */}
        <div className="flex flex-wrap items-center gap-2">
          {questions.map((q, idx) => {
            const hasAnswer = hasAnyQuestionResponse(activeSession.responses?.[idx]);
            const isCurrent = idx === currentIndex;
            return (
              <button
                key={idx}
                type="button"
                onClick={() => navigateToQuestion(idx)}
                className={`w-8 h-8 rounded-lg text-xs font-bold transition-all flex items-center justify-center ${isCurrent
                  ? "bg-indigo-600 text-white shadow-md ring-2 ring-indigo-200"
                  : hasAnswer
                    ? "bg-emerald-100 text-emerald-800 hover:bg-emerald-200"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
              >
                {idx + 1}
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Interview Card Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Question & Response Editor */}
        <div className="lg:col-span-2 space-y-5">
          {/* Question Card */}
          <div className="panel p-6 bg-white border border-slate-200">
            <div className="flex items-center justify-between gap-2 mb-3">
              <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                Topic: {currentQ.related_skill_or_topic || activeSession.job_role}
              </span>
              <span className="text-xs text-slate-400">
                Paced: {formatTimer(questionSeconds)}
              </span>
            </div>

            <h2 className="text-base font-bold text-slate-900 leading-relaxed mb-4">
              {currentQ.question_text}
            </h2>

            {/* Evaluation Guidance Accordion */}
            {currentQ.evaluation_guidance && (
              <div className="border border-slate-100 rounded-lg overflow-hidden bg-slate-50/70">
                <button
                  type="button"
                  onClick={() => setShowGuidance(!showGuidance)}
                  className="w-full p-2.5 text-xs text-slate-600 font-semibold flex items-center justify-between hover:bg-slate-100/70 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <HelpCircle size={13} className="text-slate-400" />
                    <span>Evaluation guidance for this question</span>
                  </div>
                  {showGuidance ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                {showGuidance && (
                  <div className="p-3 text-xs text-slate-600 border-t border-slate-200/60 leading-relaxed bg-white">
                    {currentQ.evaluation_guidance}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Answer Input Area */}
          <div className="panel p-6 bg-white border border-slate-200">
            {demoMode && (
              <div
                className="mb-3 px-3 py-2 rounded-lg bg-slate-50 border border-slate-200 text-[11px] text-slate-600 flex items-center gap-2"
                data-testid="interview-input-fictional-notice"
              >
                <Info size={13} className="text-slate-500 flex-shrink-0" />
                <span>
                  <strong className="font-semibold text-slate-700">Fictional data only:</strong> Do not include real personal or confidential details in typed answers or recordings.
                </span>
              </div>
            )}
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Your Response
              </label>
              <div className="flex items-center gap-2 text-xs">
                {saveStatus === "saving" && (
                  <span className="text-indigo-600 flex items-center gap-1">
                    <Clock size={12} className="animate-spin" />
                    <span>Saving...</span>
                  </span>
                )}
                {saveStatus === "saved" && (
                  <span className="text-emerald-700 flex items-center gap-1">
                    <Check size={12} />
                    <span>Answer saved</span>
                  </span>
                )}
                {saveStatus === "unsaved" && (
                  <span className="text-amber-700">Unsaved changes</span>
                )}
              </div>
            </div>

            <textarea
              rows={8}
              value={currentAnswer}
              onChange={handleAnswerChange}
              placeholder="Type your structured answer here. Speak to key architectural tradeoffs, code design, problem breakdown, or relevant real-world project experience..."
              className="w-full p-3.5 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-800 leading-relaxed outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600"
            />

            <div className="flex items-center justify-between mt-3 text-xs text-slate-400">
              <span>{currentAnswer.trim().split(/\s+/).filter(Boolean).length} words typed</span>
              <button
                type="button"
                onClick={() => saveCurrentAnswer(currentAnswer, currentIndex)}
                className="btn-secondary text-xs text-slate-700"
              >
                <Save size={12} />
                <span>Save Now</span>
              </button>
            </div>
          </div>

          {/* Spoken Audio Recording & Separate Transcript Preview */}
          <div
            className="panel p-5 bg-white border border-slate-200 space-y-3"
            data-testid="spoken-response-panel"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                    Spoken Response & Transcript
                  </span>
                  <Badge
                    variant={
                      isRecording
                        ? "red"
                        : uploadingAudio
                          ? "blue"
                          : currentTranscript
                            ? "green"
                            : "slate"
                    }
                  >
                    {isRecording
                      ? "Recording"
                      : uploadingAudio
                        ? "Transcribing"
                        : currentTranscript
                          ? "Transcribed"
                          : monitoringConsent
                            ? "Ready"
                            : "Consent required"}
                  </Badge>
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Saved separately from your typed answer so neither overwrites the other.
                </p>
              </div>

              <div className="flex items-center gap-2 flex-shrink-0">
                {isRecording ? (
                  <button
                    type="button"
                    onClick={() => stopAudioRecording(false)}
                    className="btn-danger text-xs"
                  >
                    <Square size={12} />
                    <span>Stop & Transcribe ({formatTimer(recordingSeconds)} / 05:00)</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={startAudioRecording}
                    disabled={!monitoringConsent || uploadingAudio}
                    className="btn-secondary text-xs"
                  >
                    {uploadingAudio ? (
                      <Loader2 size={13} className="animate-spin text-indigo-600" />
                    ) : (
                      <Mic size={13} className={monitoringConsent ? "text-indigo-600" : ""} />
                    )}
                    <span>
                      {uploadingAudio
                        ? "Processing Audio..."
                        : currentTranscript
                          ? "Re-record Spoken Answer"
                          : "Record Spoken Answer"}
                    </span>
                  </button>
                )}
              </div>
            </div>

            {isRecording && (
              <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800 flex items-center gap-2">
                <Radio size={14} className="animate-pulse text-red-600 flex-shrink-0" />
                <span>
                  Microphone recording active ({formatTimer(recordingSeconds)}). Speak clearly; max
                  5 minutes / 15 MB per answer.
                </span>
              </div>
            )}

            {audioStatusMsg && !audioErrorMsg && (
              <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                <CheckCircle2 size={14} className="text-emerald-600 flex-shrink-0" />
                <span>{audioStatusMsg}</span>
              </div>
            )}

            {audioErrorMsg && (
              <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 flex items-center gap-2">
                <AlertCircle size={14} className="text-amber-600 flex-shrink-0" />
                <span>{audioErrorMsg}</span>
              </div>
            )}

            {currentTranscript ? (
              <div
                className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2"
                data-testid="transcript-preview-box"
              >
                <div className="flex items-center justify-between flex-wrap gap-2 text-[11px] text-slate-500">
                  <span className="font-semibold text-slate-700">Transcribed Speech</span>
                  <div className="flex items-center gap-2">
                    {currentResp.audio_duration_seconds > 0 && (
                      <span>{currentResp.audio_duration_seconds}s recorded</span>
                    )}
                    {currentAudioMeta?.filler_analysis && (
                      <span>• {currentAudioMeta.filler_analysis.total_fillers} filler(s)</span>
                    )}
                    {currentAudioMeta?.speaking_pace?.wpm && (
                      <span>• {currentAudioMeta.speaking_pace.wpm} WPM</span>
                    )}
                  </div>
                </div>
                <p className="text-xs text-slate-800 leading-relaxed whitespace-pre-wrap">
                  {currentTranscript}
                </p>
                <p className="text-[10px] text-slate-400">
                  Pronunciation scoring: Unavailable with current speech service.
                </p>
              </div>
            ) : (
              <p className="text-[11px] text-slate-400 italic">
                {monitoringConsent
                  ? "No spoken recording for this question yet. Record above or rely on your typed response."
                  : "Enable monitoring consent above to record spoken answers, or type your response in the editor."}
              </p>
            )}
          </div>

          {/* Navigation Controls */}
          <div className="flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={handlePrev}
              disabled={currentIndex === 0}
              className="btn-secondary text-xs"
            >
              <ArrowLeft size={14} />
              <span>Previous Question</span>
            </button>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleOpenReviewModal}
                className="btn-secondary text-xs"
              >
                <span>Review All ({answeredCount}/{totalQuestions})</span>
              </button>

              {currentIndex < totalQuestions - 1 ? (
                <button
                  type="button"
                  onClick={handleNext}
                  className="btn-primary text-xs"
                >
                  <span>Next Question</span>
                  <ArrowRight size={14} />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleOpenReviewModal}
                  className="btn-brand text-xs"
                >
                  <span>Final Review & Submit</span>
                  <Send size={14} />
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Right Col: Media & Progress summary */}
        <div className="space-y-5">
          {/* Camera & Visual Telemetry Box */}
          <div className="panel p-4 bg-white border border-slate-200">
            <div className="flex items-center justify-between mb-2.5">
              <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Camera & Presentation
              </span>
              <Badge
                variant={
                  visionStatus === "sampling" && monitoringConsent && cameraActive
                    ? "green"
                    : visionStatus === "failed"
                      ? "amber"
                      : "slate"
                }
              >
                {visionStatus === "sampling" && monitoringConsent && cameraActive
                  ? "Sampling active"
                  : monitoringStatus === "revoked"
                    ? "Stopped"
                    : cameraActive && monitoringConsent
                      ? "Live"
                      : "Unavailable"}
              </Badge>
            </div>

            <div className="aspect-video bg-slate-900 rounded-lg overflow-hidden relative flex items-center justify-center mb-3">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${cameraActive && monitoringConsent ? "block" : "hidden"
                  }`}
              />
              {(!cameraActive || !monitoringConsent) && (
                <div className="text-center text-slate-500 p-2">
                  <VideoOff size={24} className="mx-auto mb-1 opacity-50" />
                  <span className="text-[10px] block">
                    {monitoringConsent ? "Camera paused" : "Monitoring not active"}
                  </span>
                </div>
              )}
            </div>

            {deviceError && (
              <p className="text-[11px] text-amber-700 mb-2 leading-relaxed">{deviceError}</p>
            )}
            {visionErrorMsg && monitoringConsent && (
              <p className="text-[11px] text-amber-700 mb-2 leading-relaxed">{visionErrorMsg}</p>
            )}

            <div className="flex items-center gap-2 mb-3">
              <button
                type="button"
                onClick={toggleCamera}
                disabled={!monitoringConsent}
                className="btn-secondary text-xs flex-1 justify-center py-1.5"
              >
                {cameraActive ? <Video size={12} /> : <VideoOff size={12} />}
                <span>{cameraActive ? "Pause Cam" : "Enable Cam"}</span>
              </button>
              <button
                type="button"
                onClick={toggleMic}
                disabled={!monitoringConsent}
                className="btn-secondary text-xs flex-1 justify-center py-1.5"
              >
                {micActive ? <Mic size={12} /> : <MicOff size={12} />}
                <span>{micActive ? "Mute Mic" : "Enable Mic"}</span>
              </button>
            </div>

            <div
              className="p-2.5 rounded-lg bg-slate-50 border border-slate-100 space-y-1.5 text-[11px]"
              data-testid="vision-status-box"
            >
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1">
                  <Eye size={12} className="text-slate-400" />
                  <span>Frame Check</span>
                </span>
                <span className="font-semibold text-slate-800">
                  {lastFrameLabel || (monitoringConsent && cameraActive ? "Warming up..." : "Unavailable")}
                </span>
              </div>
              <div className="flex items-center justify-between text-slate-500">
                <span>Valid Observations</span>
                <span>
                  {validVisionFrames} / {totalVisionFrames}
                </span>
              </div>
            </div>
          </div>

          {/* Quick Summary Panel */}
          <div className="panel p-5 bg-white border border-slate-200">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
              Session Overview
            </h4>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Track</span>
                <span className="font-semibold text-slate-800">{activeSession.category}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Difficulty</span>
                <span className="font-semibold text-slate-800">{activeSession.difficulty}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Questions Answered</span>
                <span className="font-semibold text-slate-800">
                  {answeredCount} / {totalQuestions}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Status</span>
                <span className="text-emerald-700 font-semibold">Progress saved</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Submit Confirmation Modal */}
      <Modal
        isOpen={submitModalOpen}
        onClose={() => !submitting && setSubmitModalOpen(false)}
        title="Final Review & Submit Interview"
        description="Review all questions and responses before submitting for AI assessment."
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          {/* Quick Metrics Bar */}
          <div className="grid grid-cols-4 gap-2 text-center p-3 bg-slate-50 border border-slate-200 rounded-lg">
            <div>
              <span className="text-[10px] text-slate-500 block uppercase font-bold">Total</span>
              <span className="text-sm font-bold text-slate-800">{totalQuestions}</span>
            </div>
            <div>
              <span className="text-[10px] text-emerald-700 block uppercase font-bold">Answered</span>
              <span className="text-sm font-bold text-emerald-700">{answeredCount}</span>
            </div>
            <div>
              <span className="text-[10px] text-amber-700 block uppercase font-bold">Unanswered</span>
              <span className="text-sm font-bold text-amber-700">{totalQuestions - answeredCount}</span>
            </div>
            <div>
              <span className="text-[10px] text-slate-500 block uppercase font-bold">Time Spent</span>
              <span className="text-sm font-bold text-slate-700">{formatTimer(sessionSeconds)}</span>
            </div>
          </div>

          {/* Status Alert Banner */}
          {answeredCount < totalQuestions ? (
            <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg flex items-start gap-2.5">
              <AlertCircle size={16} className="text-amber-600 mt-0.5 flex-shrink-0" />
              <div className="text-xs text-amber-800 leading-relaxed">
                <strong>Attention:</strong> {totalQuestions - answeredCount} question(s) remain unanswered. Unanswered questions will receive <strong>0 points</strong> in your evaluation. You can click <strong>Edit</strong> on any question below to complete your response, or proceed to submit.
              </div>
            </div>
          ) : (
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg flex items-start gap-2.5">
              <CheckCircle2 size={16} className="text-emerald-600 mt-0.5 flex-shrink-0" />
              <div className="text-xs text-emerald-800 leading-relaxed">
                <strong>All {totalQuestions} questions answered!</strong> Your answers are saved and ready for automated evaluation against industry standards.
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-center justify-between">
              <span>{errorMsg}</span>
              <button onClick={() => setErrorMsg("")} className="font-bold underline text-red-800">Dismiss</button>
            </div>
          )}

          {/* Question-by-Question Review List */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                Question Checklist & Answer Preview
              </span>
              <span className="text-[11px] text-slate-500">
                Click Edit to jump back to any question
              </span>
            </div>

            <div className="max-h-72 overflow-y-auto space-y-2.5 pr-1 border border-slate-200 rounded-lg p-2.5 bg-slate-50/50">
              {activeSession.questions?.map((q, idx) => {
                const resp = activeSession.responses?.[idx];
                const typedAns = (resp?.answer || "").trim();
                const spokenAns = (resp?.audio_transcript || "").trim();
                const isAnswered = Boolean(typedAns || spokenAns);

                return (
                  <div
                    key={q.id || idx}
                    className={`p-3 rounded-lg border text-xs transition-all ${isAnswered
                      ? "bg-white border-slate-200"
                      : "bg-amber-50/50 border-amber-200"
                      }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="font-bold text-slate-800">Q{idx + 1}.</span>
                        <Badge variant="slate">{q.category || activeSession.category}</Badge>
                        {q.related_skill_or_topic && (
                          <span className="text-[11px] text-slate-500 font-medium">
                            • {q.related_skill_or_topic}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={isAnswered ? "green" : "amber"}>
                          {typedAns && spokenAns
                            ? "Typed + Spoken"
                            : spokenAns
                              ? "Spoken"
                              : typedAns
                                ? "Typed"
                                : "Unanswered"}
                        </Badge>
                        <button
                          type="button"
                          onClick={() => {
                            setSubmitModalOpen(false);
                            navigateToQuestion(idx);
                          }}
                          disabled={submitting}
                          className="px-2 py-1 text-[11px] font-semibold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded border border-indigo-200 flex items-center gap-1 transition-colors"
                        >
                          <span>Edit</span>
                          <ChevronRight size={12} />
                        </button>
                      </div>
                    </div>

                    <p className="font-medium text-slate-800 text-xs mb-2">
                      {q.question_text || q.question}
                    </p>

                    {isAnswered ? (
                      <div className="space-y-1.5">
                        {typedAns && (
                          <div className="bg-slate-50 p-2 rounded text-[11px] text-slate-600 border border-slate-100 line-clamp-3 whitespace-pre-wrap">
                            <span className="font-semibold text-slate-700">Typed: </span>
                            {typedAns}
                          </div>
                        )}
                        {spokenAns && (
                          <div className="bg-indigo-50/40 p-2 rounded text-[11px] text-slate-600 border border-indigo-100 line-clamp-3 whitespace-pre-wrap">
                            <span className="font-semibold text-indigo-900">Spoken transcript: </span>
                            {spokenAns}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-[11px] text-amber-700 italic flex items-center gap-1">
                        <AlertCircle size={12} />
                        <span>No answer recorded yet. Click Edit to answer.</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Footer Action Buttons */}
          <div className="flex items-center justify-between pt-3 border-t border-slate-200">
            <button
              type="button"
              onClick={() => setSubmitModalOpen(false)}
              className="btn-secondary text-xs"
              disabled={submitting}
            >
              Back to Interview
            </button>

            <button
              type="button"
              onClick={handleSubmitInterview}
              disabled={submitting}
              className="btn-brand text-xs px-5 py-2 flex items-center gap-2 shadow-sm"
            >
              {submitting ? (
                <>
                  <Sparkles size={14} className="animate-spin" />
                  <span>Evaluating & Submitting...</span>
                </>
              ) : (
                <>
                  <Send size={14} />
                  <span>Confirm & Submit Interview</span>
                </>
              )}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
