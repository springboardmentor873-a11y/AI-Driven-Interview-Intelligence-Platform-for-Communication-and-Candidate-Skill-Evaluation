import { useEffect, useRef, useState } from "react";
import AnswerInputPanel from "./components/AnswerInputPanel";
import LiveMonitoringPanel from "./components/LiveMonitoringPanel";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api"
).replace(/\/+$/, "");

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
  engineLabel:
    typeof window !== "undefined" && window.FaceDetector
      ? "Browser FaceDetector (framing only)"
      : "Local framing estimator (no iris tracking)",
  faceStatus: "Unavailable",
  facePosition: "Unavailable",
  headOrientation: "Unavailable",
  gazeStatus: "Unavailable live (post-interview MediaPipe)",
  lightingStatus: "Unavailable",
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

const DEFAULT_DOMAINS = [
  { id: "frontend_developer", label: "Frontend Developer" },
  { id: "backend_developer", label: "Backend Developer" },
  { id: "data_engineer", label: "Data Engineer" },
  { id: "devops_engineer", label: "DevOps Engineer" },
  { id: "fullstack_developer", label: "Full-Stack Developer" },
];

const DEFAULT_TEMPLATES = [
  {
    id: "quick_technical",
    name: "Quick Technical Screen",
    description: "3 focused technical questions for a rapid skill check (15 min).",
    interview_type: "TECHNICAL",
    difficulty: "MEDIUM",
    total_questions: 3,
    time_limit_seconds: 900,
    domain: "backend_developer",
  },
  {
    id: "full_technical",
    name: "Full Technical Assessment",
    description: "5 comprehensive technical questions covering design and trade-offs (30 min).",
    interview_type: "TECHNICAL",
    difficulty: "HARD",
    total_questions: 5,
    time_limit_seconds: 1800,
    domain: "backend_developer",
  },
  {
    id: "behavioral_screen",
    name: "Behavioral & Leadership",
    description: "4 questions on communication, teamwork, and resolution (20 min).",
    interview_type: "BEHAVIORAL",
    difficulty: "MEDIUM",
    total_questions: 4,
    time_limit_seconds: 1200,
    domain: "",
  },
  {
    id: "hr_round",
    name: "HR Fit & Communication",
    description: "3 HR questions evaluating motivation and professional fit (15 min).",
    interview_type: "HR",
    difficulty: "EASY",
    total_questions: 3,
    time_limit_seconds: 900,
    domain: "",
  },
  {
    id: "aptitude_reasoning",
    name: "Analytical & Problem Solving",
    description: "3 logical prioritization and analytical reasoning challenges (15 min).",
    interview_type: "APTITUDE",
    difficulty: "MEDIUM",
    total_questions: 3,
    time_limit_seconds: 900,
    domain: "",
  },
];

const workflow = [
  {
    number: "01",
    title: "Set up your profile",
    description: "Create a secure candidate account.",
    status: "In place",
  },
  {
    number: "02",
    title: "Add your resume",
    description: "Upload a PDF so your skills can guide practice.",
    status: "Next step",
  },
  {
    number: "03",
    title: "Build your interview",
    description: "Generate questions from your role and resume.",
    status: "Next step",
  },
  {
    number: "04",
    title: "Plan an interview",
    description: "Start a guided session and submit your answers.",
    status: "Available",
  },
];

function categorizeTechnologies(items = []) {
  const groups = {
    Frontend: [],
    Backend: [],
    Databases: [],
    "Cloud & DevOps": [],
    Other: [],
  };
  const frontendSet = new Set(["react", "react.js", "vue", "angular", "next.js", "html", "css", "tailwind", "javascript", "typescript", "vite", "sass"]);
  const backendSet = new Set(["django", "django rest framework", "drf", "flask", "fastapi", "node.js", "express", "spring", "spring boot", "python", "java", "go", "rust", "graphql", "rest"]);
  const dbSet = new Set(["postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis", "dynamodb", "oracle", "sql"]);
  const cloudSet = new Set(["aws", "azure", "gcp", "docker", "kubernetes", "git", "github", "ci/cd", "linux", "terraform", "nginx"]);

  items.forEach((item) => {
    const key = String(item || "").trim().toLowerCase();
    if (!key) return;
    if (frontendSet.has(key)) groups.Frontend.push(item);
    else if (backendSet.has(key)) groups.Backend.push(item);
    else if (dbSet.has(key)) groups.Databases.push(item);
    else if (cloudSet.has(key)) groups["Cloud & DevOps"].push(item);
    else groups.Other.push(item);
  });

  return Object.entries(groups).filter(([, list]) => list.length > 0);
}

function aiSourceLabel(source) {
  if (source === "gemini") {
    return "Generated by Gemini";
  }
  if (source === "fallback") {
    return "Local deterministic fallback";
  }
  if (source === "not_evaluated") {
    return "Not evaluated";
  }
  return "";
}

function apiError(data, status) {
  const messages = [];
  if (typeof data?.detail === "string") {
    messages.push(data.detail);
  } else if (data && typeof data === "object") {
    Object.values(data).forEach((value) => {
      messages.push(...(Array.isArray(value) ? value : [value]));
    });
  }

  const error = new Error(
    messages.filter((message) => typeof message === "string").join(" ") ||
      `Request failed with status ${status}.`,
  );
  error.status = status;
  return error;
}

let authRefreshPromise = null;

function clearStoredAuthentication() {
  sessionStorage.removeItem("smarthire.access");
  sessionStorage.removeItem("smarthire.refresh");
}

async function refreshAccessToken() {
  if (authRefreshPromise) {
    return authRefreshPromise;
  }
  const refreshToken = sessionStorage.getItem("smarthire.refresh");
  if (!refreshToken) {
    throw new Error("Your session expired. Please sign in again.");
  }
  authRefreshPromise = (async () => {
    const response = await fetch(
      `${API_BASE_URL}/auth/token/refresh/`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: refreshToken }),
      },
    );
    const data = await response.json().catch(() => null);
    if (!response.ok || !data?.access) {
      throw apiError(data, response.status);
    }
    sessionStorage.setItem("smarthire.access", data.access);
    return data.access;
  })();
  try {
    return await authRefreshPromise;
  } finally {
    authRefreshPromise = null;
  }
}

async function authenticatedFetch(path, options = {}) {
  let accessToken = sessionStorage.getItem("smarthire.access");
  let response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      ...(accessToken
        ? { Authorization: `Bearer ${accessToken}` }
        : {}),
    },
  });
  if (response.status === 401) {
    try {
      accessToken = await refreshAccessToken();
      response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: {
          ...(options.headers || {}),
          Authorization: `Bearer ${accessToken}`,
        },
      });
    } catch (error) {
      clearStoredAuthentication();
      error.status = 401;
      window.dispatchEvent(
        new CustomEvent("smarthire-auth-expired"),
      );
      throw error;
    }
  }
  return response;
}

async function requestJson(path, { method = "GET", token, body } = {}) {
  const headers = {};

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const response = token
    ? await authenticatedFetch(path, { method, headers, body })
    : await fetch(`${API_BASE_URL}${path}`, { method, headers, body });
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw apiError(data, response.status);
  }

  return data;
}

function uploadJsonWithProgress(
  path,
  { token, body, onProgress },
) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `${API_BASE_URL}${path}`);
    if (token) {
      request.setRequestHeader("Authorization", `Bearer ${token}`);
    }
    request.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    });
    request.addEventListener("load", () => {
      let data = null;
      try {
        data = JSON.parse(request.responseText);
      } catch {
        data = null;
      }
      if (request.status < 200 || request.status >= 300) {
        reject(apiError(data, request.status));
        return;
      }
      onProgress(100);
      resolve(data);
    });
    request.addEventListener("error", () => {
      reject(new Error("Network error while uploading the resume."));
    });
    request.addEventListener("abort", () => {
      reject(new Error("Resume upload was canceled."));
    });
    request.send(body);
  });
}

