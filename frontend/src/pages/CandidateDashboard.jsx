import { useEffect, useRef, useState } from "react";
import AnswerInputPanel from "../components/AnswerInputPanel";
import LiveMonitoringPanel from "../components/LiveMonitoringPanel";
import {
  NotificationBell,
  NotificationHistoryView,
  useNotifications,
} from "../components/NotificationCentre";
import {
  classifyIrisGaze,
  createBrowserFaceLandmarker,
  createLiveIrisStats,
  estimateFaceCentering,
  extractNormalizedGazeVector,
  recordLiveSample,
  smoothGazeVector,
  summarizeLiveIrisStats,
} from "../utils/liveIrisTracker";
import { useAuth } from "../context/AuthContext";
import {
  API_BASE_URL,
  DEFAULT_DOMAINS,
  DEFAULT_TEMPLATES,
  aiSourceLabel,
  authenticatedFetch,
  categorizeTechnologies,
  downloadInterviewReport,
  requestJson,
  uploadJsonWithProgress,
} from "../services/api";

const RECORDING_MIME_TYPES = [
  "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
  "video/webm;codecs=vp8,opus",
  "video/webm;codecs=vp9,opus",
];

function chooseRecordingMimeType() {
  const supportedTypes = RECORDING_MIME_TYPES.filter((type) =>
    MediaRecorder.isTypeSupported(type),
  );
  const video = document.createElement("video");
  return (
    supportedTypes.find((type) => video.canPlayType?.(type)) ||
    supportedTypes[0] ||
    ""
  );
}

function recordingFileExtension(mimeType) {
  const container = mimeType.split(";", 1)[0].trim().toLowerCase();
  if (container === "video/mp4" || container === "audio/mp4") {
    return "mp4";
  }
  if (container === "video/webm" || container === "audio/webm") {
    return "webm";
  }
  return "";
}

function canvasBrightness(canvas) {
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) return 255;
  const pixels = context.getImageData(
    0,
    0,
    canvas.width,
    canvas.height,
  ).data;
  let total = 0;
  let count = 0;
  for (let index = 0; index < pixels.length; index += 1600) {
    total += (
      pixels[index] * 0.299
      + pixels[index + 1] * 0.587
      + pixels[index + 2] * 0.114
    );
    count += 1;
  }
  return count ? total / count : 255;
}

const DEFAULT_LIVE_METRICS = {
  engineLabel: "MediaPipe Live Iris & Framing",
  irisActive: false,
  gazeState: "unavailable",
  irisQualityLabel: "Unavailable",
  faceStatus: "Unavailable",
  facePosition: "Unavailable",
  headOrientation: "Unavailable",
  gazeStatus: "Tracking unavailable",
  lightingStatus: "Unavailable",
  validTrackingLabel: "",
};

function estimateApproximateFraming(canvas) {
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context || !canvas.width || !canvas.height) {
    return null;
  }
  const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
  let sumX = 0;
  let sumY = 0;
  let skinCount = 0;
  const step = 4;
  for (let y = 0; y < canvas.height; y += step) {
    for (let x = 0; x < canvas.width; x += step) {
      const idx = (y * canvas.width + x) * 4;
      const r = data[idx];
      const g = data[idx + 1];
      const b = data[idx + 2];
      // Simple YCbCr skin-chrominance heuristic for local approximate framing only.
      const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
      const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
      if (r > 60 && g > 40 && b > 20 && cb >= 77 && cb <= 127 && cr >= 133 && cr <= 173) {
        sumX += x;
        sumY += y;
        skinCount += 1;
      }
    }
  }
  const totalSampled = Math.max(1, Math.floor(canvas.width / step) * Math.floor(canvas.height / step));
  const coverage = skinCount / totalSampled;
  if (coverage < 0.025) {
    return { detected: false, nx: 0.5, ny: 0.5 };
  }
  return {
    detected: true,
    nx: sumX / skinCount / canvas.width,
    ny: sumY / skinCount / canvas.height,
  };
}