function App() {
  const [accessToken, setAccessToken] = useState(() =>
    sessionStorage.getItem("smarthire.access"),
  );
  const [authChecking, setAuthChecking] = useState(() =>
    Boolean(sessionStorage.getItem("smarthire.access")),
  );
  const [authMode, setAuthMode] = useState("login");
  const [selectedLoginRole, setSelectedLoginRole] = useState("CANDIDATE");
  const [showPassword, setShowPassword] = useState(false);
  const [authError, setAuthError] = useState("");
  const [dashboardError, setDashboardError] = useState("");
  const [profile, setProfile] = useState(null);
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
  const behaviorIntervalRef = useRef(null);
  const behaviorStatsRef = useRef({
    samples: 0,
    faceSamples: 0,
    multipleFaceSamples: 0,
    poorLightingSamples: 0,
    eyeContactSamples: 0,
  });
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
  const [recruiterCandidates, setRecruiterCandidates] = useState([]);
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
  const [isRequestingTranscript, setIsRequestingTranscript] = useState(false);
  const [isAnalyzingVideo, setIsAnalyzingVideo] = useState(false);
  const [activeNav, setActiveNav] = useState("overview");
  const [resumeDetailTab, setResumeDetailTab] = useState("profile");
  const [practiceTab, setPracticeTab] = useState("configure");
  const [selectedResumeId, setSelectedResumeId] = useState("");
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
  const [notifications, setNotifications] = useState([]);
  const [adminUsers, setAdminUsers] = useState([]);
  const [adminOverview, setAdminOverview] = useState(null);
  const [googleOAuthConfig, setGoogleOAuthConfig] = useState({ configured: false, client_id: "" });
  const [gsiButtonRendered, setGsiButtonRendered] = useState(false);
  const googleButtonContainerRef = useRef(null);
  const gsiInitializedClientIdRef = useRef("");
  const gsiScriptPromiseRef = useRef(null);
  const googleLoginInFlightRef = useRef(false);
  const [templateFormMsg, setTemplateFormMsg] = useState("");
  const [editedTranscriptText, setEditedTranscriptText] = useState("");
  const [transcriptSaveMessage, setTranscriptSaveMessage] = useState("");
  const [recruiterSessions, setRecruiterSessions] = useState([]);
  const [selectedCompareIds, setSelectedCompareIds] = useState([]);
  const [editingTemplate, setEditingTemplate] = useState(null);
  const [recruiterInspectAssessment, setRecruiterInspectAssessment] = useState(null);
  const [recruiterInspectFeedback, setRecruiterInspectFeedback] = useState(null);
  const [adminSettings, setAdminSettings] = useState(null);
  const [adminSettingsMsg, setAdminSettingsMsg] = useState("");
  const [adminActivity, setAdminActivity] = useState([]);
  const [adminUserSearch, setAdminUserSearch] = useState("");
  const [adminUserRoleFilter, setAdminUserRoleFilter] = useState("ALL");
  const [recruiterCreateMsg, setRecruiterCreateMsg] = useState("");
  const [recruiterCreateError, setRecruiterCreateError] = useState("");

  useEffect(() => {
    function handleAuthExpired() {
      setAccessToken(null);
      setProfile(null);
      setResumes([]);
      setInterviews([]);
      setSelectedInterview(null);
      setInterviewQuestions([]);
      setAuthError("Your session expired. Please sign in again.");
    }
    window.addEventListener(
      "smarthire-auth-expired",
      handleAuthExpired,
    );
    return () =>
      window.removeEventListener(
        "smarthire-auth-expired",
        handleAuthExpired,
      );
  }, []);

  useEffect(() => {
    requestJson("/auth/oauth/google/")
      .then((data) => data && typeof data === "object" && setGoogleOAuthConfig(data))
      .catch(() => {});
  }, []);

  function loadGoogleGsiScript() {
    if (typeof window === "undefined") {
      return Promise.reject(new Error("Browser window unavailable."));
    }
    if (window.google?.accounts?.id) {
      return Promise.resolve(window.google.accounts.id);
    }
    if (gsiScriptPromiseRef.current) {
      return gsiScriptPromiseRef.current;
    }
    gsiScriptPromiseRef.current = new Promise((resolve, reject) => {
      const existing = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
      if (existing) {
        if (window.google?.accounts?.id) {
          resolve(window.google.accounts.id);
          return;
        }
        existing.addEventListener("load", () => resolve(window.google?.accounts?.id), { once: true });
        existing.addEventListener("error", () => reject(new Error("Failed to load Google Sign-In script.")), { once: true });
        return;
      }
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = () => {
        if (window.google?.accounts?.id) {
          resolve(window.google.accounts.id);
        } else {
          reject(new Error("Google Identity Services did not initialize."));
        }
      };
      script.onerror = () => reject(new Error("Failed to load Google Sign-In script."));
      document.head.appendChild(script);
    });
    return gsiScriptPromiseRef.current;
  }

  async function exchangeGoogleIdToken(idToken) {
    if (googleLoginInFlightRef.current) {
      return;
    }
    googleLoginInFlightRef.current = true;
    setAuthError("");
    setIsSubmitting(true);
    try {
      const tokens = await requestJson("/auth/oauth/google/", {
        method: "POST",
        body: JSON.stringify({ id_token: idToken }),
      });
      sessionStorage.setItem("smarthire.access", tokens.access);
      sessionStorage.setItem("smarthire.refresh", tokens.refresh);
      setAuthChecking(true);
      setAccessToken(tokens.access);
    } catch (error) {
      setAuthError(error.message);
    } finally {
      googleLoginInFlightRef.current = false;
      setIsSubmitting(false);
    }
  }

  useEffect(() => {
    if (
      accessToken ||
      selectedLoginRole !== "CANDIDATE" ||
      !googleOAuthConfig.configured ||
      !googleOAuthConfig.client_id
    ) {
      setGsiButtonRendered(false);
      return undefined;
    }
    let active = true;
    const clientId = googleOAuthConfig.client_id;

    loadGoogleGsiScript()
      .then((gsi) => {
        if (!active || !gsi) return;
        if (gsiInitializedClientIdRef.current !== clientId) {
          gsi.initialize({
            client_id: clientId,
            use_fedcm_for_button: false,
            callback: (response) => {
              if (response?.credential) {
                exchangeGoogleIdToken(response.credential);
              } else {
                setAuthError("Google sign-in did not return an ID token.");
              }
            },
          });
          gsiInitializedClientIdRef.current = clientId;
        }
        if (googleButtonContainerRef.current) {
          googleButtonContainerRef.current.innerHTML = "";
          gsi.renderButton(googleButtonContainerRef.current, {
            theme: "outline",
            size: "large",
            text: "continue_with",
            width: 320,
          });
          setGsiButtonRendered(true);
        }
      })
      .catch((error) => {
        if (active) {
          setGsiButtonRendered(false);
          setAuthError(error.message);
        }
      });

    return () => {
      active = false;
      try {
        window.google?.accounts?.id?.cancel?.();
      } catch {
        // Ignore cleanup cancel errors.
      }
    };
  }, [accessToken, googleOAuthConfig.configured, googleOAuthConfig.client_id, selectedLoginRole]);

  useEffect(() => {
    if (!accessToken) {
      setAuthChecking(false);
      return undefined;
    }

    let active = true;
    setAuthChecking(true);

    requestJson("/auth/profile/", { token: accessToken })
      .then(async (user) => {
        if (!active) return;
        setProfile(user);
        setDashboardError("");
        if (user.role === "ADMIN") {
          setActiveNav((prev) => (prev.startsWith("admin") ? prev : "admin-overview"));
          return;
        }
        if (user.role === "RECRUITER") {
          setActiveNav((prev) => (prev.startsWith("recruiter") ? prev : "recruiter-overview"));
          return;
        }
        setActiveNav((prev) =>
          prev.startsWith("admin") || prev.startsWith("recruiter") ? "overview" : prev,
        );
        const [userResumes, userInterviews] = await Promise.all([
          requestJson("/auth/resumes/", { token: accessToken }),
          requestJson("/interviews/", { token: accessToken }),
        ]);
        if (active) {
          setResumes(userResumes);
          setInterviews(userInterviews);
        }
      })
      .catch((error) => {
        if (!active) {
          return;
        }
        sessionStorage.removeItem("smarthire.access");
        sessionStorage.removeItem("smarthire.refresh");
        setAccessToken(null);
        setProfile(null);
        setResumes([]);
        setInterviews([]);
        setSelectedInterview(null);
        setInterviewQuestions([]);
        setAuthError(
          error.status === 401
            ? "Your session expired. Please sign in again."
            : error.message,
        );
      })
      .finally(() => {
        if (active) {
          setAuthChecking(false);
        }
      });

    return () => {
      active = false;
    };
  }, [accessToken]);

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
    requestJson("/interviews/notifications/", { token: accessToken })
      .then((data) => Array.isArray(data) && setNotifications(data))
      .catch(() => {});
  }, [accessToken, profile?.role]);

  useEffect(() => {
    if (!accessToken || profile?.role !== "RECRUITER") return;
    requestJson("/interviews/templates/", { token: accessToken })
      .then((data) => Array.isArray(data) && data.length && setTemplates(data))
      .catch(() => {});
  }, [accessToken, profile?.role]);

  useEffect(() => {
    if (!accessToken || profile?.role !== "ADMIN") return;
    requestJson("/auth/admin/users/", { token: accessToken })
      .then((data) => Array.isArray(data) && setAdminUsers(data))
      .catch(() => {});
    requestJson("/interviews/admin/overview/", { token: accessToken })
      .then((data) => data && typeof data === "object" && setAdminOverview(data))
      .catch(() => {});
    requestJson("/interviews/admin/settings/", { token: accessToken })
      .then((data) => data && typeof data === "object" && setAdminSettings(data))
      .catch(() => {});
    requestJson("/interviews/admin/activity/", { token: accessToken })
      .then((data) => Array.isArray(data) && setAdminActivity(data))
      .catch(() => {});
  }, [accessToken, profile?.role]);

  useEffect(() => {
    if (!accessToken || (profile?.role !== "RECRUITER" && profile?.role !== "ADMIN")) {
      return;
    }
    requestJson("/interviews/recruiter/candidates/", { token: accessToken })
      .then((data) => Array.isArray(data) && setRecruiterCandidates(data))
      .catch(() => {});
    requestJson("/interviews/recruiter/sessions/", { token: accessToken })
      .then((data) => Array.isArray(data) && setRecruiterSessions(data))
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

  async function requestVideoAnalysis() {
    if (!selectedInterview) return;
    setIsAnalyzingVideo(true);
    setAssessmentError("");
    try {
      await requestJson(
        `/interviews/${selectedInterview.id}/analyze-video/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify({ ai_consent: false }),
        },
      );
      await loadAssessment(selectedInterview.id);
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

  async function requestTranscript() {
    if (!selectedInterview) return;
    setIsRequestingTranscript(true);
    setAssessmentError("");
    const answeredQuestions = interviewQuestions.filter((q) => q.answer?.id);
    const targetAnswerId =
      transcriptAnswerId ||
      (answeredQuestions.length ? String(answeredQuestions[0].answer.id) : "");
    const payload = { ai_consent: transcriptAiConsent };
    if (targetAnswerId) {
      payload.answer = Number(targetAnswerId);
    }
    try {
      await requestJson(
        `/interviews/${selectedInterview.id}/transcript/`,
        {
          method: "POST",
          token: accessToken,
          body: JSON.stringify(payload),
        },
      );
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
      return;
    }
    if (selectedInterview.status === "COMPLETED") {
      loadAssessment(selectedInterview.id);
    }
  }, [selectedInterview?.id, selectedInterview?.status, accessToken]);

  async function handleAuthSubmit(event) {
    event.preventDefault();
    setAuthError("");
    setIsSubmitting(true);

    const form = new FormData(event.currentTarget);
    const username = String(form.get("username") || "").trim();
    const password = String(form.get("password") || "");

    try {
      if (authMode === "register") {
        await requestJson("/auth/register/", {
          method: "POST",
          body: JSON.stringify({
            username,
            email: String(form.get("email") || "").trim(),
            password,
            first_name: String(form.get("first_name") || "").trim(),
            last_name: String(form.get("last_name") || "").trim(),
          }),
        });
      }

      const tokens = await requestJson("/auth/login/", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });

      const verifiedProfile = await requestJson("/auth/profile/", {
        token: tokens.access,
      });
      if (verifiedProfile?.role !== selectedLoginRole) {
        const actualRoleLabel = verifiedProfile?.role || "UNKNOWN";
        throw new Error(
          `Role mismatch: this account is registered as ${actualRoleLabel}, not ${selectedLoginRole}. Please select the ${actualRoleLabel} portal to sign in.`,
        );
      }

      sessionStorage.setItem("smarthire.access", tokens.access);
      sessionStorage.setItem("smarthire.refresh", tokens.refresh);
      setAuthChecking(true);
      setAccessToken(tokens.access);
    } catch (error) {
      setAuthError(error.message);
    } finally {
      setIsSubmitting(false);
    }
  }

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
    sessionStorage.removeItem("smarthire.access");
    sessionStorage.removeItem("smarthire.refresh");
    setAccessToken(null);
    setProfile(null);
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
    setRecruiterCandidates([]);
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

  async function handleRecruiterInspectInterview(interviewId) {
    setInterviewError("");
    try {
      const data = await requestJson(
        `/interviews/recruiter/interviews/${interviewId}/`,
        { token: accessToken },
      );
      setSelectedInterview(data.interview);
      setInterviewQuestions(data.questions || []);
      setRecruiterInspectAssessment(data.assessment || null);
      setRecruiterInspectFeedback(data.feedback || null);
      setRoomSeconds(data.interview?.elapsed_seconds || 0);
      setActiveNav("recruiter-sessions");
    } catch (error) {
      setInterviewError(error.message);
    }
  }

  function toggleCompareCandidate(candidateId) {
    setSelectedCompareIds((prev) =>
      prev.includes(candidateId)
        ? prev.filter((id) => id !== candidateId)
        : [...prev, candidateId],
    );
  }

  async function handleCreateTemplate(event) {
    event.preventDefault();
    setTemplateFormMsg("");
    const formEl = event.currentTarget;
    const form = new FormData(formEl);
    const payload = {
      name: String(form.get("name") || "").trim(),
      description: String(form.get("description") || "").trim(),
      interview_type: String(form.get("interview_type") || "TECHNICAL"),
      difficulty: String(form.get("difficulty") || "MEDIUM"),
      total_questions: Number(form.get("total_questions") || 5),
      time_limit_seconds: Number(form.get("time_limit_seconds") || 900),
      domain: String(form.get("domain") || "").trim(),
    };
    try {
      if (editingTemplate) {
        const targetId = editingTemplate.db_id || editingTemplate.id;
        const updated = await requestJson(`/interviews/templates/${targetId}/`, {
          method: "PATCH",
          token: accessToken,
          body: JSON.stringify(payload),
        });
        setTemplates((prev) =>
          prev.map((tpl) =>
            (tpl.db_id && tpl.db_id === targetId) || tpl.id === editingTemplate.id
              ? { ...tpl, ...updated }
              : tpl,
          ),
        );
        setEditingTemplate(null);
        setTemplateFormMsg(`Template "${updated.name}" updated.`);
      } else {
        const created = await requestJson("/interviews/templates/", {
          method: "POST",
          token: accessToken,
          body: JSON.stringify(payload),
        });
        setTemplates((prev) => [...prev, created]);
        setTemplateFormMsg(`Template "${created.name}" created.`);
      }
      formEl.reset();
    } catch (error) {
      setTemplateFormMsg(error.message);
    }
  }

  async function handleDeleteTemplate(tpl) {
    const targetId = tpl.db_id || tpl.id;
    setTemplateFormMsg("");
    try {
      await requestJson(`/interviews/templates/${targetId}/`, {
        method: "DELETE",
        token: accessToken,
      });
      setTemplates((prev) => prev.filter((item) => item.id !== tpl.id && item.db_id !== targetId));
      if (editingTemplate && (editingTemplate.id === tpl.id || editingTemplate.db_id === targetId)) {
        setEditingTemplate(null);
      }
      setTemplateFormMsg("Template deleted.");
    } catch (error) {
      setTemplateFormMsg(error.message);
    }
  }

  async function handleGoogleLogin() {
    setAuthError("");
    if (googleLoginInFlightRef.current) {
      return;
    }
    let activeConfig = googleOAuthConfig;
    if (!activeConfig.configured || !activeConfig.client_id) {
      try {
        const fresh = await requestJson("/auth/oauth/google/");
        if (fresh && typeof fresh === "object") {
          activeConfig = fresh;
          setGoogleOAuthConfig(fresh);
        }
      } catch {
        // Keep existing config fallback.
      }
    }
    if (!activeConfig.configured || !activeConfig.client_id) {
      setAuthError(
        "Google OAuth2 login is not configured on this server. Set GOOGLE_OAUTH_CLIENT_ID in backend/.env to enable Continue with Google.",
      );
      return;
    }
    try {
      googleLoginInFlightRef.current = true;
      const gsi = await loadGoogleGsiScript();
      if (gsiInitializedClientIdRef.current !== activeConfig.client_id) {
        gsi.initialize({
          client_id: activeConfig.client_id,
          use_fedcm_for_button: false,
          callback: (response) => {
            if (response?.credential) {
              exchangeGoogleIdToken(response.credential);
            } else {
              setAuthError("Google sign-in did not return an ID token.");
            }
          },
        });
        gsiInitializedClientIdRef.current = activeConfig.client_id;
      }
      gsi.prompt((notification) => {
        if (notification?.isNotDisplayed?.() || notification?.isSkippedMoment?.()) {
          googleLoginInFlightRef.current = false;
        }
      });
    } catch (error) {
      googleLoginInFlightRef.current = false;
      setAuthError(error.message || "Google Sign-In could not be started.");
    }
  }

  async function handleOpenInterview(interviewId) {
    setInterviewError("");
    try {
      if (selectedInterview?.status === "IN_PROGRESS") {
        stopAndUploadRecording();
      }
      await loadInterview(interviewId);
      setActiveNav("practice");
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

    const canvas = document.createElement("canvas");
    canvas.width = Math.min(320, video.videoWidth || 320);
    canvas.height = Math.min(240, video.videoHeight || 240);
    const context = canvas.getContext("2d", { willReadFrequently: true });
    context?.drawImage(video, 0, 0, canvas.width, canvas.height);
    const brightness = canvasBrightness(canvas);
    const lowLight = brightness < 55;
    const lightingStatus = lowLight ? "Low light" : "Good";

    if (window.FaceDetector) {
      if (!behaviorDetectorRef.current) {
        behaviorDetectorRef.current = new window.FaceDetector({
          fastMode: true,
          maxDetectedFaces: 5,
        });
      }
      try {
        const faces = await behaviorDetectorRef.current.detect(video);
        const stats = behaviorStatsRef.current;
        stats.samples += 1;
        if (lowLight) {
          stats.poorLightingSamples += 1;
        }
        if (faces.length === 1) {
          stats.faceSamples += 1;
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
          if (centered) {
            stats.eyeContactSamples += 1;
          }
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
            faceStatus: "Face detected",
            facePosition,
            headOrientation: centered ? "Centered in frame (approx.)" : "Off-center in frame (approx.)",
            gazeStatus: "Unavailable live (post-interview MediaPipe)",
            lightingStatus,
          });
        } else if (faces.length > 1) {
          stats.multipleFaceSamples += 1;
          setLiveMetrics({
            engineLabel: "Browser FaceDetector (framing only)",
            faceStatus: "Multiple faces",
            facePosition: "Multiple",
            headOrientation: "Unavailable",
            gazeStatus: "Unavailable live (post-interview MediaPipe)",
            lightingStatus,
          });
        } else {
          setLiveMetrics({
            engineLabel: "Browser FaceDetector (framing only)",
            faceStatus: "Not detected",
            facePosition: "Unavailable",
            headOrientation: "Unavailable",
            gazeStatus: "Unavailable live (post-interview MediaPipe)",
            lightingStatus,
          });
        }
      } catch {
        setMediaError(
          "Webcam face tracking was interrupted. The interview can continue.",
        );
      }
      return;
    }

    // Fallback when window.FaceDetector is unsupported: local approximate framing estimator.
    const approx = estimateApproximateFraming(canvas);
    const stats = behaviorStatsRef.current;
    stats.samples += 1;
    if (lowLight) {
      stats.poorLightingSamples += 1;
    }
    if (approx?.detected) {
      stats.faceSamples += 1;
      const dx = approx.nx - 0.5;
      const dy = approx.ny - 0.5;
      const centered = Math.abs(dx) < 0.22 && Math.abs(dy) < 0.25;
      if (centered) {
        stats.eyeContactSamples += 1;
      }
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
        faceStatus: "Face detected",
        facePosition,
        headOrientation: centered ? "Centered in frame (approx.)" : "Off-center in frame (approx.)",
        gazeStatus: "Unavailable live (post-interview MediaPipe)",
        lightingStatus,
      });
    } else {
      setLiveMetrics({
        engineLabel: "Local framing estimator (no iris tracking)",
        faceStatus: "Not detected",
        facePosition: "Unavailable",
        headOrientation: "Unavailable",
        gazeStatus: "Unavailable live (post-interview MediaPipe)",
        lightingStatus,
      });
    }
  }

  async function submitBehaviorMetrics(interviewId) {
    const stats = behaviorStatsRef.current;
    if (!stats.samples) {
      return;
    }
    const faceVisiblePercentage = stats.samples
      ? (stats.faceSamples / stats.samples) * 100
      : 0;
    try {
      await requestJson(`/interviews/${interviewId}/behavioral/`, {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({
          face_visible_percentage: Number(faceVisiblePercentage.toFixed(2)),
          eye_contact_percentage: null,
          facial_engagement_percentage: Number(
            faceVisiblePercentage.toFixed(2),
          ),
          attention_percentage: Number(
            Math.max(
              0,
              (
                ((stats.faceSamples - stats.multipleFaceSamples)
                  / stats.samples)
                * 100
              ),
            ).toFixed(2),
          ),
          face_detected_samples: stats.faceSamples,
          multiple_face_samples: stats.multipleFaceSamples,
          poor_lighting_samples: stats.poorLightingSamples,
          tracking_status: "PARTIAL",
          observations: {
            framing_only: true,
            eye_gaze_supported: false,
            approximate_eye_contact:
              "Live browser framing only; face centering is not used as proof of eye contact or confidence.",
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
    setTrackingActive(true);
    if (videoPreviewRef.current) {
      sampleBehaviorFrame(videoPreviewRef.current);
    }
    behaviorIntervalRef.current = window.setInterval(() => {
      if (videoPreviewRef.current && selectedInterview?.status !== "PAUSED") {
        sampleBehaviorFrame(videoPreviewRef.current);
      }
    }, 2500);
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
      behaviorStatsRef.current = {
        samples: 0,
        faceSamples: 0,
        multipleFaceSamples: 0,
        poorLightingSamples: 0,
        eyeContactSamples: 0,
      };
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
      const requestPayload = {
        resume: Number(resumeId),
        target_role: String(form.get("target_role") || "").trim(),
        interview_type: String(form.get("interview_type") || ""),
        difficulty: String(form.get("difficulty") || ""),
        total_questions: Number(form.get("total_questions")),
        ai_consent: generationAiConsent,
      };
      if (domainVal) {
        requestPayload.domain = domainVal;
      }
      if (timeLimitVal && !isNaN(Number(timeLimitVal))) {
        requestPayload.time_limit_seconds = Number(timeLimitVal);
      }

      const interview = await requestJson("/interviews/generate/", {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(requestPayload),
      });
      setInterviews((current) => [interview, ...current]);
      await loadInterview(interview.id);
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

  async function handleReportDownload(interviewId) {
    setAssessmentError("");
    try {
      const response = await authenticatedFetch(
        `/interviews/${interviewId}/report/`,
        {},
      );
      if (!response.ok) {
        throw new Error(`Report download failed with status ${response.status}.`);
      }
      const blob = await response.blob();
      const fileUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = fileUrl;
      link.download = `smarthire-report-${interviewId}.html`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(fileUrl), 30000);
    } catch (error) {
      setAssessmentError(error.message);
    }
  }

  async function handleMarkNotificationsRead() {
    try {
      await requestJson("/interviews/notifications/read/", {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({}),
      });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // Ignore notification mark-read errors silently.
    }
  }

  async function handleAdminCreateRecruiter(event) {
    event.preventDefault();
    setRecruiterCreateMsg("");
    setRecruiterCreateError("");
    const formEl = event.currentTarget;
    const form = new FormData(formEl);
    const payload = {
      username: String(form.get("username") || "").trim(),
      email: String(form.get("email") || "").trim(),
      first_name: String(form.get("first_name") || "").trim(),
      last_name: String(form.get("last_name") || "").trim(),
      password: String(form.get("password") || ""),
    };
    try {
      const created = await requestJson("/auth/admin/users/", {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(payload),
      });
      setAdminUsers((prev) => [created, ...prev]);
      setRecruiterCreateMsg(`Recruiter account "${created.username}" created.`);
      formEl.reset();
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setRecruiterCreateError(error.message);
    }
  }

  async function handleAdminUpdateUser(userId, patch) {
    try {
      const updated = await requestJson(`/auth/admin/users/${userId}/`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify(patch),
      });
      setAdminUsers((prev) =>
        prev.map((u) => (u.id === userId ? { ...u, ...updated } : u)),
      );
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setDashboardError(error.message);
    }
  }

  async function handleAdminUpdateSettings(event) {
    event.preventDefault();
    setAdminSettingsMsg("");
    const form = new FormData(event.currentTarget);
    const payload = {
      ai_provider: String(form.get("ai_provider") || "gemini"),
      gemini_model: String(form.get("gemini_model") || "gemini-2.5-flash").trim(),
      allow_ai_fallback: form.get("allow_ai_fallback") === "on",
      default_question_count: Number(form.get("default_question_count") || 5),
      default_time_limit_seconds: Number(form.get("default_time_limit_seconds") || 900),
      max_recording_mb: Number(form.get("max_recording_mb") || 100),
    };
    try {
      const updated = await requestJson("/interviews/admin/settings/", {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify(payload),
      });
      setAdminSettings(updated);
      setAdminSettingsMsg("Platform settings saved.");
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setAdminSettingsMsg(error.message);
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
        stopAndUploadRecording();
      }
    } catch (error) {
      setInterviewError(error.message);
    } finally {
      setIsSubmittingAnswer(false);
      setAnswerAiConsent(false);
    }
  }

  if (authChecking) {
    return (
      <main className="auth-page">
        <p className="loading-message">Loading your SmartHire workspace...</p>
      </main>
    );
  }

  if (!accessToken) {
    return (
      <main className="auth-page">
        <a className="auth-brand" href="/" aria-label="SmartHire AI home">
          <span className="brand-mark">S</span>
          <span>
            SmartHire<span className="brand-light"> AI</span>
          </span>
        </a>
        <section className="auth-card">
          <div className="role-portal-grid" role="group" aria-label="Select login portal">
            {[
              {
                role: "CANDIDATE",
                label: "Candidate",
                caption: "Practice & reports",
                variant: "candidate",
                icon: (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                    <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" strokeLinecap="round" strokeLinejoin="round" />
                    <circle cx="12" cy="7" r="4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                ),
              },
              {
                role: "RECRUITER",
                label: "Recruiter",
                caption: "Reviews & templates",
                variant: "recruiter",
                icon: (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                    <rect x="2" y="7" width="20" height="14" rx="2" strokeLinecap="round" strokeLinejoin="round" />
                    <path d="M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                ),
              },
              {
                role: "ADMIN",
                label: "Admin",
                caption: "Users & platform",
                variant: "admin",
                icon: (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                ),
              },
            ].map((portal) => {
              const isSelected = selectedLoginRole === portal.role;
              return (
                <button
                  key={portal.role}
                  type="button"
                  aria-pressed={isSelected}
                  className={`role-portal-card role-portal-${portal.variant}${isSelected ? " active" : ""}`}
                  onClick={() => {
                    setSelectedLoginRole(portal.role);
                    setAuthError("");
                    if (portal.role !== "CANDIDATE" && authMode === "register") {
                      setAuthMode("login");
                    }
                  }}
                >
                  <span className="role-portal-icon">{portal.icon}</span>
                  <strong className="role-portal-title">{portal.label}</strong>
                  <span className="role-portal-caption">{portal.caption}</span>
                </button>
              );
            })}
          </div>
          <p className="eyebrow">
            {selectedLoginRole === "ADMIN"
              ? "ADMIN PORTAL"
              : selectedLoginRole === "RECRUITER"
                ? "RECRUITER PORTAL"
                : "CANDIDATE WORKSPACE"}
          </p>
          <h1>
            {authMode === "register" && selectedLoginRole === "CANDIDATE"
              ? "Create your candidate account."
              : selectedLoginRole === "ADMIN"
                ? "Admin sign in."
                : selectedLoginRole === "RECRUITER"
                  ? "Recruiter sign in."
                  : "Welcome back."}
          </h1>
          <p className="auth-description">
            {authMode === "register" && selectedLoginRole === "CANDIDATE"
              ? "Set up your account to organize your interview preparation."
              : selectedLoginRole === "ADMIN"
                ? "Sign in with your administrator credentials to manage users, settings, and platform activity."
                : selectedLoginRole === "RECRUITER"
                  ? "Sign in with your recruiter credentials to compare candidates, manage templates, and inspect sessions."
                  : "Sign in to continue preparing for your next interview."}
          </p>

          <form className="auth-form" onSubmit={handleAuthSubmit}>
            {authMode === "register" && selectedLoginRole === "CANDIDATE" && (
              <>
                <label>
                  First name
                  <input
                    autoComplete="given-name"
                    name="first_name"
                    required
                  />
                </label>
                <label>
                  Last name
                  <input
                    autoComplete="family-name"
                    name="last_name"
                    required
                  />
                </label>
                <label>
                  Email
                  <input
                    autoComplete="email"
                    name="email"
                    type="email"
                    required
                  />
                </label>
              </>
            )}
            <label>
              Username
              <input
                autoComplete="username"
                name="username"
                placeholder="Username or email"
                required
              />
            </label>
            <label>
              Password
              <span className="password-input-wrap">
                <input
                  autoComplete={
                    authMode === "login" ? "current-password" : "new-password"
                  }
                  minLength={8}
                  name="password"
                  type={showPassword ? "text" : "password"}
                  required
                />
                <button
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  aria-pressed={showPassword}
                  className="password-toggle"
                  onClick={() => setShowPassword((visible) => !visible)}
                  type="button"
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </span>
            </label>
            {authError && (
              <p className="form-message error" role="alert">
                {authError}
              </p>
            )}
            <button className="primary-button" disabled={isSubmitting}>
              {isSubmitting
                ? "Please wait..."
                : authMode === "login"
                  ? "Sign in"
                  : "Create account"}
            </button>
          </form>

          {selectedLoginRole === "CANDIDATE" && (
            <>
              <div className="oauth-divider">
                <span>or</span>
              </div>
              {googleOAuthConfig.configured && (
                <div
                  ref={googleButtonContainerRef}
                  className="google-gsi-container"
                  style={{ display: gsiButtonRendered ? "flex" : "none", justifyContent: "center" }}
                />
              )}
              {!gsiButtonRendered && (
                <button
                  type="button"
                  className="secondary-button google-oauth-button"
                  disabled={isSubmitting}
                  onClick={handleGoogleLogin}
                >
                  Continue with Google
                </button>
              )}

              <p className="auth-switch">
                {authMode === "login"
                  ? "New to SmartHire AI?"
                  : "Already have an account?"}{" "}
                <button
                  className="text-button"
                  onClick={() => {
                    setAuthMode(authMode === "login" ? "register" : "login");
                    setAuthError("");
                  }}
                  type="button"
                >
                  {authMode === "login" ? "Create an account" : "Sign in"}
                </button>
              </p>
            </>
          )}
        </section>
        <p className="auth-footnote">
          {selectedLoginRole === "CANDIDATE"
            ? "Candidate accounts are created with the candidate role."
            : `${selectedLoginRole === "ADMIN" ? "Administrator" : "Recruiter"} access requires an authorized backend account.`}
        </p>
      </main>
    );
  }

  const displayName =
    [profile?.first_name, profile?.last_name].filter(Boolean).join(" ") ||
    profile?.username ||
    "Candidate";
  const initials = displayName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();

  return (
    <div className="app-shell">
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
              <span className="role-badge">Candidate</span>
            </section>

            <section className="summary-grid" aria-label="Candidate summary">
              <article className="summary-card">
                <span className="card-icon purple">P</span>
                <p className="card-label">Profile status</p>
                <h2>{displayName}</h2>
                <p className="muted">{profile?.email}</p>
              </article>
              <article className="summary-card">
                <span className="card-icon green">R</span>
                <p className="card-label">Resume library</p>
                <h2>
                  {resumes.length
                    ? `${resumes.length} resume${resumes.length === 1 ? "" : "s"} uploaded`
                    : "No resume uploaded"}
                </h2>
                <p className="muted">PDF files up to 10 MB are supported.</p>
              </article>
              <article className="summary-card">
                <span className="card-icon orange">I</span>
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
                {analyticsData?.trends?.some((t) => t.overall_score != null) && (
                  <div className="trends-chart-wrap">
                    <p className="eyebrow" style={{ marginBottom: 8 }}>OVERALL SCORE TREND</p>
                    <div className="trends-bar-chart" role="img" aria-label="Historical overall score chart">
                      {analyticsData.trends
                        .filter((t) => t.overall_score != null)
                        .map((t) => (
                          <div className="trend-bar-col" key={`bar-${t.id}`}>
                            <span className="trend-bar-val">{t.overall_score}</span>
                            <div
                              className="trend-bar-fill"
                              style={{ height: `${Math.max(8, Math.round(t.overall_score))}%` }}
                              title={`${t.target_role}: ${t.overall_score}`}
                            />
                            <span className="trend-bar-label">{t.target_role.slice(0, 10)}</span>
                          </div>
                        ))}
                    </div>
                  </div>
                )}
                {analyticsData?.category_averages && (
                  <div className="metric-grid" style={{ marginTop: 16 }}>
                    <article className="metric-card">
                      <span>Communication avg</span>
                      <strong>{analyticsData.category_averages.communication ?? "Unavailable"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Confidence avg</span>
                      <strong>{analyticsData.category_averages.confidence ?? "Unavailable"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Technical avg</span>
                      <strong>
                        {analyticsData.category_averages.technical ??
                          analyticsData.category_averages.technical_relevance ??
                          "Unavailable"}
                      </strong>
                    </article>
                    <article className="metric-card">
                      <span>Professionalism avg</span>
                      <strong>{analyticsData.category_averages.professionalism ?? "Unavailable"}</strong>
                    </article>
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
            {resumes.length > 0 && (
              <ul className="resume-list" aria-label="Uploaded resumes">
                {resumes.map((resume) => (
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
            )}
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
                </div>
              </div>
            </div>

            <div className="interview-form-row">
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
                  value={totalQuestions}
                  onChange={(event) => setTotalQuestions(Number(event.target.value))}
                  name="total_questions"
                >
                  {[3, 5, 7, 10].map((count) => (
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
              {interviews.length ? (
                <ul className="history-grid">
                  {interviews.map((interview) => (
                    <li className="history-session-card" key={interview.id}>
                      <div>
                        <strong>{interview.target_role}</strong>
                        <p className="muted" style={{ margin: "4px 0" }}>
                          {interview.interview_type} · {interview.difficulty} · {interview.status.replaceAll("_", " ")}
                        </p>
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

          {selectedInterview && (
            <section className="interview-room" aria-live="polite">
              <div>
                <p className="eyebrow">INTERVIEW ROOM</p>
                <h3>{selectedInterview.target_role}</h3>
                <p className="muted">
                  {selectedInterview.interview_type} ·{" "}
                  {selectedInterview.difficulty}
                  {selectedInterview.domain && ` · ${selectedInterview.domain.replace("_", " ")}`}
                  {" · "}{selectedInterview.status.replaceAll("_", " ")}
                </p>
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
                          onClick={() => handleReportDownload(selectedInterview.id)}
                        >
                          Download report
                        </button>
                      </div>
                    </div>
                    {assessmentError && (
                      <p className="form-message error" role="alert">
                        {assessmentError}
                      </p>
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
                                          : "Score unavailable"}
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
                            onClick={requestVideoAnalysis}
                          >
                            {isAnalyzingVideo
                              ? "Analyzing video..."
                              : "Analyze video (eye-gaze & expressions)"}
                          </button>
                          <button
                            className="secondary-button"
                            type="button"
                            disabled={isRequestingTranscript}
                            onClick={requestTranscript}
                          >
                            {isRequestingTranscript
                              ? "Requesting transcription..."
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

        {profile?.role === "RECRUITER" && (
          <>
            {activeNav === "recruiter-overview" && (
              <section className="panel recruiter-panel" id="recruiter-overview">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">RECRUITER INTELLIGENCE</p>
                    <h2>Candidate Assessment Overview</h2>
                  </div>
                  <span className="step-count">{recruiterCandidates.length} candidate(s)</span>
                </div>
                <div className="metric-grid">
                  <article className="metric-card">
                    <span>Candidates</span>
                    <strong>{recruiterCandidates.length}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Total Interviews</span>
                    <strong>{recruiterCandidates.reduce((s, c) => s + (c.total_interviews || 0), 0)}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Completed Sessions</span>
                    <strong>{recruiterCandidates.reduce((s, c) => s + (c.completed_interviews || 0), 0)}</strong>
                  </article>
                </div>
                {recruiterCandidates.length ? (
                  <table className="recruiter-candidates-table">
                    <thead>
                      <tr>
                        <th>Candidate</th>
                        <th>Email</th>
                        <th>Completed</th>
                        <th>Avg Score</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recruiterCandidates.map((cand) => (
                        <tr key={cand.id}>
                          <td><strong>{cand.first_name || cand.last_name ? `${cand.first_name} ${cand.last_name}`.trim() : cand.username}</strong></td>
                          <td>{cand.email}</td>
                          <td>{cand.completed_interviews} / {cand.total_interviews}</td>
                          <td>{cand.average_score ?? "Unavailable"}</td>
                          <td>
                            {cand.latest_interview_id ? (
                              <div className="session-controls">
                                <button
                                  className="text-button"
                                  type="button"
                                  onClick={() => handleRecruiterInspectInterview(cand.latest_interview_id)}
                                >
                                  Inspect #{cand.latest_interview_id}
                                </button>
                                <button
                                  className="text-button"
                                  type="button"
                                  onClick={() => handleReportDownload(cand.latest_interview_id)}
                                >
                                  Report
                                </button>
                              </div>
                            ) : (
                              <span className="muted">No sessions</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="muted">No candidate practice sessions registered yet.</p>
                )}
              </section>
            )}

            {activeNav === "recruiter-compare" && (
              <section className="panel recruiter-panel" id="recruiter-compare">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">RECRUITER ANALYTICS</p>
                    <h2>Candidate Performance Comparison</h2>
                  </div>
                </div>
                {recruiterCandidates.length ? (
                  <>
                    <table className="recruiter-candidates-table">
                      <thead>
                        <tr>
                          <th>Compare</th>
                          <th>Candidate</th>
                          <th>Latest Score</th>
                          <th>Average Score</th>
                          <th>Communication</th>
                          <th>Technical</th>
                          <th>Skills</th>
                        </tr>
                      </thead>
                      <tbody>
                        {recruiterCandidates.map((cand) => {
                          const isChecked = selectedCompareIds.includes(cand.id);
                          return (
                            <tr key={`cmp-${cand.id}`}>
                              <td>
                                <input
                                  type="checkbox"
                                  aria-label={`Compare ${cand.name || cand.username}`}
                                  checked={isChecked}
                                  onChange={() => toggleCompareCandidate(cand.id)}
                                />
                              </td>
                              <td><strong>{cand.name || cand.username}</strong></td>
                              <td>{cand.latest_score ?? "Unavailable"}</td>
                              <td>{cand.average_score ?? "Unavailable"}</td>
                              <td>{cand.category_scores?.communication ?? "Unavailable"}</td>
                              <td>{cand.category_scores?.technical ?? "Unavailable"}</td>
                              <td>
                                {cand.skills?.length
                                  ? cand.skills.slice(0, 4).join(", ")
                                  : "None extracted"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                    {(() => {
                      const compared = selectedCompareIds.length
                        ? recruiterCandidates.filter((c) => selectedCompareIds.includes(c.id))
                        : recruiterCandidates.slice(0, 3);
                      return (
                        compared.length > 0 && (
                          <div className="trends-chart-wrap" style={{ marginTop: 16 }}>
                            <p className="eyebrow" style={{ marginBottom: 8 }}>
                              SIDE-BY-SIDE SCORE COMPARISON ({compared.length})
                            </p>
                            <div className="trends-bar-chart" role="img" aria-label="Candidate comparison chart">
                              {compared.map((cand) => {
                                const val = cand.average_score ?? cand.latest_score ?? 0;
                                return (
                                  <div className="trend-bar-col" key={`cmp-bar-${cand.id}`}>
                                    <span className="trend-bar-val">{val || "N/A"}</span>
                                    <div
                                      className="trend-bar-fill"
                                      style={{ height: `${Math.max(8, Math.round(Number(val) || 0))}%` }}
                                      title={`${cand.name || cand.username}: ${val}`}
                                    />
                                    <span className="trend-bar-label">
                                      {(cand.name || cand.username || "").slice(0, 12)}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )
                      );
                    })()}
                  </>
                ) : (
                  <p className="muted">No candidate data available for comparison.</p>
                )}
              </section>
            )}

            {activeNav === "recruiter-templates" && (
              <section className="panel recruiter-panel" id="recruiter-templates">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">INTERVIEW TEMPLATES</p>
                    <h2>Create &amp; Manage Templates</h2>
                  </div>
                  <span className="step-count">{templates.length} template(s)</span>
                </div>
                <form
                  key={editingTemplate?.id || "new-template"}
                  className="configurator-card"
                  onSubmit={handleCreateTemplate}
                  style={{ marginBottom: 16 }}
                >
                  <div className="interview-form-row">
                    <label>
                      Template name
                      <input
                        name="name"
                        required
                        defaultValue={editingTemplate?.name || ""}
                        placeholder="e.g. Senior Backend Screen"
                      />
                    </label>
                    <label>
                      Interview type
                      <select
                        name="interview_type"
                        defaultValue={editingTemplate?.interview_type || "TECHNICAL"}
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
                        name="difficulty"
                        defaultValue={editingTemplate?.difficulty || "MEDIUM"}
                      >
                        <option value="EASY">Beginner</option>
                        <option value="MEDIUM">Intermediate</option>
                        <option value="HARD">Advanced</option>
                      </select>
                    </label>
                  </div>
                  <label>
                    Description
                    <input
                      name="description"
                      defaultValue={editingTemplate?.description || ""}
                      placeholder="Short summary of focus areas"
                    />
                  </label>
                  <div className="interview-form-row">
                    <label>
                      Questions (1-10)
                      <input
                        name="total_questions"
                        type="number"
                        min="1"
                        max="10"
                        defaultValue={editingTemplate?.total_questions || 5}
                      />
                    </label>
                    <label>
                      Time limit (seconds)
                      <input
                        name="time_limit_seconds"
                        type="number"
                        min="60"
                        max="7200"
                        defaultValue={editingTemplate?.time_limit_seconds || 900}
                      />
                    </label>
                  </div>
                  {templateFormMsg && <p className="muted" role="status">{templateFormMsg}</p>}
                  <div style={{ display: "flex", gap: 8 }}>
                    <button className="primary-button" type="submit">
                      {editingTemplate ? "Save template changes" : "Create template"}
                    </button>
                    {editingTemplate && (
                      <button
                        className="text-button"
                        type="button"
                        onClick={() => setEditingTemplate(null)}
                      >
                        Cancel edit
                      </button>
                    )}
                  </div>
                </form>
                <div className="template-grid">
                  {templates.map((tpl) => (
                    <div className="template-card" key={tpl.id}>
                      <strong>{tpl.name}</strong>
                      <p>{tpl.description}</p>
                      <span className="template-meta">{tpl.interview_type} · {tpl.difficulty} · {tpl.total_questions} q</span>
                      {(tpl.custom || tpl.db_id || typeof tpl.id === "number") && (
                        <div style={{ display: "flex", gap: 10, marginTop: 8 }}>
                          <button
                            type="button"
                            className="text-button"
                            onClick={() => setEditingTemplate(tpl)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="text-button"
                            onClick={() => handleDeleteTemplate(tpl)}
                          >
                            Delete
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {activeNav === "recruiter-sessions" && (
              <section className="panel recruiter-panel" id="recruiter-sessions">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">SESSION MONITOR</p>
                    <h2>Candidate Session Inspection</h2>
                  </div>
                  <span className="step-count">{recruiterSessions.length} session(s)</span>
                </div>
                {recruiterSessions.length > 0 && (
                  <table className="recruiter-candidates-table" style={{ marginBottom: 16 }}>
                    <thead>
                      <tr>
                        <th>Candidate</th>
                        <th>Role &amp; Track</th>
                        <th>Status</th>
                        <th>Progress</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recruiterSessions.slice(0, 15).map((sess) => (
                        <tr key={`rsess-${sess.id}`}>
                          <td>{sess.candidate_name || sess.candidate_username}</td>
                          <td>{sess.target_role} · {sess.interview_type}</td>
                          <td>{sess.status}</td>
                          <td>{sess.answered_questions}/{sess.total_questions}</td>
                          <td>
                            <button
                              type="button"
                              className="text-button"
                              onClick={() => handleRecruiterInspectInterview(sess.id)}
                            >
                              Inspect
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {selectedInterview ? (
                  <div>
                    <h3>{selectedInterview.target_role} ({selectedInterview.status})</h3>
                    <p className="muted">{selectedInterview.interview_type} · {selectedInterview.difficulty}</p>
                    {recruiterInspectAssessment && (
                      <div className="metric-grid" style={{ marginTop: 12, marginBottom: 12 }}>
                        <article className="metric-card">
                          <span>Overall Score</span>
                          <strong>{recruiterInspectAssessment.overall_score ?? "Unavailable"}</strong>
                        </article>
                        <article className="metric-card">
                          <span>Communication</span>
                          <strong>{recruiterInspectAssessment.communication_score ?? "Unavailable"}</strong>
                        </article>
                        <article className="metric-card">
                          <span>Technical</span>
                          <strong>
                            {recruiterInspectAssessment.technical_score ??
                              recruiterInspectAssessment.technical_relevance_score ??
                              "Unavailable"}
                          </strong>
                        </article>
                        <article className="metric-card">
                          <span>Rating</span>
                          <strong>
                            {recruiterInspectAssessment.rating ||
                              recruiterInspectAssessment.performance_rating ||
                              "Pending"}
                          </strong>
                        </article>
                      </div>
                    )}
                    {recruiterInspectFeedback?.summary && (
                      <p className="muted" style={{ marginBottom: 10 }}>
                        Feedback: {recruiterInspectFeedback.summary}
                      </p>
                    )}
                    {interviewQuestions.map((q) => (
                      <article className="evaluation-card" key={q.id} style={{ marginTop: 10 }}>
                        <h4>Q{q.order}: {q.question_text}</h4>
                        <p>{q.answer?.answer_text || "No answer submitted yet."}</p>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="muted">Select a session above or from Recruiter Overview to inspect details.</p>
                )}
              </section>
            )}
          </>
        )}

        {profile?.role === "ADMIN" && (
          <>
            {activeNav === "admin-overview" && (
              <section className="panel recruiter-panel" id="admin-overview">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">PLATFORM ADMINISTRATION</p>
                    <h2>Platform Overview &amp; Activity</h2>
                  </div>
                </div>
                {adminOverview ? (
                  <>
                    <div className="metric-grid">
                      <article className="metric-card">
                        <span>Total Users</span>
                        <strong>{adminOverview.users?.total ?? 0}</strong>
                      </article>
                      <article className="metric-card">
                        <span>Candidates</span>
                        <strong>{adminOverview.users?.candidates ?? 0}</strong>
                      </article>
                      <article className="metric-card">
                        <span>Recruiters</span>
                        <strong>{adminOverview.users?.recruiters ?? 0}</strong>
                      </article>
                      <article className="metric-card">
                        <span>Completed Interviews</span>
                        <strong>{adminOverview.interviews?.completed ?? 0}</strong>
                      </article>
                      <article className="metric-card">
                        <span>Platform Avg Score</span>
                        <strong>{adminOverview.interviews?.average_score ?? "Unavailable"}</strong>
                      </article>
                    </div>
                    <div className="resume-detail-grid" style={{ marginTop: 16 }}>
                      <div className="resume-subcard">
                        <h4>Recent System Activity</h4>
                        {adminActivity.length > 0 ? (
                          <ul className="interview-list">
                            {adminActivity.slice(0, 8).map((log) => (
                              <li className="interview-item" key={`act-${log.id}`}>
                                <div>
                                  <strong>{log.action}</strong>
                                  <span>{log.actor || log.actor_username || "system"} · {log.target || "platform"}</span>
                                </div>
                                <span className="source-badge">
                                  {new Date(log.created_at).toLocaleDateString()}
                                </span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="muted">No system activity recorded yet.</p>
                        )}
                      </div>
                    </div>
                  </>
                ) : (
                  <p className="muted">Loading platform overview...</p>
                )}
              </section>
            )}

            {activeNav === "admin-users" && (
              <section className="panel recruiter-panel" id="admin-users">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">USER &amp; RECRUITER MANAGEMENT</p>
                    <h2>Accounts &amp; Role Assignments</h2>
                  </div>
                  <span className="step-count">{adminUsers.length} user(s)</span>
                </div>
                <form className="configurator-card" onSubmit={handleAdminCreateRecruiter} style={{ marginBottom: 16 }}>
                  <h3>Create Recruiter Account</h3>
                  <div className="interview-form-row">
                    <label>
                      Recruiter username
                      <input name="username" required placeholder="e.g. recruiter_jane" />
                    </label>
                    <label>
                      Recruiter email
                      <input name="email" type="email" required placeholder="jane@company.com" />
                    </label>
                    <label>
                      Temporary password
                      <input name="password" type="password" minLength={8} required placeholder="Min 8 chars" />
                    </label>
                  </div>
                  <div className="interview-form-row">
                    <label>
                      First name
                      <input name="first_name" placeholder="Jane" />
                    </label>
                    <label>
                      Last name
                      <input name="last_name" placeholder="Doe" />
                    </label>
                  </div>
                  {recruiterCreateError && (
                    <p className="form-message error" role="alert">{recruiterCreateError}</p>
                  )}
                  {recruiterCreateMsg && (
                    <p className="muted" role="status">{recruiterCreateMsg}</p>
                  )}
                  <button className="primary-button" type="submit">Create recruiter account</button>
                </form>
                <div className="interview-form-row" style={{ marginBottom: 12 }}>
                  <label>
                    Search users
                    <input
                      type="search"
                      placeholder="Filter by username or email"
                      value={adminUserSearch}
                      onChange={(e) => setAdminUserSearch(e.target.value)}
                    />
                  </label>
                  <label>
                    Role filter
                    <select
                      aria-label="Filter users by role"
                      value={adminUserRoleFilter}
                      onChange={(e) => setAdminUserRoleFilter(e.target.value)}
                    >
                      <option value="ALL">All roles</option>
                      <option value="CANDIDATE">CANDIDATE</option>
                      <option value="RECRUITER">RECRUITER</option>
                      <option value="ADMIN">ADMIN</option>
                    </select>
                  </label>
                </div>
                {adminUsers.length > 0 ? (
                  <table className="recruiter-candidates-table">
                    <thead>
                      <tr>
                        <th>Username</th>
                        <th>Email</th>
                        <th>Role</th>
                        <th>Status</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {adminUsers
                        .filter((u) => {
                          const q = adminUserSearch.trim().toLowerCase();
                          const matchesSearch =
                            !q ||
                            String(u.username || "").toLowerCase().includes(q) ||
                            String(u.email || "").toLowerCase().includes(q);
                          const matchesRole =
                            adminUserRoleFilter === "ALL" || u.role === adminUserRoleFilter;
                          return matchesSearch && matchesRole;
                        })
                        .map((u) => (
                        <tr key={u.id}>
                          <td>{u.username}</td>
                          <td>{u.email}</td>
                          <td>
                            {u.id !== profile?.id ? (
                              <select
                                aria-label={`Role for ${u.username}`}
                                value={u.role}
                                onChange={(e) => handleAdminUpdateUser(u.id, { role: e.target.value })}
                              >
                                <option value="CANDIDATE">CANDIDATE</option>
                                <option value="RECRUITER">RECRUITER</option>
                                <option value="ADMIN">ADMIN</option>
                              </select>
                            ) : (
                              u.role
                            )}
                          </td>
                          <td>{u.is_active ? "Active" : "Disabled"}</td>
                          <td>
                            {u.id !== profile?.id && (
                              <button
                                type="button"
                                className="text-button"
                                onClick={() =>
                                  handleAdminUpdateUser(u.id, { is_active: !u.is_active })
                                }
                              >
                                {u.is_active ? "Disable" : "Enable"}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="muted">No user accounts found.</p>
                )}
              </section>
            )}

            {activeNav === "admin-config" && (
              <section className="panel recruiter-panel" id="admin-config">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">SYSTEM SETTINGS</p>
                    <h2>AI &amp; Service Configuration</h2>
                  </div>
                </div>
                {adminOverview?.configuration ? (
                  <div className="metric-grid" style={{ marginBottom: 16 }}>
                    <article className="metric-card">
                      <span>Gemini AI</span>
                      <strong>{adminOverview.configuration.gemini_configured ? "Configured" : "Fallback Only"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Speech Provider</span>
                      <strong>{adminOverview.configuration.speech_provider}</strong>
                    </article>
                    <article className="metric-card">
                      <span>SMTP Email</span>
                      <strong>{adminOverview.configuration.smtp_configured ? "Configured" : "Not Configured"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Google OAuth2</span>
                      <strong>{adminOverview.configuration.google_oauth_configured ? "Configured" : "Not Configured"}</strong>
                    </article>
                  </div>
                ) : (
                  <p className="muted">Configuration summary unavailable.</p>
                )}
                {adminSettings && (
                  <form className="configurator-card" onSubmit={handleAdminUpdateSettings}>
                    <h3>Platform &amp; AI Defaults</h3>
                    <div className="interview-form-row">
                      <label>
                        AI provider
                        <select name="ai_provider" defaultValue={adminSettings.ai_provider || "gemini"}>
                          <option value="gemini">Gemini (with fallback if enabled)</option>
                          <option value="local">Local Deterministic Fallback</option>
                        </select>
                      </label>
                      <label>
                        Gemini model
                        <input
                          name="gemini_model"
                          defaultValue={adminSettings.gemini_model || "gemini-2.5-flash"}
                        />
                      </label>
                      <label>
                        Default questions
                        <input
                          name="default_question_count"
                          type="number"
                          min="1"
                          max="15"
                          defaultValue={adminSettings.default_question_count ?? 5}
                        />
                      </label>
                    </div>
                    <div className="interview-form-row">
                      <label>
                        Default time limit (seconds)
                        <input
                          name="default_time_limit_seconds"
                          type="number"
                          min="60"
                          max="7200"
                          defaultValue={adminSettings.default_time_limit_seconds ?? 900}
                        />
                      </label>
                      <label>
                        Max recording size (MB)
                        <input
                          name="max_recording_mb"
                          type="number"
                          min="10"
                          max="500"
                          defaultValue={adminSettings.max_recording_mb ?? 100}
                        />
                      </label>
                      <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 22 }}>
                        <input
                          name="allow_ai_fallback"
                          type="checkbox"
                          defaultChecked={Boolean(adminSettings.allow_ai_fallback)}
                        />
                        Allow deterministic fallback
                      </label>
                    </div>
                    {adminSettingsMsg && <p className="muted" role="status">{adminSettingsMsg}</p>}
                    <button className="primary-button" type="submit">Save platform settings</button>
                  </form>
                )}
              </section>
            )}
          </>
        )}

        <footer className="page-footer">
          <span>SmartHire AI</span>
          <span>Candidate preparation workspace</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