export default function CandidateDashboard() {

  const { accessToken, profile, logout, setAuthError } = useAuth();

  useEffect(() => {
    if (!accessToken) return;
    let active = true;
    Promise.all([
      requestJson("/auth/resumes/", { token: accessToken }),
      requestJson("/interviews/", { token: accessToken }),
    ])
      .then(([userResumes, userInterviews]) => {
        if (!active) return;
        setResumes(userResumes);
        setInterviews(userInterviews);
      })
      .catch((error) => {
        if (active) setDashboardError(error.message);
      });
    return () => {
      active = false;
    };
  }, [accessToken]);

  const [dashboardError, setDashboardError] = useState("");
  const [resumes, setResumes] = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [selectedInterview, setSelectedInterview] = useState(null);
  const [interviewQuestions, setInterviewQuestions] = useState([]);
  const [answerText, setAnswerText] = useState("");
  const [interviewError, setInterviewError] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [resumeUploadMessage, setResumeUploadMessage] = useState("");
  const [extractingResumeId, setExtractingResumeId] = useState(null);
  const [resumeAiConsent, setResumeAiConsent] = useState(false);
  const [generationAiConsent, setGenerationAiConsent] = useState(false);
  const [answerAiConsent, setAnswerAiConsent] = useState(false);
  const [isGeneratingInterview, setIsGeneratingInterview] = useState(false);
  const [isStartingInterview, setIsStartingInterview] = useState(false);
  const [isSubmittingAnswer, setIsSubmittingAnswer] = useState(false);
  const fileInputRef = useRef(null);
  const videoPreviewRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const recordingChunksRef = useRef([]);
  const recordingInterviewIdRef = useRef(null);
  const behaviorDetectorRef = useRef(null);
  const faceLandmarkerRef = useRef(null);
  const faceLandmarkerLoadingRef = useRef(false);
  const lastSampleAtRef = useRef(0);
  const gazeVectorRef = useRef({ x: 0, y: 0 });
  const behaviorIntervalRef = useRef(null);
  const behaviorStatsRef = useRef(createLiveIrisStats());
  const [roomSeconds, setRoomSeconds] = useState(0);
  const [domains, setDomains] = useState(DEFAULT_DOMAINS);
  const [templates, setTemplates] = useState(DEFAULT_TEMPLATES);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [targetRole, setTargetRole] = useState("General");
  const [interviewType, setInterviewType] = useState("TECHNICAL");
  const [difficulty, setDifficulty] = useState("MEDIUM");
  const [totalQuestions, setTotalQuestions] = useState(5);
  const [selectedDomain, setSelectedDomain] = useState("");
  const [timeLimitSeconds, setTimeLimitSeconds] = useState("");
  const [scheduledAt, setScheduledAt] = useState("");
  const [mediaRecordingEnabled, setMediaRecordingEnabled] = useState(false);
  const [cameraFramingOptIn, setCameraFramingOptIn] = useState(false);
  const cameraFramingOptInRef = useRef(false);
  const [isStartingMedia, setIsStartingMedia] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [mediaError, setMediaError] = useState("");
  const [cameraEnabled, setCameraEnabled] = useState(true);
  const [microphoneEnabled, setMicrophoneEnabled] = useState(true);
  const [isUploadingRecording, setIsUploadingRecording] = useState(false);
  const [hasPendingRecording, setHasPendingRecording] = useState(false);
  const [recordingPlaybackUrl, setRecordingPlaybackUrl] = useState("");
  const [roomQuestionIndex, setRoomQuestionIndex] = useState(0);
  const [assessmentData, setAssessmentData] = useState(null);
  const [assessmentError, setAssessmentError] = useState("");
  const [reportDownloadingFormat, setReportDownloadingFormat] = useState("");
  const [isRequestingTranscript, setIsRequestingTranscript] = useState(false);
  const [isAnalyzingVideo, setIsAnalyzingVideo] = useState(false);
  const [activeNav, setActiveNav] = useState("overview");
  const [resumeDetailTab, setResumeDetailTab] = useState("profile");
  const [practiceTab, setPracticeTab] = useState("configure");
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [activeResumeDetailId, setActiveResumeDetailId] = useState("");
  const [sessionSearch, setSessionSearch] = useState("");
  const [sessionStatusFilter, setSessionStatusFilter] = useState("ALL");
  const [isDraggingResume, setIsDraggingResume] = useState(false);
  const [transcriptAnswerId, setTranscriptAnswerId] = useState("");
  const [transcriptAiConsent, setTranscriptAiConsent] = useState(false);
  const [answerDrafts, setAnswerDrafts] = useState({});
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordingSizeBytes, setRecordingSizeBytes] = useState(0);
  const [recordingUploadProgress, setRecordingUploadProgress] = useState(0);
  const [cameraPermissionStatus, setCameraPermissionStatus] = useState("Not started");
  const [micPermissionStatus, setMicPermissionStatus] = useState("Not started");
  const [trackingActive, setTrackingActive] = useState(false);
  const [liveMetrics, setLiveMetrics] = useState(DEFAULT_LIVE_METRICS);
  const [analyticsData, setAnalyticsData] = useState(null);
  const notificationState = useNotifications(accessToken);
  const { notifications, handleMarkAllRead: handleMarkNotificationsRead } = notificationState;
  const [editedTranscriptText, setEditedTranscriptText] = useState("");
  const [transcriptSaveMessage, setTranscriptSaveMessage] = useState("");
  const [assessmentSubmissionBanner, setAssessmentSubmissionBanner] = useState("");
  const [processingStatusData, setProcessingStatusData] = useState(null);

  useEffect(() => {
    if (!accessToken || profile?.role !== "CANDIDATE") return;
    requestJson("/interviews/domains/", { token: accessToken })
      .then((data) => Array.isArray(data) && data.length && setDomains(data))
      .catch(() => {});
    requestJson("/interviews/templates/", { token: accessToken })
      .then((data) => Array.isArray(data) && data.length && setTemplates(data))
      .catch(() => {});
    requestJson("/interviews/analytics/", { token: accessToken })
      .then((data) => data && typeof data === "object" && setAnalyticsData(data))
      .catch(() => {});
  }, [accessToken, profile?.role]);

  useEffect(() => {
    if (selectedInterview?.status !== "IN_PROGRESS") {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setRoomSeconds((seconds) => seconds + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [selectedInterview?.status]);

  useEffect(() => {
    if (!isRecording || selectedInterview?.status !== "IN_PROGRESS") {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setRecordingSeconds((seconds) => seconds + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [isRecording, selectedInterview?.status]);

  useEffect(() => {
    return () => {
      stopBehaviorTracking();
      stopMediaStream();
    };
  }, []);

  useEffect(() => {
    if (videoPreviewRef.current && mediaStreamRef.current) {
      videoPreviewRef.current.srcObject = mediaStreamRef.current;
    }
  }, [mediaRecordingEnabled, isStartingMedia]);

  useEffect(() => {
    if (!recordingPlaybackUrl) {
      return undefined;
    }
    return () => URL.revokeObjectURL(recordingPlaybackUrl);
  }, [recordingPlaybackUrl]);

  async function loadAssessment(interviewId) {
    if (!interviewId) return;
    setAssessmentError("");
    try {
      const data = await requestJson(
        `/interviews/${interviewId}/assessment/`,
        { token: accessToken },
      );
      setAssessmentData(data);
      if (data?.transcript?.text) {
        setEditedTranscriptText(data.transcript.text);
      } else {
        setEditedTranscriptText("");
      }
      setTranscriptSaveMessage("");
    } catch (error) {
      setAssessmentData(null);
      setAssessmentError(error.message);
    }
  }

  async function pollProcessingStatus(interviewId, taskKey) {
    for (let attempt = 0; attempt < 60; attempt += 1) {
      const statusData = await requestJson(`/interviews/${interviewId}/status/`, {
        token: accessToken,
      });
      setProcessingStatusData(statusData);
      const taskState = statusData?.[taskKey]?.status;
      if (taskState === "COMPLETED" || taskState === "UNAVAILABLE") {
        return statusData;
      }
      if (taskState === "FAILED") {
        throw new Error(
          statusData?.[taskKey]?.error_message || `${taskKey} background task failed.`,
        );
      }
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    throw new Error("Background processing is still running. Refresh in a moment.");
  }

  async function requestVideoAnalysis(force = false) {
    if (!selectedInterview) return;
    setIsAnalyzingVideo(true);
    setAssessmentError("");
    try {
      const res = await requestJson(
        `/interviews/${selectedInterview.id}/analyze-video/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({ ai_consent: false, force }),
        },
      );
      if (res?.task_id && (res.status === "PENDING" || res.status === "PROCESSING")) {
        await pollProcessingStatus(selectedInterview.id, "video_analysis");
      }
      await Promise.all([
        loadAssessment(selectedInterview.id),
        loadInterview(selectedInterview.id),
      ]);
    } catch (error) {
      setAssessmentError(error.message);
    } finally {
      setIsAnalyzingVideo(false);
    }
  }

  async function handleApplyEditedTranscript() {
    if (!selectedInterview || !editedTranscriptText.trim()) return;
    const answeredQuestions = interviewQuestions.filter((q) => q.answer?.id);
    const targetAnswerId =
      transcriptAnswerId ||
      (answeredQuestions.length ? String(answeredQuestions[0].answer.id) : "");
    if (!targetAnswerId) return;
    setAssessmentError("");
    setTranscriptSaveMessage("");
    try {
      await requestJson(`/interviews/${selectedInterview.id}/transcript/`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify({
          answer: Number(targetAnswerId),
          edited_text: editedTranscriptText.trim(),
        }),
      });
      setTranscriptSaveMessage("Edited transcript applied to the selected answer. Original Whisper transcript preserved above.");
      await Promise.all([
        loadAssessment(selectedInterview.id),
        loadInterview(selectedInterview.id),
      ]);
    } catch (error) {
      setAssessmentError(error.message);
    }
  }

  async function requestTranscript(force = false) {
    if (!selectedInterview) return;
    setIsRequestingTranscript(true);
    setAssessmentError("");
    const answeredQuestions = interviewQuestions.filter((q) => q.answer?.id);
    const targetAnswerId =
      transcriptAnswerId ||
      (answeredQuestions.length ? String(answeredQuestions[0].answer.id) : "");
    const payload = { ai_consent: transcriptAiConsent, force };
    if (targetAnswerId) {
      payload.answer = Number(targetAnswerId);
    }
    try {
      const res = await requestJson(
        `/interviews/${selectedInterview.id}/transcript/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify(payload),
        },
      );
      if (res?.task_id && (res.status === "PENDING" || res.status === "PROCESSING")) {
        await pollProcessingStatus(selectedInterview.id, "transcription");
      }
      await Promise.all([
        loadAssessment(selectedInterview.id),
        loadInterview(selectedInterview.id),
      ]);
    } catch (error) {
      setAssessmentError(error.message);
    } finally {
      setIsRequestingTranscript(false);
      setTranscriptAiConsent(false);
    }
  }

  useEffect(() => {
    if (!selectedInterview?.id) {
      setAssessmentData(null);
      setProcessingStatusData(null);
      setAssessmentSubmissionBanner("");
      return;
    }
    if (selectedInterview.status !== "COMPLETED") {
      setProcessingStatusData(null);
      setAssessmentSubmissionBanner("");
      return;
    }

    let cancelled = false;
    let timerId = null;

    async function syncAssessmentAndPoll() {
      await loadAssessment(selectedInterview.id);
      if (cancelled || !selectedInterview.recording) {
        if (!selectedInterview.recording) {
          setAssessmentSubmissionBanner("");
        }
        return;
      }

      try {
        const statusData = await requestJson(
          `/interviews/${selectedInterview.id}/status/`,
          { token: accessToken },
        );
        if (cancelled) return;
        setProcessingStatusData(statusData);
        const state = statusData?.overall_status;
        if (state === "PENDING" || state === "PROCESSING") {
          timerId = setTimeout(syncAssessmentAndPoll, 2500);
        } else {
          setAssessmentSubmissionBanner("");
          if (state === "COMPLETED") {
            const refreshed = await loadInterview(selectedInterview.id);
            if (!cancelled && refreshed) {
              setInterviews((current) =>
                current.map((item) => (item.id === refreshed.id ? refreshed : item)),
              );
            }
          }
        }
      } catch {
        if (!cancelled) {
          setAssessmentSubmissionBanner("");
        }
      }
    }

    syncAssessmentAndPoll();

    return () => {
      cancelled = true;
      if (timerId) {
        clearTimeout(timerId);
      }
    };
  }, [selectedInterview?.id, selectedInterview?.status, selectedInterview?.recording, accessToken]);


  function handleSignOut() {
    stopBehaviorTracking();
    const recorder = mediaRecorderRef.current;
    if (
      recorder &&
      typeof recorder.stop === "function" &&
      recorder.state !== "inactive"
    ) {
      try {
        recorder.stop();
      } catch {
        // The recorder may have stopped between the state check and stop call.
      }
    }
    mediaRecorderRef.current = null;
    stopMediaStream();
    logout();
    setResumes([]);
    setInterviews([]);
    setSelectedInterview(null);
    setInterviewQuestions([]);
    setSelectedFile(null);
    setResumeAiConsent(false);
    setGenerationAiConsent(false);
    setAnswerAiConsent(false);
    setSelectedTemplateId("");
    setSelectedDomain("");
    setTimeLimitSeconds("");
    setScheduledAt("");
    setDashboardError("");
    setResumeUploadMessage("");
    setInterviewError("");
    setAuthError("");
  }

  async function handleResumeUpload(event) {
    event.preventDefault();
    setDashboardError("");
    setResumeUploadMessage("");

    if (!selectedFile) {
      setDashboardError("Choose a PDF file to upload.");
      return;
    }
    if (!selectedFile.name.toLowerCase().endsWith(".pdf")) {
      setDashboardError("Choose a file with a .pdf extension.");
      return;
    }
    if (selectedFile.size > 10 * 1024 * 1024) {
      setDashboardError("Resume files must be 10 MB or smaller.");
      return;
    }

    const form = new FormData();
    form.append("file", selectedFile);
    setIsUploading(true);
    setUploadProgress(0);

    try {
      const resume = await uploadJsonWithProgress("/auth/resumes/", {
        token: accessToken,
        body: form,
        onProgress: setUploadProgress,
      });
      setResumes((current) => [resume, ...current]);
      setSelectedFile(null);
      setResumeUploadMessage("Resume uploaded successfully.");
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    } catch (error) {
      setDashboardError(error.message);
    } finally {
      setIsUploading(false);
    }
  }

  async function handleResumeDownload(resumeId) {
    setDashboardError("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/auth/resumes/${resumeId}/download/`,
        {
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      );
      if (!response.ok) {
        throw new Error(`Download failed with status ${response.status}.`);
      }

      const blob = await response.blob();
      const fileUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = fileUrl;
      link.download = `smarthire-resume-${resumeId}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(fileUrl);
    } catch (error) {
      setDashboardError(error.message);
    }
  }

  async function handleResumeDelete(resumeId) {
    if (!window.confirm("Delete this resume?")) {
      return;
    }

    setDashboardError("");
    try {
      await requestJson(`/auth/resumes/${resumeId}/`, {
        method: "DELETE",
        token: accessToken,
      });
      setResumes((current) =>
        current.filter((resume) => resume.id !== resumeId),
      );
      if (selectedInterview?.resume === resumeId) {
        setSelectedInterview(null);
        setInterviewQuestions([]);
      }
    } catch (error) {
      setDashboardError(error.message);
    }
  }

  async function handleResumeSkillExtraction(resumeId) {
    setDashboardError("");
    setExtractingResumeId(resumeId);
    try {
      const resume = await requestJson(
        `/auth/resumes/${resumeId}/extract-skills/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({ ai_consent: resumeAiConsent }),
        },
      );
      setResumes((current) =>
        current.map((item) => (item.id === resumeId ? resume : item)),
      );
    } catch (error) {
      setDashboardError(error.message);
    } finally {
      setExtractingResumeId(null);
      setResumeAiConsent(false);
    }
  }

  async function loadInterview(interviewId) {
    const [interview, questions] = await Promise.all([
      requestJson(`/interviews/${interviewId}/`, { token: accessToken }),
      requestJson(`/interviews/${interviewId}/questions/`, {
        token: accessToken,
      }),
    ]);
    setSelectedInterview(interview);
    setInterviewQuestions(questions);
    setRoomQuestionIndex(
      Math.min(interview.current_question, questions.length - 1),
    );
    const currentQ = questions[Math.min(interview.current_question, questions.length - 1)];
    setAnswerText((currentQ && answerDrafts[currentQ.id]) || "");
    setRoomSeconds(interview.elapsed_seconds || 0);
    return interview;
  }

  async function handleOpenInterview(interviewId) {
    setInterviewError("");
    try {
      if (selectedInterview?.status === "IN_PROGRESS") {
        stopAndUploadRecording();
      }
      await loadInterview(interviewId);
      setActiveNav("practice");
      setPracticeTab("room");
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  async function handleInterviewDelete(interviewId) {
    if (
      !window.confirm(
        "Delete this interview and its uploaded recording? This cannot be undone.",
      )
    ) {
      return;
    }
    setInterviewError("");
    try {
      await requestJson(`/interviews/${interviewId}/`, {
        method: "DELETE",
        token: accessToken,
      });
      setInterviews((current) =>
        current.filter((interview) => interview.id !== interviewId),
      );
      if (selectedInterview?.id === interviewId) {
        setSelectedInterview(null);
        setInterviewQuestions([]);
        stopMediaStream();
      }
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  function formatRoomTime(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remainingSeconds = seconds % 60;
    return [hours, minutes, remainingSeconds]
      .map((value) => String(value).padStart(2, "0"))
      .join(":");
  }

  async function sampleBehaviorFrame(video) {
    if (!cameraFramingOptInRef.current) {
      return;
    }
    const videoTrack = mediaStreamRef.current?.getVideoTracks?.()[0];
    if (videoTrack && !videoTrack.enabled) {
      setLiveMetrics((prev) => ({
        ...prev,
        faceStatus: "Camera off",
        facePosition: "Unavailable",
        headOrientation: "Unavailable",
        gazeStatus: "Unavailable",
      }));
      return;
    }

    const nowMs = Date.now();
    const deltaSeconds = lastSampleAtRef.current
      ? Math.max(0.2, Math.min(5, (nowMs - lastSampleAtRef.current) / 1000))
      : 1;
    lastSampleAtRef.current = nowMs;

    const canvas = document.createElement("canvas");
    canvas.width = Math.min(320, video.videoWidth || 320);
    canvas.height = Math.min(240, video.videoHeight || 240);
    const context = canvas.getContext("2d", { willReadFrequently: true });
    context?.drawImage(video, 0, 0, canvas.width, canvas.height);
    const brightness = canvasBrightness(canvas);
    const lowLight = brightness < 55;
    const lightingStatus = lowLight ? "Low light" : "Good";
    const stats = behaviorStatsRef.current;

    if (faceLandmarkerRef.current && (video.readyState === undefined || video.readyState >= 2)) {
      try {
        const result = faceLandmarkerRef.current.detectForVideo(video, performance.now());
        const landmarksList = result?.faceLandmarks || [];
        const faceCount = landmarksList.length;
        if (faceCount === 1) {
          const landmarks = landmarksList[0];
          const gazeVec = extractNormalizedGazeVector(landmarks);
          const gazeDir = gazeVec.gazeDirection;
          if (!lowLight && gazeVec.valid) {
            gazeVectorRef.current = smoothGazeVector(gazeVectorRef.current, gazeVec, 0.35);
          } else {
            gazeVectorRef.current = { x: 0, y: 0 };
          }
          const { centered, facePosition } = estimateFaceCentering(landmarks);
          recordLiveSample(stats, {
            faceCount: 1,
            lowLight,
            gazeDirection: gazeDir,
            faceCentered: centered,
            deltaSeconds,
            irisEngineActive: true,
          });
          const summary = summarizeLiveIrisStats(stats);
          const nextGazeState = lowLight || gazeDir === "invalid" ? "unavailable" : gazeDir;
          const gazeStatus = lowLight
            ? "Tracking unavailable (low light)"
            : gazeDir === "center"
              ? "Looking toward screen"
              : gazeDir === "invalid"
                ? "Tracking unavailable"
                : "Looking away";
          setLiveMetrics({
            engineLabel: "MediaPipe FaceLandmarker (live iris)",
            irisActive: true,
            gazeState: nextGazeState,
            irisQualityLabel: `${summary.irisTrackingSuccessRate}%`,
            faceStatus: "Face detected",
            facePosition,
            headOrientation: centered ? "Centered in frame" : "Off-center in frame",
            gazeStatus,
            lightingStatus,
            validTrackingLabel: summary.eyeGazeSupported
              ? `${summary.validTrackingDurationSeconds}s (${summary.lookingAtScreenPercentage}% screen)`
              : "Calibrating...",
          });
        } else if (faceCount > 1) {
          gazeVectorRef.current = { x: 0, y: 0 };
          recordLiveSample(stats, {
            faceCount,
            lowLight,
            deltaSeconds,
            irisEngineActive: true,
          });
          setLiveMetrics({
            engineLabel: "MediaPipe FaceLandmarker (live iris)",
            irisActive: true,
            gazeState: "unavailable",
            irisQualityLabel: "Paused (multiple faces)",
            faceStatus: "Multiple faces",
            facePosition: "Multiple",
            headOrientation: "Unavailable",
            gazeStatus: "Tracking unavailable",
            lightingStatus,
            validTrackingLabel: "",
          });
        } else {
          gazeVectorRef.current = { x: 0, y: 0 };
          recordLiveSample(stats, {
            faceCount: 0,
            lowLight,
            deltaSeconds,
            irisEngineActive: true,
          });
          setLiveMetrics({
            engineLabel: "MediaPipe FaceLandmarker (live iris)",
            irisActive: true,
            gazeState: "not_detected",
            irisQualityLabel: "Eyes not detected",
            faceStatus: "Face not detected",
            facePosition: "Unavailable",
            headOrientation: "Unavailable",
            gazeStatus: "Face not detected",
            lightingStatus,
            validTrackingLabel: "",
          });
        }
        return;
      } catch {
        // Fall through to framing fallback if FaceLandmarker fails on a frame.
      }
    }

    if (window.FaceDetector) {
      if (!behaviorDetectorRef.current) {
        behaviorDetectorRef.current = new window.FaceDetector({
          fastMode: true,
          maxDetectedFaces: 5,
        });
      }
      try {
        const faces = await behaviorDetectorRef.current.detect(video);
        if (faces.length === 1) {
          const box = faces[0].boundingBox;
          const centerX = box.x + box.width / 2;
          const centerY = box.y + box.height / 2;
          const videoCenterX = video.videoWidth / 2 || 160;
          const videoCenterY = video.videoHeight / 2 || 120;
          const dx = (centerX - videoCenterX) / videoCenterX;
          const dy = (centerY - videoCenterY) / videoCenterY;
          const horizontalDistance = Math.abs(dx);
          const verticalDistance = Math.abs(dy);
          const centered = horizontalDistance < 0.25 && verticalDistance < 0.3;
          recordLiveSample(stats, {
            faceCount: 1,
            lowLight,
            gazeDirection: "invalid",
            faceCentered: centered,
            deltaSeconds,
            irisEngineActive: false,
          });
          const facePosition = centered
            ? "Centered"
            : horizontalDistance >= verticalDistance
              ? dx < 0
                ? "Left"
                : "Right"
              : dy < 0
                ? "High"
                : "Low";
          setLiveMetrics({
            engineLabel: "Browser FaceDetector (framing only)",
            irisActive: false,
            faceStatus: "Face detected",
            facePosition,
            headOrientation: centered ? "Centered in frame (approx.)" : "Off-center in frame (approx.)",
            gazeStatus: "Tracking unavailable",
            lightingStatus,
            validTrackingLabel: "",
          });
        } else if (faces.length > 1) {
          recordLiveSample(stats, {
            faceCount: faces.length,
            lowLight,
            deltaSeconds,
            irisEngineActive: false,
          });
          setLiveMetrics({
            engineLabel: "Browser FaceDetector (framing only)",
            irisActive: false,
            faceStatus: "Multiple faces",
            facePosition: "Multiple",
            headOrientation: "Unavailable",
            gazeStatus: "Tracking unavailable",
            lightingStatus,
            validTrackingLabel: "",
          });
        } else {
          recordLiveSample(stats, {
            faceCount: 0,
            lowLight,
            deltaSeconds,
            irisEngineActive: false,
          });
          setLiveMetrics({
            engineLabel: "Browser FaceDetector (framing only)",
            irisActive: false,
            faceStatus: "Face not detected",
            facePosition: "Unavailable",
            headOrientation: "Unavailable",
            gazeStatus: "Face not detected",
            lightingStatus,
            validTrackingLabel: "",
          });
        }
      } catch {
        setMediaError(
          "Webcam face tracking was interrupted. The interview can continue.",
        );
      }
      return;
    }

    // Fallback when neither MediaPipe nor window.FaceDetector is available: local framing estimator.
    const approx = estimateApproximateFraming(canvas);
    if (approx?.detected) {
      const dx = approx.nx - 0.5;
      const dy = approx.ny - 0.5;
      const centered = Math.abs(dx) < 0.22 && Math.abs(dy) < 0.25;
      recordLiveSample(stats, {
        faceCount: 1,
        lowLight,
        gazeDirection: "invalid",
        faceCentered: centered,
        deltaSeconds,
        irisEngineActive: false,
      });
      const facePosition = centered
        ? "Centered"
        : Math.abs(dx) >= Math.abs(dy)
          ? dx < 0
            ? "Left"
            : "Right"
          : dy < 0
            ? "High"
            : "Low";
      setLiveMetrics({
        engineLabel: "Local framing estimator (no iris tracking)",
        irisActive: false,
        faceStatus: "Face detected",
        facePosition,
        headOrientation: centered ? "Centered in frame (approx.)" : "Off-center in frame (approx.)",
        gazeStatus: "Tracking unavailable",
        lightingStatus,
        validTrackingLabel: "",
      });
    } else {
      recordLiveSample(stats, {
        faceCount: 0,
        lowLight,
        deltaSeconds,
        irisEngineActive: false,
      });
      setLiveMetrics({
        engineLabel: "Local framing estimator (no iris tracking)",
        irisActive: false,
        faceStatus: "Face not detected",
        facePosition: "Unavailable",
        headOrientation: "Unavailable",
        gazeStatus: "Face not detected",
        lightingStatus,
        validTrackingLabel: "",
      });
    }
  }

  async function submitBehaviorMetrics(interviewId) {
    const summary = summarizeLiveIrisStats(behaviorStatsRef.current);
    if (!summary.totalSamples) {
      return;
    }
    try {
      await requestJson(`/interviews/${interviewId}/behavioral/`, {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({
          face_visible_percentage: summary.faceDetectionRate,
          eye_contact_percentage: summary.lookingAtScreenPercentage,
          facial_engagement_percentage: summary.faceDetectionRate,
          attention_percentage: summary.attentionPercentage,
          face_detected_samples: summary.faceDetectedSamples,
          multiple_face_samples: summary.multipleFaceSamples,
          poor_lighting_samples: summary.poorLightingSamples,
          tracking_status: summary.trackingAvailability,
          observations: {
            framing_only: !summary.eyeGazeSupported,
            eye_gaze_supported: summary.eyeGazeSupported,
            gaze_method: summary.eyeGazeSupported
              ? "mediapipe_live_iris_landmarks"
              : "live_framing_only",
            live_tracking: {
              valid_tracking_duration_seconds: summary.validTrackingDurationSeconds,
              time_looking_at_screen_seconds: summary.timeLookingAtScreenSeconds,
              time_looking_away_seconds: summary.timeLookingAwaySeconds,
              face_detection_rate: summary.faceDetectionRate,
              iris_tracking_success_rate: summary.irisTrackingSuccessRate,
              looking_at_screen_percentage: summary.lookingAtScreenPercentage,
              tracking_availability: summary.trackingAvailability,
              valid_iris_samples: summary.validIrisSamples,
              total_samples: summary.totalSamples,
              gaze_direction_summary: summary.gazeDirectionSummary,
              poor_lighting_samples: summary.poorLightingSamples,
              multiple_face_samples: summary.multipleFaceSamples,
            },
            approximate_eye_contact: summary.eyeGazeSupported
              ? "Live MediaPipe iris landmarks estimated approximate screen gaze without storing raw video frames."
              : "Live browser framing only; face centering is not used as proof of eye contact or confidence.",
            expression_classification:
              "Not performed live; run post-interview MediaPipe video analysis on the uploaded recording.",
          },
        }),
      });
    } catch (error) {
      setMediaError(error.message);
    }
  }

  function stopBehaviorTracking() {
    if (behaviorIntervalRef.current) {
      window.clearInterval(behaviorIntervalRef.current);
      behaviorIntervalRef.current = null;
    }
    setTrackingActive(false);
  }

  function startTrackingLoop() {
    if (behaviorIntervalRef.current) {
      window.clearInterval(behaviorIntervalRef.current);
    }
    lastSampleAtRef.current = 0;
    setTrackingActive(true);
    if (!faceLandmarkerRef.current && !faceLandmarkerLoadingRef.current) {
      faceLandmarkerLoadingRef.current = true;
      createBrowserFaceLandmarker()
        .then((landmarker) => {
          if (landmarker) {
            faceLandmarkerRef.current = landmarker;
          }
        })
        .finally(() => {
          faceLandmarkerLoadingRef.current = false;
        });
    }
    if (videoPreviewRef.current) {
      sampleBehaviorFrame(videoPreviewRef.current);
    }
    behaviorIntervalRef.current = window.setInterval(() => {
      if (videoPreviewRef.current && selectedInterview?.status !== "PAUSED") {
        sampleBehaviorFrame(videoPreviewRef.current);
      }
    }, 1000);
  }

  function handleStartTracking() {
    setCameraFramingOptIn(true);
    cameraFramingOptInRef.current = true;
    startTrackingLoop();
  }

  function handleStopTracking() {
    setCameraFramingOptIn(false);
    cameraFramingOptInRef.current = false;
    stopBehaviorTracking();
    setLiveMetrics(DEFAULT_LIVE_METRICS);
  }

  function handleToggleFramingOptIn(checked) {
    setCameraFramingOptIn(checked);
    cameraFramingOptInRef.current = checked;
    if (checked && mediaRecordingEnabled) {
      startTrackingLoop();
    } else if (!checked) {
      stopBehaviorTracking();
      setLiveMetrics(DEFAULT_LIVE_METRICS);
    }
  }

  function stopMediaStream() {
    const stream = mediaStreamRef.current;
    mediaStreamRef.current = null;
    if (stream && typeof stream.getTracks === "function") {
      stream.getTracks().forEach((track) => {
        if (track && typeof track.stop === "function") {
          try {
            track.stop();
          } catch {
            // A track can already be stopped or released by the browser.
          }
        }
      });
    }
  }

  async function uploadRecording(interviewId) {
    const chunks = recordingChunksRef.current;
    if (!chunks.length) {
      setHasPendingRecording(false);
      setMediaError("No recording data was captured.");
      return;
    }
    const recordingType =
      mediaRecorderRef.current?.mimeType || chunks[0]?.type || "";
    const blob = new Blob(chunks, recordingType ? { type: recordingType } : {});
    if (!blob.size) {
      setHasPendingRecording(false);
      setMediaError("The recording is empty and could not be uploaded.");
      return;
    }
    const extension = recordingFileExtension(blob.type);
    if (!extension) {
      setHasPendingRecording(false);
      setMediaError("The recorded media format is not supported.");
      return;
    }
    const maxChunkedBytes = 250 * 1024 * 1024;
    if (blob.size > maxChunkedBytes) {
      setHasPendingRecording(true);
      setMediaError(
        `Recording is ${(blob.size / (1024 * 1024)).toFixed(1)} MB, which exceeds the 250 MB upload limit. Your completed answers remain saved.`,
      );
      return;
    }
    setRecordingSizeBytes(blob.size);
    setHasPendingRecording(true);
    setIsUploadingRecording(true);
    setRecordingUploadProgress(5);
    try {
      let interview;
      const singleShotLimit = 20 * 1024 * 1024;
      if (blob.size <= singleShotLimit) {
        const form = new FormData();
        form.append("recording", blob, `interview-${interviewId}.${extension}`);
        setRecordingUploadProgress(35);
        interview = await requestJson(
          `/interviews/${interviewId}/recording/`,
          {
            method: "POST",
            token: accessToken,
            body: form,
          },
        );
        setRecordingUploadProgress(100);
      } else {
        const chunkSize = 5 * 1024 * 1024;
        const totalChunks = Math.ceil(blob.size / chunkSize);
        const uploadId = `rec_${interviewId}_${Date.now()}`;
        const contentType = blob.type.split(";", 1)[0].trim().toLowerCase();
        for (let idx = 0; idx < totalChunks; idx += 1) {
          const start = idx * chunkSize;
          const slice = blob.slice(start, Math.min(blob.size, start + chunkSize));
          const form = new FormData();
          form.append("upload_id", uploadId);
          form.append("chunk_index", String(idx));
          form.append("total_chunks", String(totalChunks));
          form.append("content_type", contentType);
          form.append("chunk", slice, `chunk-${idx}${extension}`);
          const result = await requestJson(
            `/interviews/${interviewId}/recording/chunk/`,
            {
              method: "POST",
              token: accessToken,
              body: form,
            },
          );
          setRecordingUploadProgress(Math.round(((idx + 1) / totalChunks) * 100));
          if (idx === totalChunks - 1) {
            interview = result;
          }
        }
      }
      recordingChunksRef.current = [];
      recordingInterviewIdRef.current = null;
      setHasPendingRecording(false);
      setRecordingSizeBytes(0);
      setMediaError("");
      setRecordingPlaybackUrl("");
      setSelectedInterview((current) =>
        current?.id === interview.id ? interview : current,
      );
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
    } catch (error) {
      setMediaError(error.message);
    } finally {
      setIsUploadingRecording(false);
    }
  }

  function stopAndUploadRecording() {
    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state === "inactive") {
      stopBehaviorTracking();
      if (recordingInterviewIdRef.current) {
        submitBehaviorMetrics(recordingInterviewIdRef.current);
      }
      stopMediaStream();
      return;
    }
    const interviewId = recordingInterviewIdRef.current;
    stopBehaviorTracking();
    recorder.addEventListener(
      "stop",
      () => {
        setIsRecording(false);
        stopMediaStream();
        if (interviewId) {
          submitBehaviorMetrics(interviewId);
          uploadRecording(interviewId);
        } else {
          setMediaError("The recording is not associated with an interview.");
        }
      },
      { once: true },
    );
    recorder.stop();
  }

  async function startMediaRoom() {
    setMediaError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setMediaError("Camera and microphone access is not supported in this browser.");
      return;
    }
    setIsStartingMedia(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true,
      });
      const audioTrack = stream
        .getAudioTracks()
        .find((track) => track.readyState === "live");
      if (!audioTrack) {
        stream.getTracks().forEach((track) => track.stop());
        setMicrophoneEnabled(false);
        setMicPermissionStatus("Unavailable");
        setCameraPermissionStatus("Unavailable");
        setMediaRecordingEnabled(false);
        setMediaError(
          "No active microphone was found. Check your microphone and permissions, then try again.",
        );
        return;
      }
      mediaStreamRef.current = stream;
      setCameraPermissionStatus("Granted");
      setMicPermissionStatus("Granted");
      setMicrophoneEnabled(audioTrack.enabled);
      setRecordingSeconds(0);
      recordingInterviewIdRef.current = selectedInterview?.id || null;
      if (videoPreviewRef.current) {
        videoPreviewRef.current.srcObject = stream;
      }
      behaviorStatsRef.current = createLiveIrisStats();
      stopBehaviorTracking();
      if (cameraFramingOptInRef.current) {
        startTrackingLoop();
      }
      setMediaRecordingEnabled(true);

      if (typeof MediaRecorder !== "undefined") {
        const mimeType = chooseRecordingMimeType();
        if (!mimeType) {
          stopMediaStream();
          setMediaRecordingEnabled(false);
          setMediaError(
            "This browser does not support a recognized recording format.",
          );
          return;
        }
        let recorder;
        try {
          recorder = new MediaRecorder(stream, {
            mimeType,
            videoBitsPerSecond: 600_000,
            audioBitsPerSecond: 64_000,
          });
        } catch {
          recorder = new MediaRecorder(stream, { mimeType });
        }
        recordingChunksRef.current = [];
        setRecordingSizeBytes(0);
        recorder.ondataavailable = (event) => {
          if (event.data.size > 0) {
            recordingChunksRef.current.push(event.data);
            setRecordingSizeBytes((prev) => prev + event.data.size);
          }
        };
        mediaRecorderRef.current = recorder;
        recorder.start(1000);
        setIsRecording(true);
      } else {
        setMediaError("Live preview is available, but recording is not supported.");
      }
    } catch (error) {
      stopMediaStream();
      setMediaRecordingEnabled(false);
      const denied = error?.name === "NotAllowedError" || error?.name === "PermissionDeniedError";
      setCameraPermissionStatus(denied ? "Denied" : "Unavailable");
      setMicPermissionStatus(denied ? "Denied" : "Unavailable");
      setMediaError(
        denied
          ? "Camera or microphone permission was denied."
          : "Could not start camera and microphone access.",
      );
    } finally {
      setIsStartingMedia(false);
    }
  }

  async function handleInterviewCreate(event) {
    event.preventDefault();
    setInterviewError("");
    setIsGeneratingInterview(true);
    const form = new FormData(event.currentTarget);
    const resumeId = String(form.get("resume") || "");

    try {
      const domainVal = String(form.get("domain") || "").trim();
      const timeLimitVal = form.get("time_limit_seconds");
      const scheduledAtVal = String(form.get("scheduled_at") || scheduledAt || "").trim();
      const requestPayload = {
        resume: Number(resumeId),
        target_role: String(form.get("target_role") || "").trim(),
        interview_type: String(form.get("interview_type") || ""),
        difficulty: String(form.get("difficulty") || ""),
        total_questions: Math.min(
          10,
          Math.max(1, Number(form.get("total_questions")) || Number(totalQuestions) || 5),
        ),
        ai_consent: generationAiConsent,
      };
      if (domainVal) {
        requestPayload.domain = domainVal;
      }
      if (timeLimitVal && !isNaN(Number(timeLimitVal))) {
        requestPayload.time_limit_seconds = Number(timeLimitVal);
      }
      if (scheduledAtVal) {
        const parsedScheduled = new Date(scheduledAtVal);
        if (Number.isNaN(parsedScheduled.getTime())) {
          setInterviewError("Enter a valid scheduled date and time.");
          return;
        }
        if (parsedScheduled.getTime() <= Date.now()) {
          setInterviewError("Scheduled date and time must be in the future.");
          return;
        }
        requestPayload.scheduled_at = parsedScheduled.toISOString();
      }

      const interview = await requestJson("/interviews/generate/", {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(requestPayload),
      });
      setScheduledAt("");
      setInterviews((current) => [interview, ...current]);
      await loadInterview(interview.id);
      setPracticeTab("room");
    } catch (error) {
      setInterviewError(error.message);
    } finally {
      setIsGeneratingInterview(false);
      setGenerationAiConsent(false);
    }
  }

  async function handleStartInterview() {
    if (!selectedInterview) {
      return;
    }
    setInterviewError("");
    setIsStartingInterview(true);
    try {
      const interview = await requestJson(
        `/interviews/${selectedInterview.id}/start/`,
        { method: "POST", token: accessToken },
      );
      setSelectedInterview(interview);
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
      setRoomSeconds(interview.elapsed_seconds || 0);
      await startMediaRoom();
    } catch (error) {
      setInterviewError(error.message);
    } finally {
      setIsStartingInterview(false);
    }
  }

  async function handlePauseInterview() {
    if (!selectedInterview) {
      return;
    }
    setInterviewError("");
    try {
      const interview = await requestJson(
        `/interviews/${selectedInterview.id}/pause/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({ elapsed_seconds: roomSeconds }),
        },
      );
      setSelectedInterview(interview);
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
      setRoomSeconds(interview.elapsed_seconds);
      if (mediaRecorderRef.current?.state === "recording") {
        mediaRecorderRef.current.pause();
      }
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  async function handleResumeInterview() {
    if (!selectedInterview) {
      return;
    }
    setInterviewError("");
    try {
      const interview = await requestJson(
        `/interviews/${selectedInterview.id}/resume/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({}),
        },
      );
      setSelectedInterview(interview);
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
      if (mediaRecorderRef.current?.state === "paused") {
        mediaRecorderRef.current.resume();
      }
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  async function handleAbandonInterview() {
    if (!selectedInterview) {
      return;
    }
    if (!window.confirm("Abandon this interview? Your answers remain saved.")) {
      return;
    }
    setInterviewError("");
    try {
      const interview = await requestJson(
        `/interviews/${selectedInterview.id}/abandon/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({ elapsed_seconds: roomSeconds }),
        },
      );
      setSelectedInterview(interview);
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
      setRoomSeconds(interview.elapsed_seconds);
      stopAndUploadRecording();
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  function toggleCamera() {
    const track = mediaStreamRef.current
      ?.getVideoTracks()
      .find((item) => item.readyState === "live");
    if (track) {
      track.enabled = !cameraEnabled;
      setCameraEnabled((enabled) => !enabled);
    }
  }

  function toggleMicrophone() {
    const track = mediaStreamRef.current
      ?.getAudioTracks()
      .find((item) => item.readyState === "live");
    if (track) {
      track.enabled = !microphoneEnabled;
      setMicrophoneEnabled((enabled) => !enabled);
    }
  }

  async function handleRecordingDownload(interviewId) {
    setMediaError("");
    try {
      const response = await authenticatedFetch(
        `/interviews/${interviewId}/recording/download/?download=1`,
        {},
      );
      if (!response.ok) {
        throw new Error(`Recording download failed with status ${response.status}.`);
      }
      const blob = await response.blob();
      if (!blob.size) {
        throw new Error("The recording download was empty.");
      }
      const fileUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = fileUrl;
      link.rel = "noopener";
      const disposition =
        response.headers?.get?.("Content-Disposition") || "";
      const filenameMatch = disposition.match(/filename="([^"]+)"/i);
      const utf8FilenameMatch = disposition.match(
        /filename\*=UTF-8''([^;]+)/i,
      );
      const blobType = blob.type || response.headers?.get?.("Content-Type") || "";
      const fallbackExtension =
        blobType.includes("mp4") ? "mp4"
        : blobType.includes("webm") ? "webm"
        : "bin";
      link.download =
        (utf8FilenameMatch?.[1] &&
          decodeURIComponent(utf8FilenameMatch[1])) ||
        filenameMatch?.[1] ||
        `smarthire-interview-${interviewId}.${fallbackExtension}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(fileUrl), 30000);
    } catch (error) {
      setMediaError(error.message);
    }
  }

  async function handleReportDownload(interviewId, format = "html") {
    setAssessmentError("");
    setReportDownloadingFormat(format);
    try {
      await downloadInterviewReport(interviewId, format);
    } catch (error) {
      setAssessmentError(error.message);
    } finally {
      setReportDownloadingFormat("");
    }
  }

  async function handleRecordingPlay(interviewId) {
    setMediaError("");
    try {
      const response = await authenticatedFetch(
        `/interviews/${interviewId}/recording/download/?download=0`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      );
      if (!response.ok) {
        throw new Error(
          `Recording playback failed with status ${response.status}.`,
        );
      }
      setRecordingPlaybackUrl(
        URL.createObjectURL(await response.blob()),
      );
    } catch (error) {
      setMediaError(error.message);
    }
  }

  async function handleAnswerSubmit(event) {
    event.preventDefault();
    if (!selectedInterview) {
      return;
    }
    const question =
      interviewQuestions[selectedInterview.current_question];
    if (!question) {
      setInterviewError("There is no unanswered question in this session.");
      return;
    }

    setInterviewError("");
    setIsSubmittingAnswer(true);
    try {
      await requestJson(`/interviews/questions/${question.id}/answer/`, {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({
          answer_text: answerText.trim(),
          ai_consent: answerAiConsent,
          elapsed_seconds: roomSeconds,
        }),
      });
      setAnswerAiConsent(false);
      setAnswerDrafts((prev) => {
        const next = { ...prev };
        delete next[question.id];
        return next;
      });
      const interview = await loadInterview(selectedInterview.id);
      setInterviews((current) =>
        current.map((item) =>
          item.id === interview.id ? interview : item,
        ),
      );
      if (interview.status === "COMPLETED") {
        setAssessmentSubmissionBanner(
          "Interview submitted successfully. Your assessment is being generated.",
        );
        stopAndUploadRecording();
      }
    } catch (error) {
      setInterviewError(error.message);
    } finally {
      setIsSubmittingAnswer(false);
      setAnswerAiConsent(false);
    }
  }

  const rawFirst = String(profile?.first_name || "").trim();
  const rawLast = String(profile?.last_name || "").trim();
  const displayName =
    (rawFirst && rawLast && rawFirst.toLowerCase() === rawLast.toLowerCase()
      ? rawFirst
      : [rawFirst, rawLast].filter(Boolean).join(" ")) ||
    profile?.username ||
    "Candidate";
  const initials = displayName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
  const workflow = [
    {
      number: "01",
      title: "Set up your profile",
      description: "Your candidate account and role permissions are active.",
      status: "In place",
    },
    {
      number: "02",
      title: "Upload & parse your resume",
      description: "Add a PDF resume so skills, experience, and technologies tailor your sessions.",
      status: "Pending",
    },
    {
      number: "03",
      title: "Generate a tailored mock interview",
      description: "Choose Technical, HR, Behavioral, or Aptitude track and start practicing.",
      status: "Pending",
    },
    {
      number: "04",
      title: "Review assessment & telemetry",
      description: "Inspect Whisper speech metrics, MediaPipe gaze insights, and rubric feedback.",
      status: "Pending",
    },
  ];
  const isStudioFocused =
    activeNav === "practice" && selectedInterview?.status === "IN_PROGRESS";

  return (
    <div className={`app-shell${isStudioFocused ? " app-shell--studio" : ""}`}>
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="SmartHire AI home">
          <span className="brand-mark">S</span>
          <span>
            SmartHire<span className="brand-light"> AI</span>
          </span>
        </a>
        <p className="nav-label">
          {profile?.role === "ADMIN"
            ? "ADMINISTRATION"
            : profile?.role === "RECRUITER"
              ? "RECRUITER PORTAL"
              : "WORKSPACE"}
        </p>
        <nav
          aria-label={
            profile?.role === "ADMIN"
              ? "Admin workspace"
              : profile?.role === "RECRUITER"
                ? "Recruiter workspace"
                : "Candidate workspace"
          }
        >
          {(profile?.role === "ADMIN"
            ? [
                ["admin-overview", "Platform Overview", "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"],
                ["admin-users", "Users & Recruiters", "M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z"],
                ["admin-config", "AI & System Config", "M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"],
              ]
            : profile?.role === "RECRUITER"
              ? [
                  ["recruiter-overview", "Recruiter Overview", "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"],
                  ["recruiter-compare", "Candidate Comparison", "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"],
                  ["recruiter-templates", "Interview Templates", "M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"],
                  ["recruiter-sessions", "Session Monitor", "M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"],
                ]
              : [
                  ["overview", "Overview", "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"],
                  ["resume", "My resume", "M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"],
                  ["workflow", "Interview plan", "M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4"],
                  ["practice", "Practice interviews", "M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"],
                ]
          ).map(([id, label, iconPath]) => (
            <a
              key={id}
              className={`nav-link${activeNav === id ? " active" : ""}`}
              href={`#${id}`}
              onClick={(event) => {
                event.preventDefault();
                setActiveNav(id);
                document.getElementById(id)?.scrollIntoView?.({ behavior: "smooth" });
              }}
            >
              <svg
                aria-hidden="true"
                className="nav-icon"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.9"
                viewBox="0 0 24 24"
              >
                <path d={iconPath} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span>{label}</span>
            </a>
          ))}
          <a
            href="#notifications"
            className={`nav-link${activeNav === "notifications" ? " active" : ""}`}
            onClick={(event) => {
              event.preventDefault();
              setActiveNav("notifications");
            }}
          >
            <svg
              aria-hidden="true"
              className="nav-icon"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.9"
              viewBox="0 0 24 24"
            >
              <path
                d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>Notifications</span>
          </a>
        </nav>
        <div className="sidebar-note">
          <span className="status-dot" />
          <span>Interview preparation</span>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <span className="breadcrumb">
            {profile?.role === "ADMIN"
              ? "Admin portal / "
              : profile?.role === "RECRUITER"
                ? "Recruiter portal / "
                : "Candidate workspace / "}
            {activeNav.replace("recruiter-", "").replace("admin-", "").replace("-", " ")}
          </span>
          <div className="topbar-actions">
            <NotificationBell
              notifications={notificationState.notifications}
              unreadCount={notificationState.unreadCount}
              loading={notificationState.loading}
              error={notificationState.error}
              markingAll={notificationState.markingAll}
              busyIds={notificationState.busyIds}
              onOpenRefresh={notificationState.refreshNotifications}
              onMarkRead={notificationState.handleMarkRead}
              onMarkAllRead={notificationState.handleMarkAllRead}
              onDismiss={notificationState.handleDismiss}
              onViewAll={() => setActiveNav("notifications")}
              activeNav={activeNav}
            />
            <div className="user-chip">
              <span className="avatar">{initials}</span>
              <span>{displayName}</span>
            </div>
            <button className="text-button" onClick={handleSignOut}>
              Sign out
            </button>
          </div>
        </header>

        {(!profile?.role || profile.role === "CANDIDATE") && activeNav === "overview" && (
          <>
            <section className="welcome">
              <div>
                <p className="eyebrow">YOUR PREPARATION, IN ONE PLACE</p>
                <h1>Build confidence, one interview at a time.</h1>
                <p className="welcome-copy">
                  Turn your resume and target role into a guided practice session.
                </p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                <span className="role-badge">Candidate</span>
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => setActiveNav("practice")}
                >
                  Start Mock Interview
                </button>
              </div>
            </section>

            <section className="summary-grid" aria-label="Candidate summary">
              <article className="summary-card">
                <span className="card-icon purple" aria-hidden="true">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" strokeLinecap="round" strokeLinejoin="round" />
                    <circle cx="12" cy="7" r="4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
                <p className="card-label">Profile status</p>
                <h2>{displayName}</h2>
                <p className="muted">{profile?.email}</p>
              </article>
              <article className="summary-card">
                <span className="card-icon green" aria-hidden="true">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
                <p className="card-label">Resume library</p>
                <h2>
                  {resumes.length
                    ? `${resumes.length} resume${resumes.length === 1 ? "" : "s"} uploaded`
                    : "No resume uploaded"}
                </h2>
                <p className="muted">PDF files up to 10 MB are supported.</p>
              </article>
              <article className="summary-card">
                <span className="card-icon orange" aria-hidden="true">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
                <p className="card-label">Interview practice</p>
                <h2>
                  {interviews.length
                    ? `${interviews.length} practice session${interviews.length === 1 ? "" : "s"}`
                    : "Ready when you are"}
                </h2>
                <p className="muted">Generate a role-specific interview in Practice interviews.</p>
              </article>
            </section>

            <section className="next-step-banner" aria-label="Quick actions">
              <div>
                <p className="eyebrow">QUICK ACTIONS</p>
                <strong>Jump straight into your preparation</strong>
                <p className="muted">
                  Manage your parsed resume skills or launch a tailored mock interview session.
                </p>
              </div>
              <div className="session-controls">
                <button
                  className="secondary-button"
                  type="button"
                  onClick={() => setActiveNav("resume")}
                >
                  My resume
                </button>
                <button
                  className="primary-button"
                  type="button"
                  onClick={() => setActiveNav("practice")}
                >
                  Practice interviews
                </button>
              </div>
            </section>

            {interviews.length > 0 && (
              <section className="panel" style={{ marginTop: "20px" }}>
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">PERFORMANCE ANALYTICS</p>
                    <h2>Progress &amp; Score Trends</h2>
                  </div>
                  <span className="step-count">
                    {analyticsData?.completed_interviews ?? interviews.filter((i) => i.status === "COMPLETED").length} completed
                  </span>
                </div>
                <div className="metric-grid">
                  <article className="metric-card">
                    <span>Completed sessions</span>
                    <strong>{analyticsData?.completed_interviews ?? interviews.filter((i) => i.status === "COMPLETED").length}</strong>
                  </article>
                  <article className="metric-card">
                    <span>In-progress</span>
                    <strong>{analyticsData?.in_progress_interviews ?? interviews.filter((i) => i.status === "IN_PROGRESS" || i.status === "PAUSED").length}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Average score</span>
                    <strong>{analyticsData?.average_overall_score ?? "Unavailable"}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Best score</span>
                    <strong>{analyticsData?.best_overall_score ?? "Unavailable"}</strong>
                  </article>
                </div>
                {(analyticsData?.trends?.some((t) => t.overall_score != null) || analyticsData?.category_averages) && (
                  <div className="analytics-split-grid">
                    {analyticsData?.trends?.some((t) => t.overall_score != null) && (
                      <div className="trends-chart-wrap" style={{ marginTop: 0 }}>
                        <p className="eyebrow" style={{ marginBottom: 8 }}>OVERALL SCORE TREND</p>
                        <div className="trends-bar-chart" role="img" aria-label="Historical overall score chart">
                          {analyticsData.trends
                            .filter((t) => t.overall_score != null)
                            .map((t) => (
                              <div className="trend-bar-col" key={`bar-${t.id}`}>
                                <span className="trend-bar-val tabular-nums">{t.overall_score}</span>
                                <div
                                  className="trend-bar-fill"
                                  style={{ height: `${Math.max(8, Math.round(t.overall_score))}%` }}
                                  title={`${t.target_role}: ${t.overall_score}`}
                                />
                                <span className="trend-bar-label" title={t.target_role}>
                                  {t.target_role}
                                </span>
                              </div>
                            ))}
                        </div>
                      </div>
                    )}
                    {analyticsData?.category_averages && (
                      <div className="dimension-bars-card">
                        <p className="eyebrow">DIMENSION AVERAGES</p>
                        {[
                          ["Communication", analyticsData.category_averages.communication],
                          ["Confidence", analyticsData.category_averages.confidence],
                          [
                            "Technical",
                            analyticsData.category_averages.technical ??
                              analyticsData.category_averages.technical_relevance,
                          ],
                          ["Professionalism", analyticsData.category_averages.professionalism],
                        ].map(([label, val]) => {
                          const num = val != null ? Number(val) : null;
                          const tone =
                            num == null ? "" : num >= 75 ? "ui-progress-fill--success" : num >= 55 ? "ui-progress-fill--warning" : "ui-progress-fill--danger";
                          return (
                            <div className="dimension-bar-row" key={label}>
                              <div className="dimension-bar-head">
                                <span>{label}</span>
                                <strong className="tabular-nums">{val ?? "Unavailable"}</strong>
                              </div>
                              <div className="ui-progress-track">
                                <div
                                  className={`ui-progress-fill ${tone}`.trim()}
                                  style={{ width: `${num != null ? Math.max(4, Math.min(100, Math.round(num))) : 0}%` }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
                {(analyticsData?.weak_areas?.length > 0 || analyticsData?.recommendations?.length > 0 || analyticsData?.top_skills?.length > 0) && (
                  <div className="resume-detail-grid" style={{ marginTop: 16 }}>
                    {analyticsData?.top_skills?.length > 0 && (
                      <div className="resume-subcard">
                        <h4>Top detected skills</h4>
                        <div className="skill-cloud">
                          {analyticsData.top_skills.slice(0, 10).map((item, idx) => {
                            const label = typeof item === "string" ? item : item.skill;
                            return (
                              <span className="tag-pill" key={`top-${label}-${idx}`}>
                                {label}
                              </span>
                            );
                          })}
                        </div>
                      </div>
                    )}
                    {analyticsData?.weak_areas?.length > 0 && (
                      <div className="resume-subcard">
                        <h4>Focus areas</h4>
                        <ul className="feedback-bullets">
                          {analyticsData.weak_areas.map((area, idx) => (
                            <li key={`weak-${idx}`}>{area}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {analyticsData?.recommendations?.length > 0 && (
                      <div className="resume-subcard">
                        <h4>Recommended improvements</h4>
                        <ul className="feedback-bullets">
                          {analyticsData.recommendations.slice(0, 4).map((rec, idx) => (
                            <li key={`rec-${idx}`}>{rec}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </section>
            )}

            {notifications.length > 0 && (
              <section className="panel" style={{ marginTop: "20px" }}>
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">NOTIFICATIONS</p>
                    <h2>Session Alerts</h2>
                  </div>
                  <button
                    className="text-button"
                    type="button"
                    onClick={handleMarkNotificationsRead}
                  >
                    Mark all read
                  </button>
                </div>
                <ul className="interview-list">
                  {notifications.slice(0, 5).map((note) => (
                    <li className="interview-item" key={note.id}>
                      <div>
                        <strong>{note.title}</strong>
                        <span>{note.message}</span>
                      </div>
                      <span className="source-badge">
                        {note.is_read ? "Read" : "New"}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {interviews.length > 0 && (
              <section className="panel" style={{ marginTop: "20px" }}>
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">RECENT ACTIVITY</p>
                    <h2>Recent practice sessions</h2>
                  </div>
                  <button
                    className="text-button"
                    type="button"
                    onClick={() => setActiveNav("practice")}
                  >
                    View all
                  </button>
                </div>
                <ul className="interview-list">
                  {interviews.slice(0, 3).map((interview) => (
                    <li className="interview-item" key={interview.id}>
                      <div>
                        <strong>{interview.target_role}</strong>
                        <span>
                          {interview.interview_type} · {interview.difficulty} · {interview.status.replaceAll("_", " ")}
                        </span>
                      </div>
                      <button
                        className="text-button"
                        type="button"
                        onClick={() => handleOpenInterview(interview.id)}
                      >
                        {interview.status === "COMPLETED" ? "Review" : "Open"}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}

        {dashboardError && (
          <p className="form-message error dashboard-message" role="alert">
            {dashboardError}
          </p>
        )}

        {(!profile?.role || profile.role === "CANDIDATE") && (activeNav === "workflow" || activeNav === "resume") && (
          <section className="content-grid content-grid--single">
            {activeNav === "workflow" && (
              <article className="panel workflow-panel" id="workflow">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">GETTING STARTED</p>
                    <h2>Your preparation workflow</h2>
                  </div>
                  <span className="step-count">4 steps</span>
                </div>
                <ol className="workflow-list">
                  {workflow.map((step) => {
                    const dynamicStatus =
                      step.number === "02" && resumes.length > 0
                        ? "Completed"
                        : step.number === "03" && interviews.length > 0
                          ? "Completed"
                          : step.number === "04" &&
                              interviews.some((item) => item.status === "COMPLETED")
                            ? "Completed"
                            : step.status;
                    const isComplete =
                      dynamicStatus === "In place" || dynamicStatus === "Completed";
                    return (
                      <li className="workflow-item" key={step.number}>
                        <span className="step-number">{step.number}</span>
                        <div className="step-copy">
                          <h3>{step.title}</h3>
                          <p>{step.description}</p>
                        </div>
                        <span
                          className={
                            isComplete
                              ? "step-status complete"
                              : "step-status"
                          }
                        >
                          {dynamicStatus}
                        </span>
                      </li>
                    );
                  })}
                </ol>
              </article>
            )}

            {activeNav === "resume" && (
              <article className="panel resume-panel" id="resume">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">RESUME LIBRARY</p>
                <h2>Add your resume</h2>
              </div>
              <span className="upload-icon" aria-hidden="true">
                ↑
              </span>
            </div>
            <form
              className={`resume-upload-form upload-dropzone${isDraggingResume ? " drag-over" : ""}`}
              onDragLeave={() => setIsDraggingResume(false)}
              onDragOver={(event) => {
                event.preventDefault();
                setIsDraggingResume(true);
              }}
              onDrop={(event) => {
                event.preventDefault();
                setIsDraggingResume(false);
                const dropped = event.dataTransfer?.files?.[0];
                if (dropped) {
                  setSelectedFile(dropped);
                }
              }}
              onSubmit={handleResumeUpload}
            >
              <span className="dropzone-icon-wrap" aria-hidden="true">
                <svg width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <p className="dropzone-title">
                {selectedFile ? selectedFile.name : "Upload your resume to personalize AI interviews"}
              </p>
              <p className="dropzone-sub">
                Drag and drop your PDF here or browse. PDF files only, up to 10 MB.
              </p>
              <label className="file-picker">
                <span>{selectedFile?.name || "Choose a PDF file"}</span>
                <input
                  accept=".pdf,application/pdf"
                  onChange={(event) =>
                    setSelectedFile(event.target.files?.[0] || null)
                  }
                  ref={fileInputRef}
                  type="file"
                />
              </label>
              <button
                className="primary-button upload-button"
                disabled={!selectedFile || isUploading}
              >
                {isUploading
                  ? `Uploading ${uploadProgress}%...`
                  : "Upload PDF"}
              </button>
              {isUploading && (
                <progress
                  aria-label="Resume upload progress"
                  className="upload-progress"
                  max="100"
                  value={uploadProgress}
                />
              )}
              {resumeUploadMessage && (
                <p className="upload-success" role="status">
                  {resumeUploadMessage}
                </p>
              )}
            </form>
            <label className="consent-field">
              <input
                checked={resumeAiConsent}
                onChange={(event) => setResumeAiConsent(event.target.checked)}
                type="checkbox"
              />
              <span>
                I consent to send this resume's text, with best-effort
                redaction, to Gemini for profile extraction. Review Google's
                Gemini API terms before consenting. Do not send
                sensitive, confidential, or personal information; redaction
                is not guaranteed.
              </span>
            </label>
            <p className="muted">
              Without consent, extraction runs locally and resume text is not
              sent to Google. Uploading stores the PDF on this backend. Review
              Google's{" "}
              <a
                href="https://ai.google.dev/gemini-api/docs/terms"
                rel="noreferrer"
                target="_blank"
              >
                current API terms
              </a>
              .
            </p>
            {resumes.length > 0 && (() => {
              const selectedDetail =
                resumes.find((r) => String(r.id) === String(activeResumeDetailId)) ||
                resumes[0];
              return (
                <>
                  {resumes.length > 1 && (
                    <div className="resume-selector-strip" role="tablist" aria-label="Select uploaded resume">
                      {resumes.map((r) => {
                        const isActive = r.id === selectedDetail?.id;
                        return (
                          <button
                            key={`sel-${r.id}`}
                            type="button"
                            role="tab"
                            aria-selected={isActive}
                            className={`resume-selector-pill${isActive ? " active" : ""}`}
                            onClick={() => setActiveResumeDetailId(String(r.id))}
                          >
                            <strong>Resume #{r.id}</strong>
                            <span className="muted" style={{ fontSize: 11.5 }}>
                              {new Date(r.uploaded_at).toLocaleDateString()}
                              {r.extracted_skills?.length ? ` · ${r.extracted_skills.length} skills` : ""}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                  <ul className="resume-list" aria-label="Uploaded resumes">
                    {[selectedDetail].filter(Boolean).map((resume) => (
                  <li className="resume-doc-card" key={resume.id}>
                    <div className="resume-doc-top">
                      <div className="resume-doc-identity">
                        <span className="resume-doc-icon" aria-hidden="true">
                          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                            <polyline points="14 2 14 8 20 8" />
                            <line x1="16" y1="13" x2="8" y2="13" />
                            <line x1="16" y1="17" x2="8" y2="17" />
                          </svg>
                        </span>
                        <div>
                          <div className="resume-card-header">
                            <strong>Resume #{resume.id}</strong>
                            {resume.skills_extracted_at && (
                              <span className="status-pill-ready">
                                Parsed &amp; Ready
                                {resume.extracted_skills?.length > 0 &&
                                  ` · ${resume.extracted_skills.length} skills`}
                              </span>
                            )}
                            {resume.extraction_source && (
                              <span className="source-badge">
                                {aiSourceLabel(resume.extraction_source)}
                              </span>
                            )}
                          </div>
                          <div className="resume-doc-meta">
                            <span>
                              Uploaded {new Date(resume.uploaded_at).toLocaleDateString()}
                            </span>
                            {resume.extracted_candidate_name && (
                              <span>Candidate: {resume.extracted_candidate_name}</span>
                            )}
                            {resume.extracted_email && (
                              <span>Email: {resume.extracted_email}</span>
                            )}
                            {resume.extracted_phone && (
                              <span>Phone: {resume.extracted_phone}</span>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="resume-actions">
                        <button
                          className="secondary-button"
                          disabled={extractingResumeId === resume.id}
                          onClick={() => handleResumeSkillExtraction(resume.id)}
                          type="button"
                        >
                          {extractingResumeId === resume.id
                            ? "Analyzing..."
                            : resume.skills_extracted_at
                              ? resumeAiConsent
                                ? "Refresh skills"
                                : "Refresh locally"
                              : resumeAiConsent
                                ? "Extract skills"
                                : "Extract locally"}
                        </button>
                        <button
                          className="text-button"
                          onClick={() => handleResumeDownload(resume.id)}
                          type="button"
                        >
                          Download
                        </button>
                        <button
                          className="text-button danger-button"
                          onClick={() => handleResumeDelete(resume.id)}
                          type="button"
                        >
                          Delete
                        </button>
                      </div>
                    </div>

                    <div className="resume-tabs" role="tablist" aria-label={`Resume ${resume.id} sections`}>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={resumeDetailTab === "profile"}
                        className={`resume-tab${resumeDetailTab === "profile" ? " active" : ""}`}
                        onClick={() => setResumeDetailTab("profile")}
                      >
                        Profile &amp; Skills
                      </button>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={resumeDetailTab === "experience"}
                        className={`resume-tab${resumeDetailTab === "experience" ? " active" : ""}`}
                        onClick={() => setResumeDetailTab("experience")}
                      >
                        Experience &amp; Projects
                      </button>
                    </div>

                    {resumeDetailTab === "profile" ? (
                      <>
                        {resume.extracted_summary && (
                          <div className="summary-callout">
                            <p className="eyebrow">EXECUTIVE PROFILE SUMMARY</p>
                            <p>Summary: {resume.extracted_summary}</p>
                          </div>
                        )}
                        <div className="resume-detail-grid">
                          {resume.extracted_skills?.length > 0 && (
                            <div className="resume-subcard">
                              <h4>Skills:</h4>
                              <div className="skill-cloud">
                                {resume.extracted_skills.map((skill) => (
                                  <span className="tag-pill" key={skill}>
                                    {skill}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                          {resume.extracted_technologies?.length > 0 && (
                            <div className="resume-subcard">
                              <h4>Technologies:</h4>
                              {categorizeTechnologies(resume.extracted_technologies).map(
                                ([category, list]) => (
                                  <div key={category} style={{ marginTop: 8 }}>
                                    <span className="eyebrow" style={{ display: "block", marginBottom: 4 }}>
                                      {category}
                                    </span>
                                    <div className="skill-cloud">
                                      {list.map((tech) => (
                                        <span className="tag-pill tech-tag" key={tech}>
                                          {tech}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                ),
                              )}
                            </div>
                          )}
                          {(resume.extracted_education?.length > 0 ||
                            resume.extracted_certifications?.length > 0) && (
                            <div className="resume-subcard">
                              <h4>Education &amp; Certifications</h4>
                              {resume.extracted_education?.length > 0 && (
                                <p className="muted">
                                  Education:{" "}
                                  {resume.extracted_education
                                    .map((item) =>
                                      [item.degree, item.institution, item.year]
                                        .filter(Boolean)
                                        .join(" · "),
                                    )
                                    .join("; ")}
                                </p>
                              )}
                              {resume.extracted_certifications?.length > 0 && (
                                <p className="muted">
                                  Certifications: {resume.extracted_certifications.join(", ")}
                                </p>
                              )}
                            </div>
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="experience-stack">
                        {resume.extracted_qualifications?.length > 0 && (
                          <div className="experience-item-card">
                            <strong>Qualifications</strong>
                            <p>{resume.extracted_qualifications.join(", ")}</p>
                          </div>
                        )}
                        {resume.extracted_experience?.length > 0 &&
                          resume.extracted_experience.map((item, idx) => (
                            <div className="experience-item-card" key={`exp-${idx}`}>
                              <strong>
                                {[item.role, item.organization].filter(Boolean).join(" — ") || "Experience"}
                              </strong>
                              {item.highlights?.length > 0 && (
                                <p>{item.highlights.join(" · ")}</p>
                              )}
                            </div>
                          ))}
                        {resume.extracted_projects?.length > 0 &&
                          resume.extracted_projects.map((item, idx) => (
                            <div className="experience-item-card" key={`proj-${idx}`}>
                              <strong>{item.name || "Project"}</strong>
                              {item.description && <p>{item.description}</p>}
                              {item.technologies?.length > 0 && (
                                <div className="skill-cloud" style={{ marginTop: 8 }}>
                                  {item.technologies.map((tech) => (
                                    <span className="tag-pill tech-tag" key={tech}>
                                      {tech}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        {!resume.extracted_experience?.length &&
                          !resume.extracted_projects?.length &&
                          !resume.extracted_qualifications?.length && (
                            <p className="muted">
                              No experience or project sections extracted yet. Click Extract skills to analyze this resume.
                            </p>
                          )}
                      </div>
                    )}
                  </li>
                ))}
                  </ul>
                </>
              );
            })()}
            {resumes.length > 0 && (
              <div className="next-step-banner">
                <div>
                  <p className="eyebrow">NEXT STEP: PRACTICE &amp; EVALUATE</p>
                  <strong>Ready to practice for your next interview?</strong>
                  <p className="muted">
                    Use your parsed resume skills to launch a tailored mock session.
                  </p>
                </div>
                <button
                  className="primary-button"
                  type="button"
                  onClick={() => {
                    if (!selectedResumeId && resumes[0]?.id) {
                      setSelectedResumeId(String(resumes[0].id));
                    }
                    setPracticeTab("configure");
                    setActiveNav("practice");
                    document.getElementById("practice")?.scrollIntoView({ behavior: "smooth" });
                  }}
                >
                  Start Mock Interview
                </button>
              </div>
            )}
          </article>
          )}
        </section>
        )}

        {(!profile?.role || profile.role === "CANDIDATE") && activeNav === "practice" && (
        <section className="panel interview-panel" id="practice">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">AI INTERVIEW PRACTICE</p>
              <h2>Create a tailored session</h2>
            </div>
            <span className="step-count">Resume to questions</span>
          </div>

          <div className="practice-subnav" role="tablist" aria-label="Practice interview views">
            <button
              type="button"
              role="tab"
              aria-selected={practiceTab === "configure"}
              className={`practice-subtab${practiceTab === "configure" ? " active" : ""}`}
              onClick={() => setPracticeTab("configure")}
            >
              Configure Interview
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={practiceTab === "history"}
              className={`practice-subtab${practiceTab === "history" ? " active" : ""}`}
              onClick={() => setPracticeTab("history")}
            >
              Your sessions ({interviews.length})
            </button>
            {selectedInterview && (
              <button
                type="button"
                role="tab"
                aria-selected={practiceTab === "room"}
                className={`practice-subtab${practiceTab === "room" ? " active" : ""}`}
                onClick={() => setPracticeTab("room")}
              >
                {selectedInterview.status === "COMPLETED" ? "Assessment Review" : "Interview Room"}
              </button>
            )}
          </div>

          {practiceTab === "configure" && (
          <>
          <div className="template-picker-section">
            <p className="eyebrow">QUICK START TEMPLATES</p>
            <div className="template-grid" role="group" aria-label="Interview Templates">
              {templates.map((tpl) => (
                <button
                  key={tpl.id}
                  type="button"
                  className={`template-card ${selectedTemplateId === tpl.id ? "active" : ""}`}
                  onClick={() => {
                    setSelectedTemplateId(tpl.id);
                    setTargetRole(
                      tpl.domain === "backend_developer"
                        ? "Backend Engineer"
                        : tpl.domain === "frontend_developer"
                          ? "Frontend Engineer"
                          : tpl.name.replace(/ Screen| Assessment| Round/i, ""),
                    );
                    setInterviewType(tpl.interview_type);
                    setDifficulty(tpl.difficulty);
                    setTotalQuestions(tpl.total_questions);
                    if (tpl.domain) setSelectedDomain(tpl.domain);
                    if (tpl.time_limit_seconds) setTimeLimitSeconds(String(tpl.time_limit_seconds));
                  }}
                >
                  <strong>{tpl.name}</strong>
                  <p>{tpl.description}</p>
                  <span className="template-meta">
                    {tpl.difficulty} · {tpl.total_questions} questions · {Math.round(tpl.time_limit_seconds / 60)} min
                  </span>
                </button>
              ))}
            </div>
          </div>

          <form
            className="configurator-card"
            onSubmit={handleInterviewCreate}
          >
            <div className="active-resume-banner">
              <div className="active-resume-banner-top">
                <label style={{ flex: "1 1 260px" }}>
                  Resume
                  <select
                    value={selectedResumeId}
                    onChange={(event) => setSelectedResumeId(event.target.value)}
                    name="resume"
                    required
                  >
                    <option disabled value="">
                      Select a resume
                    </option>
                    {resumes.map((resume) => (
                      <option key={resume.id} value={resume.id}>
                        Resume #{resume.id}
                        {resume.extracted_candidate_name ? ` — ${resume.extracted_candidate_name}` : ""}
                      </option>
                    ))}
                  </select>
                </label>
                {(() => {
                  const chosenResume = resumes.find((r) => String(r.id) === String(selectedResumeId)) || resumes[0];
                  return chosenResume?.extracted_skills?.length > 0 ? (
                    <span className="status-pill-ready">
                      {chosenResume.extracted_skills.length} skills detected
                    </span>
                  ) : null;
                })()}
              </div>
              {(() => {
                const chosenResume = resumes.find((r) => String(r.id) === String(selectedResumeId));
                if (!chosenResume?.extracted_skills?.length) return null;
                return (
                  <div className="skill-cloud">
                    {chosenResume.extracted_skills.slice(0, 12).map((skill) => (
                      <span className="tag-pill" key={skill}>
                        {skill}
                      </span>
                    ))}
                    {chosenResume.extracted_skills.length > 12 && (
                      <span className="muted">+{chosenResume.extracted_skills.length - 12} more</span>
                    )}
                  </div>
                );
              })()}
            </div>

            <div>
              <label>
                Target role
                <input
                  value={targetRole}
                  onChange={(event) => setTargetRole(event.target.value)}
                  maxLength={120}
                  name="target_role"
                  required
                />
              </label>
              <div className="role-quick-pills" aria-label="Quick role suggestions" style={{ marginTop: 8 }}>
                {[
                  "Backend Engineer",
                  "Frontend Engineer",
                  "Full Stack Developer",
                  "Data Engineer",
                  "DevOps Engineer",
                ].map((role) => (
                  <button
                    key={role}
                    type="button"
                    className={`question-step-pill${targetRole === role ? " current" : ""}`}
                    onClick={() => setTargetRole(role)}
                  >
                    {role}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="eyebrow" style={{ marginBottom: 8 }}>INTERVIEW TRACK</p>
              <div className="track-card-grid">
                {[
                  { value: "TECHNICAL", title: "Technical", desc: "Coding concepts, architecture, debugging & API design." },
                  { value: "HR", title: "HR", desc: "Motivation, role alignment, expectations & communication." },
                  { value: "BEHAVIORAL", title: "Behavioral", desc: "STAR-method scenarios on teamwork, ownership & conflict." },
                  { value: "APTITUDE", title: "Aptitude", desc: "Logical reasoning, prioritization & analytical thinking." },
                ].map((track) => (
                  <button
                    key={track.value}
                    type="button"
                    className={`track-card${interviewType === track.value ? " active" : ""}`}
                    onClick={() => setInterviewType(track.value)}
                  >
                    <strong>{track.title}</strong>
                    <span>{track.desc}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="config-split-row">
              <div>
                <p className="eyebrow" style={{ marginBottom: 8 }}>DIFFICULTY LEVEL</p>
                <div className="difficulty-stack">
                  {[
                    { value: "EASY", title: "Beginner", desc: "Foundational concepts & core syntax" },
                    { value: "MEDIUM", title: "Intermediate", desc: "Production tradeoffs & debugging" },
                    { value: "HARD", title: "Advanced", desc: "System scale, architecture & edge cases" },
                  ].map((lvl) => (
                    <button
                      key={lvl.value}
                      type="button"
                      className={`difficulty-card${difficulty === lvl.value ? " active" : ""}`}
                      onClick={() => setDifficulty(lvl.value)}
                    >
                      <strong>{lvl.title}</strong>
                      <span>{lvl.desc}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="eyebrow" style={{ marginBottom: 8 }}>NUMBER OF QUESTIONS</p>
                <div className="count-pill-grid">
                  {[
                    { count: 3, label: "Quick" },
                    { count: 5, label: "Standard" },
                    { count: 7, label: "Extended" },
                    { count: 10, label: "Full" },
                  ].map((item) => (
                    <button
                      key={item.count}
                      type="button"
                      className={`count-pill${totalQuestions === item.count ? " active" : ""}`}
                      onClick={() => setTotalQuestions(item.count)}
                    >
                      <strong>{item.count}</strong>
                      <span>{item.label}</span>
                    </button>
                  ))}
                </div>
                <div className="custom-count-row">
                  <label htmlFor="custom-total-questions" className="custom-count-label">
                    Or enter custom count (1–10)
                  </label>
                  <div className="custom-count-controls">
                    <button
                      type="button"
                      className="count-step-btn"
                      aria-label="Decrease number of questions"
                      disabled={totalQuestions <= 1}
                      onClick={() =>
                        setTotalQuestions((prev) => Math.max(1, (Number(prev) || 1) - 1))
                      }
                    >
                      -
                    </button>
                    <input
                      id="custom-total-questions"
                      type="number"
                      min={1}
                      max={10}
                      step={1}
                      className="custom-count-input"
                      value={totalQuestions}
                      onChange={(event) => {
                        const raw = event.target.value;
                        if (raw === "") {
                          setTotalQuestions("");
                          return;
                        }
                        const parsed = Number.parseInt(raw, 10);
                        if (!Number.isNaN(parsed)) {
                          setTotalQuestions(Math.min(10, Math.max(1, parsed)));
                        }
                      }}
                      onBlur={() => {
                        if (!totalQuestions || Number(totalQuestions) < 1) {
                          setTotalQuestions(1);
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="count-step-btn"
                      aria-label="Increase number of questions"
                      disabled={totalQuestions >= 10}
                      onClick={() =>
                        setTotalQuestions((prev) => Math.min(10, (Number(prev) || 1) + 1))
                      }
                    >
                      +
                    </button>
                  </div>
                </div>
                <div className="interview-form-row" style={{ marginTop: 14 }}>
                  <label>
                    Technical domain
                    <select
                      value={selectedDomain}
                      onChange={(event) => setSelectedDomain(event.target.value)}
                      name="domain"
                    >
                      <option value="">General / None</option>
                      {domains.map((dom) => (
                        <option key={dom.id} value={dom.id}>
                          {dom.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Time limit
                    <select
                      value={timeLimitSeconds}
                      onChange={(event) => setTimeLimitSeconds(event.target.value)}
                      name="time_limit_seconds"
                    >
                      <option value="">No limit</option>
                      <option value="600">10 minutes</option>
                      <option value="900">15 minutes</option>
                      <option value="1200">20 minutes</option>
                      <option value="1800">30 minutes</option>
                      <option value="2700">45 minutes</option>
                    </select>
                  </label>
                  <label>
                    Schedule for later (optional)
                    <input
                      type="datetime-local"
                      name="scheduled_at"
                      value={scheduledAt}
                      onChange={(event) => setScheduledAt(event.target.value)}
                    />
                  </label>
                </div>
              </div>
            </div>

            <div className="sr-only" aria-hidden="false">
              <label>
                Interview type
                <select
                  value={interviewType}
                  onChange={(event) => setInterviewType(event.target.value)}
                  name="interview_type"
                >
                  <option value="TECHNICAL">Technical</option>
                  <option value="HR">HR</option>
                  <option value="BEHAVIORAL">Behavioral</option>
                  <option value="APTITUDE">Aptitude</option>
                </select>
              </label>
              <label>
                Difficulty
                <select
                  value={difficulty}
                  onChange={(event) => setDifficulty(event.target.value)}
                  name="difficulty"
                >
                  <option value="EASY">Beginner</option>
                  <option value="MEDIUM">Intermediate</option>
                  <option value="HARD">Advanced</option>
                </select>
              </label>
              <label>
                Number of questions
                <select
                  value={totalQuestions || 1}
                  onChange={(event) => setTotalQuestions(Number(event.target.value))}
                  name="total_questions"
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((count) => (
                    <option key={count} value={count}>
                      {count} questions
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <p className="muted">
              Questions are tailored from your resume skills and chosen role.
            </p>
            <label className="consent-field">
              <input
                checked={generationAiConsent}
                onChange={(event) =>
                  setGenerationAiConsent(event.target.checked)
                }
                type="checkbox"
              />
              <span>
                I consent to send my selected role, resume-derived skills,
                relevant project descriptions and experience highlights,
                and earlier generated questions to Gemini through Google's
                Gemini API.
                Resume text may also be sent if needed for extraction, with
                best-effort redaction. Review Google's Gemini API terms before
                consenting. Do not include sensitive, confidential, or
                personal information; redaction is not guaranteed.
              </span>
            </label>
            <p className="muted">
              Without consent, questions are generated locally from
              deterministic templates; interview details are not sent to
              Google. Review Google's{" "}
              <a
                href="https://ai.google.dev/gemini-api/docs/terms"
                rel="noreferrer"
                target="_blank"
              >
                current API terms
              </a>
              .
            </p>
            <div className="config-actions-footer">
              {!resumes.length && (
                <p className="muted" style={{ marginRight: "auto" }}>
                  Upload a resume first to create a tailored interview.
                </p>
              )}
              <button
                className="primary-button"
                disabled={!resumes.length || isGeneratingInterview}
              >
                {isGeneratingInterview
                  ? "Generating questions..."
                  : "Generate interview"}
              </button>
            </div>
          </form>
          </>
          )}

          {practiceTab === "history" && (
            <div className="history-list-card">
              <h3>Your sessions</h3>
              {interviews.length > 0 && (
                <div className="session-toolbar">
                  <input
                    type="search"
                    aria-label="Search sessions"
                    placeholder="Search by role or track..."
                    value={sessionSearch}
                    onChange={(e) => setSessionSearch(e.target.value)}
                  />
                  <select
                    aria-label="Filter sessions by status"
                    value={sessionStatusFilter}
                    onChange={(e) => setSessionStatusFilter(e.target.value)}
                  >
                    <option value="ALL">All statuses</option>
                    <option value="COMPLETED">Completed</option>
                    <option value="IN_PROGRESS">In Progress</option>
                    <option value="PAUSED">Paused</option>
                    <option value="CREATED">Created</option>
                    <option value="ABANDONED">Abandoned</option>
                  </select>
                </div>
              )}
              {interviews.length ? (
                <ul className="history-grid">
                  {interviews
                    .filter((interview) => {
                      const q = sessionSearch.trim().toLowerCase();
                      const matchesSearch =
                        !q ||
                        String(interview.target_role || "").toLowerCase().includes(q) ||
                        String(interview.interview_type || "").toLowerCase().includes(q);
                      const matchesStatus =
                        sessionStatusFilter === "ALL" || interview.status === sessionStatusFilter;
                      return matchesSearch && matchesStatus;
                    })
                    .map((interview) => (
                    <li className="history-session-card" key={interview.id}>
                      <div>
                        <strong>{interview.target_role}</strong>
                        <p className="muted" style={{ margin: "4px 0" }}>
                          {interview.interview_type} · {interview.difficulty} · {interview.status.replaceAll("_", " ")}
                        </p>
                        {interview.scheduled_at && (
                          <p className="muted" style={{ margin: "4px 0", fontSize: "0.82rem" }}>
                            Scheduled: {new Date(interview.scheduled_at).toLocaleString()}
                          </p>
                        )}
                        {interview.generation_source && (
                          <span className="source-badge">
                            {aiSourceLabel(interview.generation_source)}
                          </span>
                        )}
                      </div>
                      <div className="history-session-card-actions">
                        <button
                          className="secondary-button"
                          onClick={() => handleOpenInterview(interview.id)}
                          type="button"
                        >
                          {interview.status === "COMPLETED" ? "Review" : "Open"}
                        </button>
                        <button
                          className="text-button danger-button"
                          onClick={() => handleInterviewDelete(interview.id)}
                          type="button"
                        >
                          Delete
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">
                  Generated sessions will appear here.
                </p>
              )}
            </div>
          )}

          {interviewError && (
            <p className="form-message error" role="alert">
              {interviewError}
            </p>
          )}

          {practiceTab === "room" && selectedInterview && (
            <section className="interview-room" aria-live="polite">
              <div className="review-topbar">
                <button
                  type="button"
                  className="text-button review-back-btn"
                  onClick={() => setPracticeTab("history")}
                >
                  ← Back to Your sessions
                </button>
                <span className="source-badge">
                  {selectedInterview.status.replaceAll("_", " ")}
                </span>
              </div>
              <div>
                <p className="eyebrow">
                  {selectedInterview.status === "COMPLETED" ? "ASSESSMENT REVIEW" : "INTERVIEW ROOM"}
                </p>
                <h3>{selectedInterview.target_role}</h3>
                <p className="muted">
                  {selectedInterview.interview_type} ·{" "}
                  {selectedInterview.difficulty}
                  {selectedInterview.domain && ` · ${selectedInterview.domain.replace("_", " ")}`}
                  {" · "}{selectedInterview.status.replaceAll("_", " ")}
                </p>
                {selectedInterview.scheduled_at && (
                  <p className="muted">
                    Scheduled: {new Date(selectedInterview.scheduled_at).toLocaleString()}
                  </p>
                )}
                <div className="room-timer-container">
                  <p className={`room-timer ${selectedInterview.time_limit_seconds && (selectedInterview.time_limit_seconds - roomSeconds) <= 120 ? "timer--critical" : selectedInterview.time_limit_seconds && (selectedInterview.time_limit_seconds - roomSeconds) <= 300 ? "timer--warning" : ""}`}>
                    Session time: {formatRoomTime(roomSeconds)}
                    {selectedInterview.time_limit_seconds && (
                      <span> · Remaining: {formatRoomTime(Math.max(0, selectedInterview.time_limit_seconds - roomSeconds))} ({Math.round(selectedInterview.time_limit_seconds / 60)} min limit)</span>
                    )}
                  </p>
                </div>
                {interviewQuestions.length > 0 && (
                  <div className="interview-progress-bar-wrap">
                    <div className="progress-info">
                      <span>Session: Question {Math.min(selectedInterview.current_question + 1, interviewQuestions.length)} of {interviewQuestions.length}</span>
                      <span>Progress: {Math.round((selectedInterview.current_question / interviewQuestions.length) * 100)}%</span>
                    </div>
                    <progress
                      className="interview-progress"
                      max={interviewQuestions.length}
                      value={selectedInterview.current_question}
                    />
                  </div>
                )}
                {interviewQuestions.length > 0 && (
                  <div className="question-stepper" aria-label="Question navigator">
                    {interviewQuestions.map((q, idx) => {
                      const isAnswered = Boolean(q.answer);
                      const isCurrent = idx === roomQuestionIndex;
                      const canJump = idx <= selectedInterview.current_question || selectedInterview.status === "COMPLETED";
                      return (
                        <button
                          key={q.id}
                          type="button"
                          disabled={!canJump}
                          className={`question-step-pill${isCurrent ? " current" : isAnswered ? " answered" : ""}`}
                          onClick={() => {
                            const curQ = interviewQuestions[roomQuestionIndex];
                            const nextQ = interviewQuestions[idx];
                            if (curQ) {
                              setAnswerDrafts((prev) => ({ ...prev, [curQ.id]: answerText }));
                            }
                            setRoomQuestionIndex(idx);
                            setAnswerText((nextQ && answerDrafts[nextQ.id]) || "");
                          }}
                        >
                          {q.order || idx + 1}
                        </button>
                      );
                    })}
                  </div>
                )}
                {interviewQuestions.length > 0 &&
                  selectedInterview.status !== "COMPLETED" && (
                    <div className="session-controls">
                      <button
                        className="text-button"
                        disabled={roomQuestionIndex === 0}
                        onClick={() => {
                          const targetIdx = Math.max(0, roomQuestionIndex - 1);
                          const curQ = interviewQuestions[roomQuestionIndex];
                          const nextQ = interviewQuestions[targetIdx];
                          if (curQ) {
                            setAnswerDrafts((prev) => ({ ...prev, [curQ.id]: answerText }));
                          }
                          setRoomQuestionIndex(targetIdx);
                          setAnswerText((nextQ && answerDrafts[nextQ.id]) || "");
                        }}
                        type="button"
                      >
                        Previous question
                      </button>
                      <button
                        className="text-button"
                        disabled={
                          roomQuestionIndex >=
                          selectedInterview.current_question
                        }
                        onClick={() => {
                          const targetIdx = Math.min(
                            selectedInterview.current_question,
                            roomQuestionIndex + 1,
                          );
                          const curQ = interviewQuestions[roomQuestionIndex];
                          const nextQ = interviewQuestions[targetIdx];
                          if (curQ) {
                            setAnswerDrafts((prev) => ({ ...prev, [curQ.id]: answerText }));
                          }
                          setRoomQuestionIndex(targetIdx);
                          setAnswerText((nextQ && answerDrafts[nextQ.id]) || "");
                        }}
                        type="button"
                      >
                        Next question
                      </button>
                    </div>
                  )}
                {selectedInterview.generation_source && (
                  <span className="source-badge">
                    {aiSourceLabel(selectedInterview.generation_source)}
                  </span>
                )}
              </div>

              {(selectedInterview.status === "IN_PROGRESS" ||
                selectedInterview.status === "PAUSED") && (
                <div className="room-two-col">
                  <div className="room-main-column">
                    {selectedInterview.status === "PAUSED" && (
                      <div className="room-question-card">
                        <p className="eyebrow">SESSION PAUSED</p>
                        <h4>Interview timer is paused</h4>
                        <p className="muted">
                          Click Resume session on the right when you are ready to continue answering.
                        </p>
                      </div>
                    )}

                    {selectedInterview.status === "IN_PROGRESS" &&
                      (roomQuestionIndex === selectedInterview.current_question &&
                      interviewQuestions[roomQuestionIndex] ? (
                        <AnswerInputPanel
                          question={interviewQuestions[selectedInterview.current_question]}
                          questionNumber={selectedInterview.current_question + 1}
                          totalQuestions={interviewQuestions.length}
                          answerText={answerText}
                          onChangeAnswerText={(nextText) => {
                            setAnswerText(nextText);
                            const curQ = interviewQuestions[selectedInterview.current_question];
                            if (curQ) {
                              setAnswerDrafts((prev) => ({ ...prev, [curQ.id]: nextText }));
                            }
                          }}
                          answerAiConsent={answerAiConsent}
                          onChangeAnswerAiConsent={setAnswerAiConsent}
                          isSubmittingAnswer={isSubmittingAnswer}
                          onSubmit={handleAnswerSubmit}
                          existingMediaStream={mediaStreamRef.current}
                        />
                      ) : (
                        <div className="room-question-card">
                          <p className="muted">
                            {roomQuestionIndex < selectedInterview.current_question
                              ? "You are reviewing a previously answered question."
                              : "No unanswered questions remain in this session."}
                          </p>
                        </div>
                      ))}

                    {interviewQuestions
                      .filter((question) => question.answer)
                      .map((question) => (
                        <article
                          className="evaluation-card"
                          key={question.id}
                        >
                          <div className="panel-heading">
                            <h4>{question.question_text}</h4>
                            {question.answer.evaluation_source && (
                              <span className="source-badge">
                                {aiSourceLabel(question.answer.evaluation_source)}
                              </span>
                            )}
                          </div>
                          {question.answer.evaluation ? (
                            <>
                              <p className="muted">
                                {question.answer.evaluation.overall_feedback}
                              </p>
                              {question.expected_criteria?.length > 0 && (
                                <p className="muted">
                                  Criteria considered:{" "}
                                  {question.expected_criteria.join("; ")}
                                </p>
                              )}
                              <div className="evaluation-grid">
                                {[
                                  ["correctness", "Correctness"],
                                  ["relevance", "Relevance"],
                                  ["clarity", "Clarity"],
                                  ["completeness", "Completeness"],
                                ].map(([key, label]) => {
                                  const dimension =
                                    question.answer.evaluation[key];
                                  return (
                                    <div className="evaluation-dim-card" key={key}>
                                      <div className="evaluation-dim-header">
                                        <strong>{label}</strong>
                                        <span className="score-mini-pill">
                                          {dimension.score}/5
                                        </span>
                                      </div>
                                      <p className="muted">{dimension.feedback}</p>
                                    </div>
                                  );
                                })}
                              </div>
                              {question.answer.evaluation.improvement_suggestions
                                ?.length > 0 && (
                                <p className="evaluation-suggestions">
                                  Suggestions:{" "}
                                  {question.answer.evaluation.improvement_suggestions.join(
                                    " ",
                                  )}
                                </p>
                              )}
                            </>
                          ) : (
                            <p className="muted">
                              Your answer was saved without being sent to Gemini, so
                              no AI feedback was generated.
                            </p>
                          )}
                          {question.answer.evaluation && (
                            <p className="evaluation-disclaimer">
                              Practice feedback only. This score is subjective and
                              is not an objective or definitive measure of candidate
                              ability.
                            </p>
                          )}
                        </article>
                      ))}
                  </div>

                  <div className="room-side-column">
                    <div className="room-side-card">
                      <p className="eyebrow" style={{ marginBottom: 10 }}>SESSION CONTROLS</p>
                      <div className="room-controls-bar">
                        {selectedInterview.status === "IN_PROGRESS" ? (
                          <button
                            className="secondary-button"
                            onClick={handlePauseInterview}
                            type="button"
                          >
                            Pause session
                          </button>
                        ) : (
                          <button
                            className="secondary-button"
                            onClick={handleResumeInterview}
                            type="button"
                          >
                            Resume session
                          </button>
                        )}
                        <button
                          className="text-button danger-button"
                          onClick={handleAbandonInterview}
                          type="button"
                        >
                          Abandon
                        </button>
                        {isRecording && (
                          <span className="recording-badge">Recording</span>
                        )}
                      </div>
                    </div>

                    <LiveMonitoringPanel
                      mediaRecordingEnabled={mediaRecordingEnabled}
                      isStartingMedia={isStartingMedia}
                      startMediaRoom={startMediaRoom}
                      videoPreviewRef={videoPreviewRef}
                      cameraEnabled={cameraEnabled}
                      toggleCamera={toggleCamera}
                      microphoneEnabled={microphoneEnabled}
                      toggleMicrophone={toggleMicrophone}
                      isRecording={isRecording}
                      isPaused={selectedInterview.status === "PAUSED"}
                      recordingSeconds={recordingSeconds}
                      recordingSizeBytes={recordingSizeBytes}
                      formatRoomTime={formatRoomTime}
                      cameraPermissionStatus={cameraPermissionStatus}
                      micPermissionStatus={micPermissionStatus}
                      cameraFramingOptIn={cameraFramingOptIn}
                      onToggleFramingOptIn={handleToggleFramingOptIn}
                      trackingActive={trackingActive}
                      onStartTracking={handleStartTracking}
                      onStopTracking={handleStopTracking}
                      liveMetrics={liveMetrics}
                      faceDetectorSupported={typeof window !== "undefined" && Boolean(window.FaceDetector)}
                      gazeVectorRef={gazeVectorRef}
                    />
                    <div className="session-overview-card">
                      <p className="eyebrow">SESSION OVERVIEW</p>
                      <div className="session-overview-row">
                        <span>Track</span>
                        <strong>{selectedInterview.interview_type}</strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Difficulty</span>
                        <strong>{selectedInterview.difficulty}</strong>
                      </div>
                      {selectedInterview.scheduled_at && (
                        <div className="session-overview-row">
                          <span>Scheduled</span>
                          <strong>{new Date(selectedInterview.scheduled_at).toLocaleString()}</strong>
                        </div>
                      )}
                      <div className="session-overview-row">
                        <span>Questions Answered</span>
                        <strong>{selectedInterview.current_question}</strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Total Questions</span>
                        <strong>{interviewQuestions.length}</strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Remaining Questions</span>
                        <strong>
                          {Math.max(0, interviewQuestions.length - selectedInterview.current_question)}
                        </strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Elapsed Time</span>
                        <strong>{formatRoomTime(roomSeconds)}</strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Session Status</span>
                        <strong>{selectedInterview.status.replaceAll("_", " ")}</strong>
                      </div>
                      <div className="session-overview-row">
                        <span>Recording Status</span>
                        <strong>
                          {isRecording
                            ? selectedInterview.status === "PAUSED"
                              ? "Paused"
                              : "Active"
                            : mediaRecordingEnabled
                              ? "Ready"
                              : "Off"}
                        </strong>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {mediaError && (
                <p className="form-message error" role="alert">
                  {mediaError}
                </p>
              )}
              {isUploadingRecording && (
                <div className="recording-upload-status" role="status">
                  <p>
                    Uploading interview recording
                    {recordingSizeBytes > 0
                      ? ` (${(recordingSizeBytes / (1024 * 1024)).toFixed(1)} MB)`
                      : ""}
                    ... {recordingUploadProgress}%
                  </p>
                  <progress
                    aria-label="Recording upload progress"
                    className="upload-progress"
                    max="100"
                    value={recordingUploadProgress}
                  />
                </div>
              )}
              {hasPendingRecording &&
                recordingInterviewIdRef.current === selectedInterview.id && (
                  <button
                    className="secondary-button"
                    disabled={isUploadingRecording}
                    onClick={() =>
                      uploadRecording(selectedInterview.id)
                    }
                    type="button"
                  >
                    {isUploadingRecording
                      ? "Uploading recording..."
                      : "Retry recording upload"}
                  </button>
                )}

              {selectedInterview.status !== "IN_PROGRESS" &&
                selectedInterview.status !== "PAUSED" &&
                interviewQuestions
                  .filter((question) => question.answer)
                  .map((question) => (
                    <article
                      className="evaluation-card"
                      key={question.id}
                    >
                      <div className="panel-heading">
                        <h4>{question.question_text}</h4>
                        {question.answer.evaluation_source && (
                          <span className="source-badge">
                            {aiSourceLabel(question.answer.evaluation_source)}
                          </span>
                        )}
                      </div>
                      {question.answer.evaluation ? (
                        <>
                          <p className="muted">
                            {question.answer.evaluation.overall_feedback}
                          </p>
                          {question.expected_criteria?.length > 0 && (
                            <p className="muted">
                              Criteria considered:{" "}
                              {question.expected_criteria.join("; ")}
                            </p>
                          )}
                          <div className="evaluation-grid">
                            {[
                              ["correctness", "Correctness"],
                              ["relevance", "Relevance"],
                              ["clarity", "Clarity"],
                              ["completeness", "Completeness"],
                            ].map(([key, label]) => {
                              const dimension =
                                question.answer.evaluation[key];
                              return (
                                <div className="evaluation-dim-card" key={key}>
                                  <div className="evaluation-dim-header">
                                    <strong>{label}</strong>
                                    <span className="score-mini-pill">
                                      {dimension.score}/5
                                    </span>
                                  </div>
                                  <p className="muted">{dimension.feedback}</p>
                                </div>
                              );
                            })}
                          </div>
                          {question.answer.evaluation.improvement_suggestions
                            ?.length > 0 && (
                            <p className="evaluation-suggestions">
                              Suggestions:{" "}
                              {question.answer.evaluation.improvement_suggestions.join(
                                " ",
                              )}
                            </p>
                          )}
                        </>
                      ) : (
                        <p className="muted">
                          Your answer was saved without being sent to Gemini, so
                          no AI feedback was generated.
                        </p>
                      )}
                      {question.answer.evaluation && (
                        <p className="evaluation-disclaimer">
                          Practice feedback only. This score is subjective and
                          is not an objective or definitive measure of candidate
                          ability.
                        </p>
                      )}
                    </article>
                  ))}

              {selectedInterview.status === "CREATED" && (
                <button
                  className="primary-button"
                  disabled={isStartingInterview}
                  onClick={handleStartInterview}
                  type="button"
                >
                  {isStartingInterview ? "Starting..." : "Start interview"}
                </button>
              )}

              {selectedInterview.status === "COMPLETED" && (
                <>
                  <p className="completion-message">
                    You completed all {interviewQuestions.length} questions in
                    this session.
                  </p>
                  {selectedInterview.recording && (
                    <div className="recording-actions-bar">
                      <button
                        className="secondary-button"
                        onClick={() =>
                          handleRecordingPlay(selectedInterview.id)
                        }
                        type="button"
                      >
                        Play interview recording
                      </button>
                      <button
                        className="secondary-button"
                        onClick={() =>
                          handleRecordingDownload(selectedInterview.id)
                        }
                        type="button"
                      >
                        Download interview recording
                      </button>
                    </div>
                  )}
                  {recordingPlaybackUrl && (
                    <video
                      aria-label="Interview recording playback"
                      controls
                      src={recordingPlaybackUrl}
                    />
                  )}
                  <div className="evaluation-card">
                    <div className="panel-heading">
                      <h4>Interview assessment</h4>
                      <div className="session-controls">
                        {assessmentData?.assessment?.rating && (
                          <span className="source-badge">
                            {assessmentData.assessment.rating}
                          </span>
                        )}
                        <button
                          className="secondary-button"
                          type="button"
                          disabled={Boolean(reportDownloadingFormat)}
                          onClick={() => handleReportDownload(selectedInterview.id, "html")}
                        >
                          {reportDownloadingFormat === "html" ? "Downloading HTML..." : "Download report"}
                        </button>
                        <button
                          className="secondary-button"
                          type="button"
                          disabled={Boolean(reportDownloadingFormat)}
                          onClick={() => handleReportDownload(selectedInterview.id, "pdf")}
                        >
                          {reportDownloadingFormat === "pdf" ? "Downloading PDF..." : "Download PDF"}
                        </button>
                      </div>
                    </div>
                    {assessmentSubmissionBanner && (
                      <p className="form-message" role="status">
                        {assessmentSubmissionBanner}
                      </p>
                    )}
                    {!assessmentSubmissionBanner &&
                      (processingStatusData?.overall_status === "PENDING" ||
                        processingStatusData?.overall_status === "PROCESSING") && (
                        <p className="form-message" role="status">
                          Assessment analysis is running automatically in the background...
                        </p>
                      )}
                    {assessmentError && (
                      <p className="form-message error" role="alert">
                        {assessmentError}
                      </p>
                    )}
                    {(assessmentData?.task_errors?.transcription ||
                      assessmentData?.task_errors?.video_analysis) && (
                      <div className="form-message error" role="alert">
                        {assessmentData.task_errors.transcription && (
                          <p style={{ margin: 0 }}>
                            Transcription failed: {assessmentData.task_errors.transcription}
                          </p>
                        )}
                        {assessmentData.task_errors.video_analysis && (
                          <p style={{ margin: 0 }}>
                            Video analysis failed: {assessmentData.task_errors.video_analysis}
                          </p>
                        )}
                      </div>
                    )}
                    {assessmentData?.pipeline_stages && (
                      <div className="pipeline-strip" aria-label="Post-interview analysis pipeline">
                        <p className="eyebrow" style={{ marginBottom: 8 }}>ANALYSIS PIPELINE STAGES</p>
                        <div className="pipeline-pills">
                          {[
                            ["interview_completion", "Completion"],
                            ["recording_upload", "Recording"],
                            ["whisper_transcription", "Whisper STT"],
                            ["video_analysis", "MediaPipe Video"],
                            ["communication_metrics", "Speech Metrics"],
                            ["behavioral_analysis", "Behavioral"],
                            ["assessment_calculation", "Scoring"],
                            ["feedback_generation", "Feedback"],
                          ].map(([key, label]) => {
                            const status = assessmentData.pipeline_stages[key] || "unavailable";
                            return (
                              <span key={key} className={`pipeline-pill status-${status}`}>
                                {label}: <strong>{status}</strong>
                              </span>
                            );
                          })}
                        </div>
                      </div>
                    )}
                    {!selectedInterview.recording && (
                      <p className="muted" style={{ marginBottom: 10 }}>
                        No recording is attached to this session. Whisper transcription, words-per-minute (WPM), pronunciation clarity, and MediaPipe iris eye-gaze analysis cannot run until a recording is uploaded. Your written/voice-transcript answers remain saved.
                      </p>
                    )}
                    {assessmentData?.assessment ? (
                      <>
                        <div className="score-hero-banner">
                          <div>
                            <p className="eyebrow" style={{ color: "#94a3b8" }}>
                              OVERALL INTERVIEW SCORE
                            </p>
                            <div className="score-hero-value">
                              {assessmentData.assessment.overall_score ?? "Unavailable"}
                            </div>
                          </div>
                          {assessmentData.assessment.rating && (
                            <span className="status-pill-ready">
                              {assessmentData.assessment.rating}
                            </span>
                          )}
                        </div>
                        <p className="sr-only">
                          Overall score: {assessmentData.assessment.overall_score ?? "Unavailable"}
                        </p>
                        <div className="metric-grid">
                          {[
                            ["Communication (30%)", assessmentData.assessment.communication_score],
                            ["Confidence (25%)", assessmentData.assessment.confidence_score],
                            ["Technical relevance (30%)", assessmentData.assessment.technical_score],
                            ["Professionalism (15%)", assessmentData.assessment.professionalism_score],
                          ].map(([label, score]) => (
                            <article className="metric-card" key={label}>
                              <span>{label}</span>
                              <strong>{score ?? "Unavailable"}</strong>
                            </article>
                          ))}
                        </div>
                        <p className="muted" style={{ fontSize: 12 }}>
                          Weighted formula: Communication × 0.30 + Confidence × 0.25 + Technical Relevance × 0.30 + Professionalism × 0.15
                        </p>
                        {assessmentData.assessment.category_details?.confidence?.method ===
                          "framing_only_unavailable" && (
                          <p className="muted" style={{ fontSize: 12 }}>
                            Confidence is unavailable because only live camera framing was recorded (face centering is not treated as proof of confidence or eye contact). Run &quot;Analyze video&quot; on an uploaded recording for MediaPipe iris and expression analysis.
                          </p>
                        )}
                        {assessmentData.feedback?.is_preliminary && (
                          <p className="muted" role="status" style={{ fontSize: 12 }}>
                            Preliminary assessment: some background analysis stages are still pending or unavailable. Final score and feedback update automatically when all stages complete.
                          </p>
                        )}
                        {assessmentData.assessment.missing_data?.length > 0 && (
                          <p className="muted">
                            Unavailable categories:{" "}
                            {assessmentData.assessment.missing_data.join(", ")}
                          </p>
                        )}
                        {(() => {
                          const completedHistory = interviews.filter(
                            (item) => item.status === "COMPLETED",
                          );
                          if (completedHistory.length < 2) return null;
                          return (
                            <div className="trends-card">
                              <p className="eyebrow">PERFORMANCE TRENDS ({completedHistory.length} COMPLETED SESSIONS)</p>
                              <div className="trends-list">
                                {completedHistory.slice(0, 5).map((item) => (
                                  <div className="trend-row" key={`trend-${item.id}`}>
                                    <span>
                                      <strong>{item.target_role}</strong> · {item.interview_type} ({item.difficulty})
                                    </span>
                                    <span className="muted">
                                      {item.overall_score != null
                                        ? `Score: ${item.overall_score}`
                                        : item.id === selectedInterview.id &&
                                            assessmentData.assessment.overall_score != null
                                          ? `Score: ${assessmentData.assessment.overall_score}`
                                          : "Provisional / Partial (score unavailable)"}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          );
                        })()}
                      </>
                    ) : (
                      <p className="muted">Assessment data is being calculated.</p>
                    )}

                    {assessmentData?.behavioral_metrics ? (
                      <>
                        <div className="metric-grid">
                          {[
                            ["Face visible", assessmentData.behavioral_metrics.face_visible_percentage],
                            [
                              assessmentData.behavioral_metrics.observations?.eye_gaze_supported
                                ? "Eye contact (iris gaze)"
                                : "Face centering (approx.)",
                              assessmentData.behavioral_metrics.eye_contact_percentage,
                            ],
                            ["Single-face framing", assessmentData.behavioral_metrics.facial_engagement_percentage],
                            ["Frame attention (approx.)", assessmentData.behavioral_metrics.attention_percentage],
                          ].map(([label, score]) => (
                            <article className="metric-card" key={label}>
                              <span>{label}</span>
                              <strong>
                                {score == null ? "Unavailable" : `${Number(score).toFixed(1)}%`}
                              </strong>
                            </article>
                          ))}
                        </div>
                        {assessmentData.live_behavioral_metrics && (
                          <div className="trends-card" style={{ marginTop: 10 }}>
                            <p className="eyebrow">LIVE EYE-GAZE &amp; FRAMING INDICATORS</p>
                            <div className="metric-grid">
                              <article className="metric-card">
                                <span>Valid tracking duration</span>
                                <strong>{assessmentData.live_behavioral_metrics.valid_tracking_duration_seconds ?? 0}s</strong>
                              </article>
                              <article className="metric-card">
                                <span>Looking toward screen</span>
                                <strong>
                                  {assessmentData.live_behavioral_metrics.looking_at_screen_percentage != null
                                    ? `${assessmentData.live_behavioral_metrics.looking_at_screen_percentage}% (${assessmentData.live_behavioral_metrics.time_looking_at_screen_seconds ?? 0}s)`
                                    : "Unavailable"}
                                </strong>
                              </article>
                              <article className="metric-card">
                                <span>Looking away</span>
                                <strong>{assessmentData.live_behavioral_metrics.time_looking_away_seconds ?? 0}s</strong>
                              </article>
                              <article className="metric-card">
                                <span>Iris tracking quality</span>
                                <strong>
                                  {assessmentData.live_behavioral_metrics.tracking_availability || "UNAVAILABLE"}
                                  {assessmentData.live_behavioral_metrics.iris_tracking_success_rate != null &&
                                    ` (${assessmentData.live_behavioral_metrics.iris_tracking_success_rate}%)`}
                                </strong>
                              </article>
                            </div>
                          </div>
                        )}
                        {assessmentData.post_interview_behavioral_metrics && (
                          <div className="trends-card" style={{ marginTop: 10 }}>
                            <p className="eyebrow">POST-INTERVIEW MEDIAPIPE VIDEO ANALYSIS</p>
                            <div className="metric-grid">
                              <article className="metric-card">
                                <span>Post-interview iris gaze</span>
                                <strong>
                                  {assessmentData.post_interview_behavioral_metrics.eye_contact_percentage != null
                                    ? `${assessmentData.post_interview_behavioral_metrics.eye_contact_percentage}%`
                                    : "Unavailable"}
                                </strong>
                              </article>
                              <article className="metric-card">
                                <span>Post-interview face visible</span>
                                <strong>{assessmentData.post_interview_behavioral_metrics.face_visible_percentage}%</strong>
                              </article>
                              <article className="metric-card">
                                <span>Sampled frames</span>
                                <strong>
                                  {assessmentData.post_interview_behavioral_metrics.valid_gaze_samples ?? 0}/
                                  {assessmentData.post_interview_behavioral_metrics.sampled_frames ?? 0}
                                </strong>
                              </article>
                              <article className="metric-card">
                                <span>Tracking quality</span>
                                <strong>{assessmentData.post_interview_behavioral_metrics.tracking_status || "UNAVAILABLE"}</strong>
                              </article>
                            </div>
                          </div>
                        )}
                        {assessmentData.live_vs_post_comparison && (
                          <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>
                            Live vs. Post-Interview comparison: Live screen gaze{" "}
                            {assessmentData.live_vs_post_comparison.live_screen_gaze_pct ?? "Unavailable"}%
                            {" vs. "}Post-interview{" "}
                            {assessmentData.live_vs_post_comparison.post_screen_gaze_pct ?? "Unavailable"}%
                            {assessmentData.live_vs_post_comparison.gaze_difference_pct != null &&
                              ` (delta ${assessmentData.live_vs_post_comparison.gaze_difference_pct}%)`}.
                          </p>
                        )}
                        {assessmentData.behavioral_metrics.observations?.gaze_direction_summary &&
                          Object.keys(assessmentData.behavioral_metrics.observations.gaze_direction_summary).length > 0 && (
                          <p className="skill-summary">
                            <strong>Gaze direction distribution:</strong>{" "}
                            {Object.entries(assessmentData.behavioral_metrics.observations.gaze_direction_summary)
                              .map(([dir, pct]) => `${dir}: ${pct}%`)
                              .join(", ")}
                            {assessmentData.behavioral_metrics.observations.valid_gaze_samples != null &&
                              ` (${assessmentData.behavioral_metrics.observations.valid_gaze_samples} valid frames)`}
                          </p>
                        )}
                        {assessmentData.behavioral_metrics.observations?.low_lighting_warning && (
                          <p className="muted" role="status">
                            Low-lighting frames were detected in this recording; severely dark frames were excluded from gaze calculations.
                          </p>
                        )}
                        {assessmentData.behavioral_metrics.observations?.emotion_recognition_supported && (
                          <p className="skill-summary">
                            <strong>Facial expression summary:</strong>{" "}
                            Dominant: {assessmentData.behavioral_metrics.observations.dominant_expression}
                            {assessmentData.behavioral_metrics.observations.emotion_summary &&
                              Object.keys(assessmentData.behavioral_metrics.observations.emotion_summary).length > 0 &&
                              ` (${Object.entries(assessmentData.behavioral_metrics.observations.emotion_summary)
                                .map(([k, v]) => `${k}: ${v}%`)
                                .join(", ")})`}
                          </p>
                        )}
                        <p className="muted">
                          {assessmentData.behavioral_metrics.observations?.disclaimer ||
                            "Face position in the frame is an approximate indicator only."}
                        </p>
                      </>
                    ) : (
                      <p className="muted">
                        Camera metrics not captured yet. Click &quot;Analyze video&quot; on an uploaded recording or enable camera framing during the session.
                      </p>
                    )}

                    {(() => {
                      const metricsList = assessmentData?.communication_metrics || [];
                      if (!metricsList.length) return null;
                      const isAggregate =
                        assessmentData?.speech_metrics_scope === "recording_aggregate" ||
                        (metricsList.length > 1 &&
                          metricsList.every(
                            (m) =>
                              m.words_per_minute === metricsList[0].words_per_minute &&
                              m.speech_clarity === metricsList[0].speech_clarity,
                          ));
                      const displayList = isAggregate && metricsList.length > 1 ? [metricsList[0]] : metricsList;
                      return (
                        <div>
                          {assessmentData?.speech_alignment_note && (
                            <p className="muted" style={{ fontSize: 12, marginBottom: 8 }}>
                              {assessmentData.speech_alignment_note}
                            </p>
                          )}
                          {displayList.map((metric, idx) => {
                            const matchedQuestion = interviewQuestions.find(
                              (q) => q.answer?.id === metric.answer_id,
                            );
                            const heading =
                              isAggregate && metricsList.length > 1
                                ? "Session Recording Speech Analysis (Full-Recording Aggregate)"
                                : matchedQuestion
                                  ? `Question ${matchedQuestion.order}: ${matchedQuestion.question_text.slice(0, 70)}${matchedQuestion.question_text.length > 70 ? "..." : ""}`
                                  : `Answer #${idx + 1}`;
                            return (
                              <div key={metric.answer_id}>
                                <div className="panel-heading" style={{ marginBottom: 6 }}>
                                  <h5 style={{ margin: 0 }}>{heading}</h5>
                                  <span className="source-badge">
                                    {metric.response_duration_seconds != null
                                      ? "Whisper Audio Analysis"
                                      : "Text Draft Indicators (No Audio Duration)"}
                                  </span>
                                </div>
                                <div className="metric-grid">
                                  <article className="metric-card">
                                    <span>Words per minute</span>
                                    <strong>{metric.words_per_minute ?? "Unavailable"}</strong>
                                  </article>
                                  <article className="metric-card">
                                    <span>Filler words</span>
                                    <strong>{metric.filler_word_count}</strong>
                                  </article>
                                  <article className="metric-card">
                                    <span>Grammar issues</span>
                                    <strong>{metric.grammar_issue_count}</strong>
                                  </article>
                                  <article className="metric-card">
                                    <span>Speech clarity</span>
                                    <strong>{metric.speech_clarity?.toFixed?.(1) ?? "Unavailable"}</strong>
                                  </article>
                                  <article className="metric-card">
                                    <span>Pronunciation / clarity</span>
                                    <strong>
                                      {metric.pronunciation_supported && metric.pronunciation_score != null
                                        ? metric.pronunciation_score.toFixed(1)
                                        : "Unavailable"}
                                    </strong>
                                  </article>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      );
                    })()}

                    {selectedInterview.recording && (
                      <div className="transcript-controls">
                        {interviewQuestions.some((q) => q.answer?.id) && (
                          <label className="transcript-select-label">
                            <span>Attach transcript to answer</span>{" "}
                            <select
                              value={
                                transcriptAnswerId ||
                                String(
                                  interviewQuestions.find((q) => q.answer?.id)
                                    ?.answer?.id || "",
                                )
                              }
                              onChange={(event) =>
                                setTranscriptAnswerId(event.target.value)
                              }
                            >
                              {interviewQuestions
                                .filter((q) => q.answer?.id)
                                .map((q) => (
                                  <option key={q.answer.id} value={q.answer.id}>
                                    Q{q.order}: {q.question_text.slice(0, 60)}
                                  </option>
                                ))}
                            </select>
                          </label>
                        )}
                        <label className="consent-field">
                          <input
                            checked={transcriptAiConsent}
                            onChange={(event) =>
                              setTranscriptAiConsent(event.target.checked)
                            }
                            type="checkbox"
                          />
                          <span>
                            Optional: I consent to send this recording to an external transcription provider if one is configured instead of local offline Whisper.
                          </span>
                        </label>
                        <div className="transcript-action-row">
                          <button
                            className="secondary-button"
                            type="button"
                            disabled={isAnalyzingVideo}
                            onClick={() =>
                              requestVideoAnalysis(
                                assessmentData?.pipeline_stages?.video_analysis === "failed",
                              )
                            }
                          >
                            {isAnalyzingVideo
                              ? "Analyzing video..."
                              : assessmentData?.pipeline_stages?.video_analysis === "failed"
                                ? "Retry video analysis"
                                : "Analyze video (eye-gaze & expressions)"}
                          </button>
                          <button
                            className="secondary-button"
                            type="button"
                            disabled={isRequestingTranscript}
                            onClick={() =>
                              requestTranscript(
                                assessmentData?.pipeline_stages?.whisper_transcription === "failed",
                              )
                            }
                          >
                            {isRequestingTranscript
                              ? "Requesting transcription..."
                              : assessmentData?.pipeline_stages?.whisper_transcription === "failed"
                                ? "Retry transcription"
                                : "Generate speech transcription"}
                          </button>
                        </div>
                      </div>
                    )}
                    {assessmentData?.transcript && (
                      <div>
                        <p>
                          <strong>Transcription status:</strong>{" "}
                          {assessmentData.transcript.status}
                          {assessmentData.transcript.provider && (
                            <span> · Provider: {assessmentData.transcript.provider}</span>
                          )}
                          {assessmentData.transcript.duration_seconds != null && (
                            <span>
                              {" "}
                              · Duration: {Number(assessmentData.transcript.duration_seconds).toFixed(1)}s
                            </span>
                          )}
                        </p>
                        {assessmentData.transcript.text && (
                          <div style={{ marginTop: 10 }}>
                            <p className="eyebrow" style={{ marginBottom: 4 }}>ORIGINAL WHISPER TRANSCRIPT</p>
                            <blockquote>{assessmentData.transcript.text}</blockquote>
                            {interviewQuestions.some((q) => q.answer?.id) && (
                              <div style={{ marginTop: 10 }}>
                                <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                                  <span>Review &amp; edit transcript before applying to selected answer</span>
                                  <textarea
                                    aria-label="Edit Whisper transcript"
                                    rows={3}
                                    value={editedTranscriptText}
                                    onChange={(e) => setEditedTranscriptText(e.target.value)}
                                  />
                                </label>
                                <div style={{ marginTop: 8, display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
                                  <button
                                    type="button"
                                    className="secondary-button"
                                    disabled={!editedTranscriptText.trim()}
                                    onClick={handleApplyEditedTranscript}
                                  >
                                    Apply edited transcript to answer
                                  </button>
                                  {transcriptSaveMessage && (
                                    <span className="muted" role="status">{transcriptSaveMessage}</span>
                                  )}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                        {assessmentData.transcript.error_message && (
                          <p
                            className={
                              assessmentData.transcript.status === "FAILED" ||
                              assessmentData.transcript.status === "UNAVAILABLE"
                                ? "form-message error"
                                : "muted"
                            }
                            role={
                              assessmentData.transcript.status === "FAILED" ||
                              assessmentData.transcript.status === "UNAVAILABLE"
                                ? "alert"
                                : "status"
                            }
                          >
                            {assessmentData.transcript.error_message}
                          </p>
                        )}
                      </div>
                    )}

                    {assessmentData?.feedback && (
                      <div>
                        <div className="feedback-two-col">
                          <div className="feedback-callout strengths">
                            <h5>Candidate strengths</h5>
                            {assessmentData.feedback.strengths?.length > 0 ? (
                              <ul>
                                {assessmentData.feedback.strengths.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            ) : (
                              <p className="muted">No strengths summary available yet.</p>
                            )}
                          </div>
                          <div className="feedback-callout improvements">
                            <h5>Areas to improve</h5>
                            {assessmentData.feedback.weaknesses?.length > 0 ? (
                              <ul>
                                {assessmentData.feedback.weaknesses.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            ) : (
                              <p className="muted">No major improvement areas flagged for this session.</p>
                            )}
                          </div>
                        </div>
                        {assessmentData.feedback.practice_recommendations?.length > 0 && (
                          <div className="practice-recommendations-card">
                            <h5>Practice recommendations</h5>
                            <ul>
                              {assessmentData.feedback.practice_recommendations.map((item) => (
                                <li key={item}>{item}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {assessmentData.feedback.disclaimer && (
                          <p className="muted" style={{ marginTop: 10 }}>
                            {assessmentData.feedback.disclaimer}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </>
              )}
            </section>
          )}
        </section>
        )}

        {activeNav === "notifications" && (
          <NotificationHistoryView
            notifications={notificationState.notifications}
            unreadCount={notificationState.unreadCount}
            loading={notificationState.loading}
            error={notificationState.error}
            feedback={notificationState.feedback}
            markingAll={notificationState.markingAll}
            busyIds={notificationState.busyIds}
            emailRemindersEnabled={notificationState.emailRemindersEnabled}
            savingPreferences={notificationState.savingPreferences}
            onToggleEmailReminders={notificationState.handleToggleEmailReminders}
            onRefresh={notificationState.refreshNotifications}
            onMarkRead={notificationState.handleMarkRead}
            onMarkAllRead={notificationState.handleMarkAllRead}
            onDismiss={notificationState.handleDismiss}
            onBack={() => setActiveNav("overview")}
          />
        )}

        <footer className="page-footer">
          <span>SmartHire AI</span>
          <span>Candidate preparation workspace</span>
        </footer>
      </main>
    </div>
  );
}
