import {
  initializeFaceLandmarker,
  detectFacePosition,
  closeFaceLandmarker,
  type FacePositionResult,
} from "../services/faceLandmarkService";
import {
  generateInterview,
  getInterviewSession,
  submitInterviewAnswer,
  type GeneratedQuestion,
  type InterviewEvaluation,
  type InterviewType,
  type Difficulty,
  type InterviewDeliveryEvidence,
} from "../services/interviewService";
import { createLiveSpeechRecognition } from "../services/liveSpeechService";
import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  Clock3,
  BrainCircuit,
  Send,
  CheckCircle2,
  Sparkles,
  MessageSquareText,
  LoaderCircle,
  RefreshCw,
  Mic,
  MicOff,
  Camera,
  CameraOff,
  Video,
  ShieldCheck,
} from "lucide-react";
import { useLocation, useNavigate, useParams } from "react-router-dom";



import { transcribeAudio } from "../services/speechService";
import { uploadInterviewRecordings } from "../services/recordingService";

import {
  analyzeEmotionFrame,
  type EmotionAnalysisResponse,
} from "../services/emotionService";
interface InterviewConfig {
  interviewType: InterviewType;
  difficulty: Difficulty;
  domain: string;
  questionCount: number;
  resumeId: number | null;
  templateId: number | null;
}

const InterviewRoom = () => {
  function countSpokenWords(text: string): number {
  return text.match(/\b[\w'-]+\b/g)?.length ?? 0;
}

function countFillerWords(text: string): number {
  return (
    text.match(/\b(?:um+|uh+|erm+|er+|hmm+)\b/gi)?.length ?? 0
  );
}

  const navigate = useNavigate();
  const location = useLocation();
  const { sessionId } = useParams();

  const isPreview = sessionId === "preview";

   const config: InterviewConfig = {
    interviewType: location.state?.interviewType ?? "Technical",
    difficulty: location.state?.difficulty ?? "Intermediate",
    domain: location.state?.domain ?? "Java",
    questionCount: location.state?.questionCount ?? 10,
    resumeId: location.state?.resumeId ?? null,
    templateId: location.state?.templateId ?? null,
  };

  const [interviewConfig, setInterviewConfig] =
    useState<InterviewConfig>(config);

  const [questions, setQuestions] = useState<GeneratedQuestion[]>([]);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [submittedCount, setSubmittedCount] = useState(0);
const [evaluation, setEvaluation] =
  useState<InterviewEvaluation | null>(null);

const [evaluationLoading, setEvaluationLoading] = useState(false);
const [evaluationError, setEvaluationError] = useState("");

  const [loading, setLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isCompleted, setIsCompleted] = useState(false);

  const [error, setError] = useState("");
  const [submissionError, setSubmissionError] = useState("");
  const [retryKey, setRetryKey] = useState(0);

  // Continuous camera and microphone states
  const [deviceStream, setDeviceStream] = useState<MediaStream | null>(null);
  const [devicesReady, setDevicesReady] = useState(false);
  const [deviceError, setDeviceError] = useState("");
  const [deviceRetry, setDeviceRetry] = useState(0);

  const deviceStreamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  // Live facial-expression analysis
const [emotionData, setEmotionData] =
  useState<EmotionAnalysisResponse | null>(null);
const [emotionAnalysisStatus, setEmotionAnalysisStatus] =
  useState("Waiting for camera...");

const emotionRequestInProgressRef = useRef(false);
  // Camera-facing tracking states
  const [faceTrackingReady, setFaceTrackingReady] = useState(false);
  const [faceDetected, setFaceDetected] = useState(false);
  const [cameraFacing, setCameraFacing] = useState(false);
  const [facePositionMessage, setFacePositionMessage] = useState(
    "Camera analysis is loading..."
  );

  const [eyeTrackingData, setEyeTrackingData] =
  useState<FacePositionResult | null>(null);

  const faceTrackingFrameRef = useRef<number | null>(null);
  const lastFaceUpdateRef = useRef(0);

  // Session-level camera tracking evidence.
const faceTrackingMetricsRef = useRef({
  totalSamples: 0,
  faceDetectedSamples: 0,
  validGazeSamples: 0,
  cameraFacingSamples: 0,
});

// Keep spoken transcripts separate from manually typed answers.
const spokenTranscriptsRef = useRef<Record<number, string>>({});

// Per-question delivery measurements.
const answerDeliveryMetricsRef = useRef<
  Record<number, {
    word_count: number;
    filler_word_count: number;
  }>
>({});

// Save metrics only from recognized spoken answers.
const saveSpokenTranscriptEvidence = (
  questionNumber: number,
  spokenText: string
) => {
  const normalizedText = spokenText.trim();

  if (!normalizedText) return;

  spokenTranscriptsRef.current[questionNumber] = normalizedText;

  answerDeliveryMetricsRef.current[questionNumber] = {
    word_count: countSpokenWords(normalizedText),
    filler_word_count: countFillerWords(normalizedText),
  };
};

// Build evidence from all available interview samples and spoken answers.
const buildInterviewDeliveryEvidence =
  (): InterviewDeliveryEvidence => {
    const camera = faceTrackingMetricsRef.current;

    const answerMetrics = Object.values(
      answerDeliveryMetricsRef.current
    );

    const totalWordCount = answerMetrics.reduce(
      (total, item) => total + item.word_count,
      0
    );

    const fillerWordCount = answerMetrics.reduce(
      (total, item) => total + item.filler_word_count,
      0
    );

    return {
      camera_tracking: {
        total_samples: camera.totalSamples,
        face_detected_samples: camera.faceDetectedSamples,
        valid_gaze_samples: camera.validGazeSamples,
        camera_facing_samples: camera.cameraFacingSamples,

        face_detection_rate:
          camera.totalSamples > 0
            ? (camera.faceDetectedSamples / camera.totalSamples) * 100
            : 0,

        camera_facing_rate:
          camera.validGazeSamples > 0
            ? (camera.cameraFacingSamples / camera.validGazeSamples) * 100
            : 0,
      },

      speech: {
        recorded_answer_count: answerMetrics.length,
        total_word_count: totalWordCount,
        filler_word_count: fillerWordCount,

        fillers_per_100_words:
          totalWordCount > 0
            ? (fillerWordCount / totalWordCount) * 100
            : 0,
      },
    };
  };

  // Speech-to-text states
const [isRecording, setIsRecording] = useState(false);
const [isTranscribing, setIsTranscribing] = useState(false);
const [liveTranscript, setLiveTranscript] = useState("");
const [recordingError, setRecordingError] = useState("");

const mediaRecorderRef = useRef<MediaRecorder | null>(null);

const liveSpeechRef = useRef<
  ReturnType<typeof createLiveSpeechRecognition> | null
>(null);

const liveSpeechTextRef = useRef("");
const answerBeforeRecordingRef = useRef("");

const audioChunksRef = useRef<Blob[]>([]);
const mediaStreamRef = useRef<MediaStream | null>(null);

  // Full interview recording consent and states
  const [recordingConsentChecked, setRecordingConsentChecked] =
    useState(false);

  const [recordingConsent, setRecordingConsent] = useState(false);
  const [isSessionRecording, setIsSessionRecording] = useState(false);
  const [isUploadingRecordings, setIsUploadingRecordings] = useState(false);
  const [sessionRecordingError, setSessionRecordingError] = useState("");
  const [recordingsUploaded, setRecordingsUploaded] = useState(false);

  const sessionVideoRecorderRef = useRef<MediaRecorder | null>(null);
  const sessionAudioRecorderRef = useRef<MediaRecorder | null>(null);

  const sessionVideoChunksRef = useRef<Blob[]>([]);
  const sessionAudioChunksRef = useRef<Blob[]>([]);

  const sessionVideoBlobRef = useRef<Blob | null>(null);
  const sessionAudioBlobRef = useRef<Blob | null>(null);

  const recordingUploadPromiseRef = useRef<Promise<void> | null>(null);
  const recordingStartedRef = useRef(false);

  const requestStarted = useRef("");
  const timerInitializedRef = useRef(false);

  // Interview timer: one minute per question
  const [timeLeft, setTimeLeft] = useState(
    Number(config.questionCount || 10) * 60
  );

  const [timeExpired, setTimeExpired] = useState(false);

  // Stop the continuous camera and microphone stream.
  const stopInterviewDevices = () => {
    deviceStreamRef.current?.getTracks().forEach((track) => {
      track.stop();
    });

    deviceStreamRef.current = null;
    setDeviceStream(null);
    setDevicesReady(false);
  };

  // Request camera and microphone before starting the interview.
  useEffect(() => {
    let cancelled = false;

    const activateDevices = async () => {
      setDeviceError("");
      setDevicesReady(false);

      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error(
            "Camera and microphone access are not supported in this browser."
          );
        }

        const stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: true,
        });

        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        const cameraReady = stream.getVideoTracks().some(
          (track) => track.readyState === "live"
        );

        const microphoneReady = stream.getAudioTracks().some(
          (track) => track.readyState === "live"
        );

        if (!cameraReady || !microphoneReady) {
          stream.getTracks().forEach((track) => track.stop());

          throw new Error(
            "Both camera and microphone must be available to start the interview."
          );
        }

        deviceStreamRef.current = stream;
        setDeviceStream(stream);
        setDevicesReady(true);
      } catch (err: any) {
        if (cancelled) return;

        console.error("Interview device activation failed:", err);

        setDeviceError(
          err.name === "NotAllowedError"
            ? "Camera or microphone permission was denied. Allow both permissions and retry."
            : err.message || "Unable to activate camera and microphone."
        );

        setDevicesReady(false);
      }
    };

    activateDevices();

    return () => {
      cancelled = true;

      deviceStreamRef.current?.getTracks().forEach((track) => {
        track.stop();
      });

      deviceStreamRef.current = null;
    };
  }, [deviceRetry]);

// Connect the active camera stream to the preview.
useEffect(() => {
  if (!recordingConsent || !videoRef.current || !deviceStream) {
    return;
  }

  const videoElement = videoRef.current;

  videoElement.srcObject = deviceStream;

  videoElement.play().catch((err) => {
    console.error("Camera preview playback failed:", err);
  });

  return () => {
    videoElement.srcObject = null;
  };
}, [deviceStream, recordingConsent]);


  // Initialize MediaPipe face landmark tracking.
  useEffect(() => {
    if (!recordingConsent || !devicesReady || !deviceStream) {
      return;
    }

    let cancelled = false;

    setFaceTrackingReady(false);
    setFacePositionMessage("Loading camera analysis...");

    initializeFaceLandmarker()
      .then(() => {
        if (cancelled) return;

        setFaceTrackingReady(true);
        setFacePositionMessage("Camera analysis ready.");
      })
      .catch((error) => {
        console.error("Face tracking initialization failed:", error);

        if (cancelled) return;

        setFaceTrackingReady(false);
        setFacePositionMessage("Camera analysis unavailable.");
      });

    return () => {
      cancelled = true;
    };
  }, [recordingConsent, devicesReady, deviceStream]);

    // Detect face presence and approximate head orientation.
  useEffect(() => {
    if (
      !faceTrackingReady ||
      !recordingConsent ||
      !devicesReady ||
      !deviceStream ||
      isCompleted ||
      timeExpired
    ) {
      return;
    }

    let animationId = 0;
    let stopped = false;

    const detectFrame = (timestamp: number) => {
      if (stopped) return;

      animationId = requestAnimationFrame(detectFrame);

      // Run detection approximately twice per second.
      if (timestamp - lastFaceUpdateRef.current < 500) {
        return;
      }

      lastFaceUpdateRef.current = timestamp;

      const video = videoRef.current;

      if (!video || video.readyState < 2) return;

      try {
        const result = detectFacePosition(video, timestamp);
        // Collect camera metrics only during an active interview.
if (activeSessionId && !loading && !isCompleted && !timeExpired) {
  faceTrackingMetricsRef.current.totalSamples += 1;

  if (result.face_detected) {
    faceTrackingMetricsRef.current.faceDetectedSamples += 1;
  }

  const validFaceSample =
    result.face_detected &&
    !/uncertain|unavailable/i.test(result.message || "");

  if (validFaceSample) {
    faceTrackingMetricsRef.current.validGazeSamples += 1;

    if (result.camera_facing) {
      faceTrackingMetricsRef.current.cameraFacingSamples += 1;
    }
  }
}
        setEyeTrackingData(result);
        setFaceDetected((previous) =>
          previous === result.face_detected
            ? previous
            : result.face_detected
        );

        setCameraFacing((previous) =>
          previous === result.camera_facing
            ? previous
            : result.camera_facing
        );

        setFacePositionMessage((previous) =>
          previous === result.message ? previous : result.message
        );
      } catch (error) {
        console.error("Face detection failed:", error);
      }
    };

    animationId = requestAnimationFrame(detectFrame);
    faceTrackingFrameRef.current = animationId;

    return () => {
      stopped = true;
      cancelAnimationFrame(animationId);
      faceTrackingFrameRef.current = null;
    };
  },   [
    faceTrackingReady,
    recordingConsent,
    devicesReady,
    deviceStream,
    activeSessionId,
    loading,
    isCompleted,
    timeExpired,
  ]);
  // Analyze facial-expression indicators periodically during an active interview.
useEffect(() => {
  if (
    !recordingConsent ||
    !devicesReady ||
    !deviceStream ||
    !activeSessionId ||
    loading ||
    isCompleted ||
    timeExpired
  ) {
  
    setEmotionAnalysisStatus("Waiting for active interview...");
    return;
  }

  let stopped = false;

  
  setEmotionAnalysisStatus("Preparing expression analysis...");

  const analyzeFrame = async () => {
    const video = videoRef.current;

    if (
      stopped ||
      !video ||
      video.readyState < 2 ||
      emotionRequestInProgressRef.current
    ) {
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    if (!canvas.width || !canvas.height) return;

    const context = canvas.getContext("2d");
    if (!context) return;

    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    emotionRequestInProgressRef.current = true;
    setEmotionAnalysisStatus("Analyzing facial expression...");

    try {
      const imageBlob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, "image/jpeg", 0.75)
      );

      if (!imageBlob || stopped) return;

      const result = await analyzeEmotionFrame(imageBlob);

      if (stopped) return;

      setEmotionData(result);
      setEmotionAnalysisStatus(
        result.face_detected
          ? "Expression analysis updated."
          : "No face detected."
      );
    } catch (error) {
      if (!stopped) {
        console.error("Emotion analysis failed:", error);
        setEmotionAnalysisStatus("Expression analysis unavailable.");
      }
    } finally {
      emotionRequestInProgressRef.current = false;
    }
  };

  const intervalId = window.setInterval(() => {
    void analyzeFrame();
  }, 5000);

  void analyzeFrame();

  return () => {
    stopped = true;
    window.clearInterval(intervalId);
    emotionRequestInProgressRef.current = false;
    
  };
}, [
  recordingConsent,
  devicesReady,
  deviceStream,
  activeSessionId,
  loading,
  isCompleted,
  timeExpired,
]);
  // Release the separate speech-to-text recording stream on unmount.
  useEffect(() => {
  return () => {
    liveSpeechRef.current?.abort();
    liveSpeechRef.current = null;

    if (mediaRecorderRef.current?.state === "recording") {
      mediaRecorderRef.current.stop();
    }

    mediaStreamRef.current?.getTracks().forEach((track) => {
      track.stop();
    });

    mediaStreamRef.current = null;

    closeFaceLandmarker();
  };
}, []);

  // Generate a new interview or restore an existing session.
  // Wait for both device readiness and recording consent.
  useEffect(() => {
    if (!devicesReady || !recordingConsent) return;

    const requestKey = `${
      sessionId && !isPreview ? sessionId : "new"
    }-${retryKey}`;

    if (requestStarted.current === requestKey) return;

    requestStarted.current = requestKey;

    const loadQuestions = async () => {
  // Reset evidence so previous interview data cannot carry over.
  faceTrackingMetricsRef.current = {
    totalSamples: 0,
    faceDetectedSamples: 0,
    validGazeSamples: 0,
    cameraFacingSamples: 0,
  };

  spokenTranscriptsRef.current = {};
  answerDeliveryMetricsRef.current = {};

  setLoading(true);
  setError("");
  setSubmissionError("");
  setIsCompleted(false);
  setActiveSessionId(null);
  setSubmittedCount(0);
  setAnswers({});
  setQuestions([]);
  setCurrentQuestionIndex(0);

  try {
    // Your existing restore/new interview code continues here...
        // Restore an existing interview session.
        if (sessionId && !isPreview) {
          const parsedSessionId = Number(sessionId);

          if (!Number.isInteger(parsedSessionId) || parsedSessionId <= 0) {
            throw new Error("Invalid interview session ID.");
          }

          const result = await getInterviewSession(parsedSessionId);

          if (!result.questions || result.questions.length === 0) {
            throw new Error("No questions were found in this interview.");
          }

          setActiveSessionId(result.session_id);
          setQuestions(result.questions);

         setInterviewConfig({
  interviewType: result.interview_type,
  difficulty: result.difficulty,
  domain: result.domain,
  questionCount: result.question_count,
  resumeId: null,
  templateId: null,
});

          if (!timerInitializedRef.current) {
            setTimeLeft(result.question_count * 60);
            timerInitializedRef.current = true;
          }

          const restoredAnswers: Record<number, string> = {};

          result.answers.forEach((answer) => {
            restoredAnswers[answer.question_number] = answer.answer_text;
          });

          setAnswers(restoredAnswers);
          setSubmittedCount(result.answers.length);
if (
  result.status === "completed" ||
  result.answers.length >= result.questions.length
) {
  setEvaluation(result.evaluation ?? null);
  setEvaluationError(
    result.evaluation
      ? ""
      : "The evaluation is not available for this interview yet."
  );
  setIsCompleted(true);
} else {
            const firstUnansweredIndex = result.questions.findIndex(
              (question) =>
                !restoredAnswers[question.question_number]?.trim()
            );

            setCurrentQuestionIndex(
              firstUnansweredIndex >= 0 ? firstUnansweredIndex : 0
            );
          }
        } else {
         const result = await generateInterview({
  interview_type: config.interviewType,
  difficulty: config.difficulty,
  domain: config.domain,
  question_count: Number(config.questionCount) as 5 | 10 | 15,
  resume_id: config.resumeId ?? null,
  template_id: config.templateId ?? null,
});

          if (!result.questions?.length || !result.session_id) {
            throw new Error("The backend did not return a valid interview.");
          }

          setActiveSessionId(result.session_id);
          setQuestions(result.questions);
          setCurrentQuestionIndex(0);

          if (!timerInitializedRef.current) {
            setTimeLeft(Number(config.questionCount) * 60);
            timerInitializedRef.current = true;
          }

          navigate(`/interviews/room/${result.session_id}`, {
            replace: true,
            state: config,
          });
        }
      } catch (err: any) {
        console.error("Interview loading failed:", err);

        setError(
          err.response?.data?.detail ||
            err.message ||
            "Unable to load your interview. Please try again."
        );

        requestStarted.current = "";
      } finally {
        setLoading(false);
      }
    };

    loadQuestions();
  }, [sessionId, retryKey, devicesReady, recordingConsent, navigate]);

  // Choose a browser-supported recording MIME type.
  const getSupportedMimeType = (types: string[]) => {
    if (typeof MediaRecorder === "undefined") return "";

    return (
      types.find((type) => MediaRecorder.isTypeSupported(type)) || ""
    );
  };

  // Start full-session video and separate audio recording.
  const startSessionRecording = (stream: MediaStream) => {
    if (
      recordingStartedRef.current ||
      !recordingConsent ||
      !activeSessionId ||
      isCompleted ||
      timeExpired
    ) {
      return;
    }

    try {
      if (typeof MediaRecorder === "undefined") {
        throw new Error("Recording is not supported in this browser.");
      }

      const videoMimeType = getSupportedMimeType([
        "video/webm;codecs=vp9,opus",
        "video/webm;codecs=vp8,opus",
        "video/webm",
        "video/mp4",
      ]);

      const audioMimeType = getSupportedMimeType([
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ]);

      const videoRecorder = videoMimeType
        ? new MediaRecorder(stream, { mimeType: videoMimeType })
        : new MediaRecorder(stream);

      const originalAudioTrack = stream
        .getAudioTracks()
        .find((track) => track.readyState === "live");

      if (!originalAudioTrack) {
        throw new Error("The microphone track is unavailable.");
      }

      const audioTrackClone = originalAudioTrack.clone();
      const audioStream = new MediaStream([audioTrackClone]);

      const audioRecorder = audioMimeType
        ? new MediaRecorder(audioStream, { mimeType: audioMimeType })
        : new MediaRecorder(audioStream);

      sessionVideoChunksRef.current = [];
      sessionAudioChunksRef.current = [];
      sessionVideoBlobRef.current = null;
      sessionAudioBlobRef.current = null;

      videoRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          sessionVideoChunksRef.current.push(event.data);
        }
      };

      audioRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          sessionAudioChunksRef.current.push(event.data);
        }
      };

      videoRecorder.onstop = () => {
        sessionVideoBlobRef.current = new Blob(
          sessionVideoChunksRef.current,
          { type: videoRecorder.mimeType || "video/webm" }
        );
      };

      audioRecorder.onstop = () => {
        sessionAudioBlobRef.current = new Blob(
          sessionAudioChunksRef.current,
          { type: audioRecorder.mimeType || "audio/webm" }
        );

        audioStream.getTracks().forEach((track) => track.stop());
      };

      sessionVideoRecorderRef.current = videoRecorder;
      sessionAudioRecorderRef.current = audioRecorder;

      videoRecorder.start(1000);
      audioRecorder.start(1000);

      recordingStartedRef.current = true;
      setIsSessionRecording(true);
      setSessionRecordingError("");
    } catch (err: any) {
      console.error("Full-session recording could not start:", err);

      sessionVideoRecorderRef.current?.stop();

      sessionAudioRecorderRef.current?.stop();

      setIsSessionRecording(false);
      setSessionRecordingError(
        err.message || "Unable to start interview recording."
      );
    }
  };

  // Stop one recorder and wait until its final data is available.
  const stopRecorderAndWait = (
    recorder: MediaRecorder | null,
  ): Promise<void> => {
    return new Promise((resolve) => {
      if (!recorder || recorder.state === "inactive") {
        resolve();
        return;
      }

      recorder.addEventListener(
        "stop",
        () => {
          resolve();
        },
        { once: true }
      );

      try {
        recorder.stop();
      } catch (err) {
        console.error("Unable to stop recorder:", err);
        resolve();
      }
    });
  };

  // Stop both full-session recordings and upload them.
  const stopAndUploadSessionRecordings = (): Promise<void> => {
    if (recordingUploadPromiseRef.current) {
      return recordingUploadPromiseRef.current;
    }

    if (!recordingStartedRef.current) {
      return Promise.resolve();
    }

    const uploadTask = (async () => {
      setIsSessionRecording(false);

      await Promise.all([
  stopRecorderAndWait(sessionVideoRecorderRef.current),
  stopRecorderAndWait(sessionAudioRecorderRef.current),
]);

      const videoBlob = sessionVideoBlobRef.current;
      const audioBlob = sessionAudioBlobRef.current;

      if (!videoBlob?.size || !audioBlob?.size) {
        throw new Error(
          "Recording data is incomplete. Please retry the upload."
        );
      }

      if (!activeSessionId) {
        throw new Error("Interview session ID is unavailable.");
      }

      setIsUploadingRecordings(true);
      setSessionRecordingError("");

      try {
        await uploadInterviewRecordings(
          activeSessionId,
          videoBlob,
          audioBlob
        );

        setRecordingsUploaded(true);
        setSessionRecordingError("");

        sessionVideoBlobRef.current = null;
        sessionAudioBlobRef.current = null;
        sessionVideoChunksRef.current = [];
        sessionAudioChunksRef.current = [];
        recordingStartedRef.current = false;
      } catch (err: any) {
        console.error("Recording upload failed:", err);

        setSessionRecordingError(
          err.response?.data?.detail ||
            err.message ||
            "Unable to upload interview recordings. Please retry."
        );

        throw err;
      } finally {
        setIsUploadingRecordings(false);
      }
    })();

    recordingUploadPromiseRef.current = uploadTask;

    uploadTask.finally(() => {
      recordingUploadPromiseRef.current = null;
    }).catch(() => {
      // The original upload error is handled by the caller.
    });

    return uploadTask;
  };

  // Start recording once the interview session is ready.
  useEffect(() => {
    if (
      !loading &&
      !error &&
      activeSessionId &&
      devicesReady &&
      recordingConsent &&
      deviceStream &&
      !isCompleted &&
      !timeExpired
    ) {
      startSessionRecording(deviceStream);
    }
  }, [
    loading,
    error,
    activeSessionId,
    devicesReady,
    recordingConsent,
    deviceStream,
    isCompleted,
    timeExpired,
  ]);

  // Countdown timer.
  useEffect(() => {
    if (loading || !activeSessionId || isCompleted || timeExpired) {
      return;
    }

    const timer = window.setInterval(() => {
      setTimeLeft((previous) => {
        if (previous <= 1) {
          window.clearInterval(timer);
          return 0;
        }

        return previous - 1;
      });
    }, 1000);

    return () => window.clearInterval(timer);
  }, [loading, activeSessionId, isCompleted, timeExpired]);

  // Detect timer expiry outside the state updater.
  useEffect(() => {
    if (timeLeft === 0 && activeSessionId && !isCompleted) {
      setTimeExpired(true);
    }
  }, [timeLeft, activeSessionId, isCompleted]);

  // Upload recordings after the timer expires.
  useEffect(() => {
    if (!timeExpired) return;

    const finishExpiredInterview = async () => {
      try {
        await stopAndUploadSessionRecordings();
      } catch (err) {
        console.error("Recording upload after expiry failed:", err);
      } finally {
        stopInterviewDevices();
      }
    };

    finishExpiredInterview();
  }, [timeExpired]);

  // Upload recordings after successful completion.
  useEffect(() => {
    if (!isCompleted) return;

    const finishCompletedInterview = async () => {
      try {
        await stopAndUploadSessionRecordings();
      } catch (err) {
        console.error("Recording upload after completion failed:", err);
      } finally {
        stopInterviewDevices();
      }
    };

    finishCompletedInterview();
  }, [isCompleted]);

  const formatTime = (seconds: number) => {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;

    return `${String(minutes).padStart(2, "0")}:${String(
      remainingSeconds
    ).padStart(2, "0")}`;
  };

  const currentQuestion = questions[currentQuestionIndex];

  const handleAnswerChange = (value: string) => {
  if (!currentQuestion || timeExpired) return;

  const questionNumber = currentQuestion.question_number;

  // Manual editing means this answer is no longer treated as a
  // verified speech-transcribed answer.
  delete spokenTranscriptsRef.current[questionNumber];
  delete answerDeliveryMetricsRef.current[questionNumber];

  setAnswers((previous) => ({
    ...previous,
    [questionNumber]: value,
  }));

  setSubmissionError("");
};
  
// Record a speech answer and show browser transcription live.
const handleStartRecording = async () => {
  if (
    !currentQuestion ||
    isRecording ||
    isTranscribing ||
    timeExpired
  ) {
    return;
  }

  setRecordingError("");
  setLiveTranscript("");
  liveSpeechTextRef.current = "";

  const questionNumber = currentQuestion.question_number;
const existingAnswer = answers[questionNumber] || "";

answerBeforeRecordingRef.current = existingAnswer;

// A new recording replaces the previous speech evidence for this question.
delete spokenTranscriptsRef.current[questionNumber];
delete answerDeliveryMetricsRef.current[questionNumber];

  try {
    if (!devicesReady || !deviceStreamRef.current) {
      throw new Error(
        "Camera and microphone are not active. Please retry device access."
      );
    }

    if (typeof MediaRecorder === "undefined") {
      throw new Error("Audio recording is not supported in this browser.");
    }

    const originalAudioTrack = deviceStreamRef.current
      .getAudioTracks()
      .find((track) => track.readyState === "live");

    if (!originalAudioTrack) {
      throw new Error(
        "The microphone is no longer available. Please restart the interview."
      );
    }

    const recordingAudioTrack = originalAudioTrack.clone();
    const recordingStream = new MediaStream([recordingAudioTrack]);

    mediaStreamRef.current = recordingStream;

    const selectedMimeType = getSupportedMimeType([
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ]);

    const recorder = selectedMimeType
      ? new MediaRecorder(recordingStream, {
          mimeType: selectedMimeType,
        })
      : new MediaRecorder(recordingStream);

    audioChunksRef.current = [];

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        audioChunksRef.current.push(event.data);
      }
    };

    recorder.onstop = async () => {
      const audioBlob = new Blob(audioChunksRef.current, {
        type: recorder.mimeType || "audio/webm",
      });

      audioChunksRef.current = [];

      recordingStream.getTracks().forEach((track) => {
        track.stop();
      });

      mediaStreamRef.current = null;
      mediaRecorderRef.current = null;
      liveSpeechRef.current = null;

      setIsRecording(false);

      if (!audioBlob.size) {
        setRecordingError("No audio was recorded. Please try again.");
        return;
      }

      setIsTranscribing(true);
      setRecordingError("");

      try {
        const result = await transcribeAudio(audioBlob);

        if (timeExpired) return;

       const spokenText =
  result.transcript.trim() || liveSpeechTextRef.current.trim();

saveSpokenTranscriptEvidence(questionNumber, spokenText);
        const combinedAnswer = [
          answerBeforeRecordingRef.current.trim(),
          spokenText,
        ]
          .filter(Boolean)
          .join("\n\n");

        setAnswers((previous) => ({
          ...previous,
          [questionNumber]: combinedAnswer,
        }));

        setLiveTranscript(spokenText);
      } catch (err: any) {
        console.error("Speech transcription failed:", err);

        const spokenText = liveSpeechTextRef.current.trim();

if (spokenText) {
  saveSpokenTranscriptEvidence(questionNumber, spokenText);

  const combinedAnswer = [
    answerBeforeRecordingRef.current.trim(),
    spokenText,
  ]
    .filter(Boolean)
    .join("\n\n");

  setAnswers((previous) => ({
    ...previous,
    [questionNumber]: combinedAnswer,
  }));
}
        setRecordingError(
          err.response?.data?.detail ||
            err.message ||
            "Final transcription failed. The live transcript has been retained if available."
        );
      } finally {
        setIsTranscribing(false);
      }
    };

    recorder.start();
    mediaRecorderRef.current = recorder;
    setIsRecording(true);

    try {
      const recognition = createLiveSpeechRecognition({
        onTranscript: (finalText, interimText) => {
          const spokenText = [finalText, interimText]
            .filter(Boolean)
            .join(" ")
            .trim();

          liveSpeechTextRef.current = spokenText;
          setLiveTranscript(spokenText);

          const combinedAnswer = [
            answerBeforeRecordingRef.current.trim(),
            spokenText,
          ]
            .filter(Boolean)
            .join("\n\n");

          setAnswers((previous) => ({
            ...previous,
            [questionNumber]: combinedAnswer,
          }));
        },

        onError: (message) => {
          console.error("Live speech recognition error:", message);

          setRecordingError(
            "Live transcription is unavailable right now. Your audio is still recording and will be transcribed after you stop."
          );
        },

        onEnd: () => {
          // Recognition has stopped.
        },
      });

      liveSpeechRef.current = recognition;
      recognition.start();
    } catch (speechError) {
      console.error("Live speech recognition could not start:", speechError);

      setRecordingError(
        "Live transcription is not supported or available. Your audio is still recording and will be transcribed after you stop."
      );
    }
  } catch (err: any) {
    console.error("Microphone recording failed:", err);

    liveSpeechRef.current?.abort();
    liveSpeechRef.current = null;

    mediaStreamRef.current?.getTracks().forEach((track) => {
      track.stop();
    });

    mediaStreamRef.current = null;

    setIsRecording(false);

    setRecordingError(
      err.name === "NotAllowedError"
        ? "Microphone permission was denied."
        : err.message || "Unable to start microphone recording."
    );
  }
};


  
const handleStopRecording = () => {
  try {
    liveSpeechRef.current?.stop();
  } catch (error) {
    console.error("Unable to stop live speech recognition:", error);
  }

  const recorder = mediaRecorderRef.current;

  if (recorder && recorder.state === "recording") {
    recorder.stop();
  }
};


  const saveCurrentAnswer = async () => {
    if (!currentQuestion || !activeSessionId) {
      setSubmissionError(
        "Interview session is not available. Please retry."
      );
      return null;
    }

    if (timeExpired) {
      setSubmissionError("The interview time has expired.");
      return null;
    }

    const answerText = (
      answers[currentQuestion.question_number] || ""
    ).trim();

    if (!answerText) {
      setSubmissionError(
        "Please write or record your answer before continuing."
      );
      return null;
    }

    setIsSubmitting(true);
    setSubmissionError("");

    try {
      const result = await submitInterviewAnswer(activeSessionId, {
  question_number: currentQuestion.question_number,
  answer_text: answerText,
  delivery_evidence: buildInterviewDeliveryEvidence(),
});

      setSubmittedCount(result.submitted_count);

      return result;
    } catch (err: any) {
      console.error("Answer submission failed:", err);

      setSubmissionError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to save your answer. Please try again."
      );

      return null;
    } finally {
      setIsSubmitting(false);
    }
  };

  const handlePrevious = () => {
    if (timeExpired) return;

    setSubmissionError("");

    setCurrentQuestionIndex((previous) =>
      Math.max(0, previous - 1)
    );
  };

  const handleNext = async () => {
    if (
      isSubmitting ||
      isRecording ||
      isTranscribing ||
      timeExpired
    ) {
      return;
    }

    const result = await saveCurrentAnswer();

    if (result) {
      setCurrentQuestionIndex((previous) =>
        Math.min(questions.length - 1, previous + 1)
      );
    }
  };

 
const handleFinalSubmit = async () => {
  if (
    isSubmitting ||
    isRecording ||
    isTranscribing ||
    timeExpired
  ) {
    return;
  }

  const result = await saveCurrentAnswer();

  // Do not show completion if saving failed.
  if (!result) return;

 // The final answer has been saved successfully.
setSubmittedCount(result.submitted_count);
setSubmissionError("");

setEvaluationLoading(true);
setEvaluationError("");

try {
  if (activeSessionId !== null) {
    const session = await getInterviewSession(activeSessionId);
    setEvaluation(session.evaluation ?? null);

    if (!session.evaluation) {
      setEvaluationError(
        "Your answers were saved, but the evaluation is not available yet."
      );
    }
  } else {
    setEvaluationError("Unable to identify this interview session.");
  }
} catch (err: any) {
  console.error("Evaluation loading failed:", err);
  setEvaluationError(
    err.response?.data?.detail ||
      err.message ||
      "Unable to load your evaluation right now."
  );
} finally {
  setEvaluationLoading(false);
}

setIsCompleted(true);
};

  const handleRetry = () => {
    requestStarted.current = "";
    setRetryKey((previous) => previous + 1);
  };

  const handleDeviceRetry = () => {
    stopInterviewDevices();
    setDeviceError("");
    setDeviceRetry((previous) => previous + 1);
  };

  
const handleEndInterview = async () => {
  if (isUploadingRecordings) return;

  liveSpeechRef.current?.stop();

  if (isRecording && mediaRecorderRef.current?.state === "recording") {
    mediaRecorderRef.current.stop();
  }

  try {
    await stopAndUploadSessionRecordings();
  } catch (err) {
    console.error("Recording upload while ending interview failed:", err);
  }

  stopInterviewDevices();

  mediaStreamRef.current?.getTracks().forEach((track) => {
    track.stop();
  });

  navigate("/interviews");
};


  const handleRecordingConsent = () => {
    if (!recordingConsentChecked) return;

    setRecordingConsent(true);
  };

  const handleRetryRecordingUpload = async () => {
    try {
      await stopAndUploadSessionRecordings();
    } catch (err) {
      console.error("Recording retry failed:", err);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#080b18] px-5 py-8 text-white sm:px-8">
      <div className="pointer-events-none fixed inset-0">
        <div className="absolute -left-40 top-20 h-96 w-96 rounded-full bg-purple-600/20 blur-[120px]" />
        <div className="absolute -right-40 bottom-0 h-96 w-96 rounded-full bg-cyan-500/10 blur-[120px]" />
      </div>

      <main className="relative z-10 mx-auto max-w-6xl">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-6">
          <div>
            <p className="text-sm font-semibold text-cyan-400">
              SMARTHIRE AI
            </p>
            <h1 className="mt-2 text-2xl font-bold sm:text-3xl">
              Interview Room
            </h1>
          </div>

          <button
            onClick={handleEndInterview}
            disabled={isTranscribing || isUploadingRecordings}
            className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-gray-300 transition hover:border-purple-400/40 hover:text-white disabled:opacity-40"
          >
            <ArrowLeft size={17} />
            End Interview
          </button>
        </header>

        {/* Device permission error */}
        {deviceError ? (
          <section className="mt-8 rounded-3xl border border-red-400/20 bg-red-500/5 p-8 text-center">
            <CameraOff size={42} className="mx-auto text-red-300" />

            <h2 className="mt-5 text-xl font-semibold">
              Camera and Microphone Required
            </h2>

            <p className="mx-auto mt-3 max-w-lg text-sm leading-6 text-red-200">
              {deviceError}
            </p>

            <button
              onClick={handleDeviceRetry}
              className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold"
            >
              <RefreshCw size={16} />
              Retry Device Access
            </button>
          </section>
        ) : !devicesReady && !isCompleted && !timeExpired ? (
          <section className="mt-8 flex min-h-[350px] flex-col items-center justify-center rounded-3xl border border-white/10 bg-white/[0.04] text-center">
            <LoaderCircle
              size={42}
              className="animate-spin text-cyan-400"
            />

            <h2 className="mt-5 text-xl font-semibold">
              Activating Camera and Microphone
            </h2>

            <p className="mt-2 text-sm text-gray-400">
              Please allow access to both devices.
            </p>
          </section>
        ) : !recordingConsent ? (
          <section className="mx-auto mt-10 max-w-2xl rounded-3xl border border-cyan-400/20 bg-white/[0.04] p-8">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-cyan-400/10 text-cyan-300">
              <ShieldCheck size={34} />
            </div>

            <h2 className="mt-6 text-center text-2xl font-bold">
              Interview Recording Consent
            </h2>

            <p className="mt-4 text-center text-sm leading-7 text-gray-300">
              SmartHire AI will record your interview session using your
              camera and microphone. A combined video recording and a
              separate audio recording will be created and uploaded to your
              interview session.
            </p>

            <div className="mt-6 space-y-3 rounded-2xl border border-white/10 bg-[#101629] p-5 text-sm text-gray-300">
              <div className="flex items-center gap-3">
                <Video size={18} className="text-cyan-300" />
                Full interview video recording
              </div>

              <div className="flex items-center gap-3">
                <Mic size={18} className="text-cyan-300" />
                Separate interview audio recording
              </div>

              <div className="flex items-center gap-3">
                <ShieldCheck size={18} className="text-cyan-300" />
                Recordings are associated with your interview session
              </div>
            </div>

            <label className="mt-6 flex cursor-pointer items-start gap-3 text-sm leading-6 text-gray-300">
              <input
                type="checkbox"
                checked={recordingConsentChecked}
                onChange={(event) =>
                  setRecordingConsentChecked(event.target.checked)
                }
                className="mt-1 h-4 w-4 accent-cyan-400"
              />
              <span>
                I understand and consent to the recording of my interview
                video and audio for this session.
              </span>
            </label>

            <button
              onClick={handleRecordingConsent}
              disabled={!recordingConsentChecked}
              className="mt-7 w-full rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 font-semibold transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Continue to Interview
            </button>

            <p className="mt-4 text-center text-xs text-gray-500">
              No full-session recording starts before you provide consent.
            </p>
          </section>
        ) : (
          <>
            <section className="mt-8 grid gap-6 lg:grid-cols-[1fr_300px]">
              <div className="space-y-6">
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="rounded-3xl border border-purple-400/20 bg-gradient-to-br from-purple-600/15 via-[#11162b] to-cyan-500/10 p-6 sm:p-8"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2 text-sm text-purple-300">
                      <Sparkles size={17} />
                      AI-Generated Interview
                    </div>

                    <span className="rounded-full border border-green-400/20 bg-green-400/10 px-3 py-1 text-xs text-green-300">
                      Live AI Questions
                    </span>
                  </div>

                  <div className="mt-7 flex items-center gap-3">
                    <div className="rounded-xl bg-cyan-400/10 p-3 text-cyan-300">
                      <BrainCircuit size={27} />
                    </div>

                    <div>
                      <h2 className="text-xl font-semibold">
                        {interviewConfig.interviewType} Interview
                      </h2>

                      <p className="mt-1 text-sm text-gray-400">
                        {interviewConfig.domain} · {interviewConfig.difficulty}
                      </p>
                    </div>
                  </div>
                </motion.div>

                <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 backdrop-blur-xl sm:p-8">
                  {loading ? (
                    <div className="flex min-h-[350px] flex-col items-center justify-center text-center">
                      <LoaderCircle
                        size={42}
                        className="animate-spin text-cyan-400"
                      />

                      <h2 className="mt-5 text-xl font-semibold">
                        {sessionId && !isPreview
                          ? "Restoring Your Interview"
                          : "Generating Your Interview"}
                      </h2>

                      <p className="mt-2 max-w-sm text-sm leading-6 text-gray-400">
                        Please wait while your interview session is loaded.
                      </p>
                    </div>
                  ) : error ? (
                    <div className="flex min-h-[350px] flex-col items-center justify-center text-center">
                      <div className="rounded-xl bg-red-500/10 p-4 text-red-400">
                        <BrainCircuit size={32} />
                      </div>

                      <h2 className="mt-5 text-xl font-semibold">
                        Interview Loading Failed
                      </h2>

                      <p className="mt-3 max-w-md text-sm leading-6 text-red-300">
                        {error}
                      </p>

                      <button
                        onClick={handleRetry}
                        className="mt-6 flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold"
                      >
                        <RefreshCw size={16} />
                        Try Again
                      </button>
                    </div>
                  ) : isCompleted ? (
                    <div className="flex min-h-[350px] flex-col items-center justify-center text-center">
                      <div className="rounded-full bg-green-400/10 p-5 text-green-300">
                        <CheckCircle2 size={42} />
                      </div>

                      <h2 className="mt-5 text-2xl font-bold">
                        Interview Completed!
                      </h2>

                      <p className="mt-3 max-w-md text-sm leading-6 text-gray-400">
                        All your answers have been successfully saved.
                      </p>

                      <p className="mt-3 text-sm text-cyan-300">
                        {submittedCount} of {questions.length} answers submitted
                      </p>
                      {/* AI Evaluation Results */}
<div className="mt-8 w-full max-w-2xl rounded-2xl border border-cyan-400/20 bg-gray-900/70 p-5 text-left">
  <h3 className="text-xl font-bold text-white">
    AI Interview Evaluation
  </h3>

  {evaluationLoading ? (
    <p className="mt-4 flex items-center gap-2 text-sm text-cyan-300">
      <LoaderCircle size={16} className="animate-spin" />
      Loading your evaluation...
    </p>
  ) : evaluationError ? (
    <p className="mt-4 text-sm text-yellow-300">
      {evaluationError}
    </p>
  ) : evaluation ? (
    <>
      <div className="mt-5 grid grid-cols-2 gap-3">
        {[
          {
            label: "Communication",
            score: evaluation.communication_score,
          },
         {
  label: "Experimental Delivery Indicator",
  score: evaluation.confidence_score,
},
          {
            label: "Technical Relevance",
            score: evaluation.technical_relevance_score,
          },
          {
            label: "Professionalism",
            score: evaluation.professionalism_score,
          },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-white/10 bg-white/5 p-4"
          >
            <p className="text-xs text-gray-400">{item.label}</p>
            <p className="mt-2 text-2xl font-bold text-cyan-300">
              {item.score !== null ? `${item.score}/100` : "N/A"}
            </p>
          </div>
        ))}
      </div>
      <div className="mt-3 rounded-xl border border-white/10 bg-white/[0.03] p-4">
  <p className="text-xs leading-6 text-gray-400">
    This experimental indicator uses camera-facing estimates and
    filler-word counts from recognized spoken answers. It is not
    a psychological confidence, personality, emotion, or attention
    measurement. If there is insufficient evidence, the score
    appears as N/A.
  </p>
</div>

      <div className="mt-4 rounded-xl border border-cyan-400/20 bg-cyan-400/5 p-4">
        <p className="text-sm text-gray-400">Overall Score</p>
        <p className="mt-1 text-3xl font-bold text-cyan-300">
          {evaluation.overall_score !== null
            ? `${evaluation.overall_score}/100`
            : "Not available"}
        </p>

        {evaluation.overall_score !== null && (
          <p className="mt-2 text-sm font-semibold text-green-300">
            {evaluation.overall_score >= 90
              ? "Excellent"
              : evaluation.overall_score >= 75
                ? "Good"
                : evaluation.overall_score >= 60
                  ? "Average"
                  : evaluation.overall_score >= 40
                    ? "Needs Improvement"
                    : "Poor"}
          </p>
        )}
      </div>

      {[
        { title: "Strengths", items: evaluation.strengths },
        { title: "Weaknesses", items: evaluation.weaknesses },
        {
          title: "Improvement Suggestions",
          items: evaluation.improvement_suggestions,
        },
        {
          title: "Practice Recommendations",
          items: evaluation.practice_recommendations,
        },
      ].map((section) => (
        <div key={section.title} className="mt-5">
          <h4 className="font-semibold text-white">
            {section.title}
          </h4>

          {section.items.length > 0 ? (
            <ul className="mt-2 list-disc space-y-2 pl-5 text-sm text-gray-300">
              {section.items.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-gray-500">
              No information available.
            </p>
          )}
        </div>
      ))}
    </>
  ) : (
    <p className="mt-4 text-sm text-gray-400">
      Evaluation results are not available yet.
    </p>
  )}
</div>


                      {isUploadingRecordings && (
                        <p className="mt-4 flex items-center gap-2 text-sm text-cyan-300">
                          <LoaderCircle size={16} className="animate-spin" />
                          Uploading interview recordings...
                        </p>
                      )}

                      {recordingsUploaded && (
                        <p className="mt-4 text-sm text-green-300">
                          Interview recordings uploaded successfully.
                        </p>
                      )}

                      {sessionRecordingError && (
                        <div className="mt-4">
                          <p className="text-sm text-red-300">
                            {sessionRecordingError}
                          </p>
                          <button
                            onClick={handleRetryRecordingUpload}
                            disabled={isUploadingRecordings}
                            className="mt-3 rounded-lg border border-cyan-400/30 px-4 py-2 text-sm text-cyan-300 disabled:opacity-50"
                          >
                            Retry Recording Upload
                          </button>
                        </div>
                      )}

                      <button
                        onClick={() => navigate("/interviews")}
                        className="mt-7 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold"
                      >
                        Back to Interviews
                      </button>
                    </div>
                  ) : timeExpired ? (
                    <div className="flex min-h-[350px] flex-col items-center justify-center text-center">
                      <div className="rounded-full bg-red-400/10 p-5 text-red-300">
                        <Clock3 size={42} />
                      </div>

                      <h2 className="mt-5 text-2xl font-bold">
                        Interview Time Expired
                      </h2>

                      <p className="mt-3 max-w-md text-sm leading-6 text-gray-400">
                        Your interview timer has ended. Your previously
                        submitted answers remain saved.
                      </p>

                      <p className="mt-3 text-sm text-cyan-300">
                        {submittedCount} of {questions.length} answers saved
                      </p>

                      {isUploadingRecordings && (
                        <p className="mt-4 flex items-center gap-2 text-sm text-cyan-300">
                          <LoaderCircle size={16} className="animate-spin" />
                          Uploading interview recordings...
                        </p>
                      )}

                      {recordingsUploaded && (
                        <p className="mt-4 text-sm text-green-300">
                          Interview recordings uploaded successfully.
                        </p>
                      )}

                      {sessionRecordingError && (
                        <div className="mt-4">
                          <p className="text-sm text-red-300">
                            {sessionRecordingError}
                          </p>
                          <button
                            onClick={handleRetryRecordingUpload}
                            disabled={isUploadingRecordings}
                            className="mt-3 rounded-lg border border-cyan-400/30 px-4 py-2 text-sm text-cyan-300 disabled:opacity-50"
                          >
                            Retry Recording Upload
                          </button>
                        </div>
                      )}

                      <button
                        onClick={handleEndInterview}
                        disabled={isUploadingRecordings}
                        className="mt-7 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold disabled:opacity-50"
                      >
                        Exit Interview
                      </button>
                    </div>
                  ) : currentQuestion ? (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <p className="text-sm text-cyan-400">
                            AI-GENERATED QUESTION
                          </p>

                          <h2 className="mt-2 text-xl font-bold">
                            Question {currentQuestionIndex + 1} of {questions.length}
                          </h2>
                        </div>

                        <span className="rounded-lg border border-cyan-400/20 bg-cyan-400/10 px-3 py-2 text-sm text-cyan-300">
                          {currentQuestion.category}
                        </span>
                      </div>

                      <div className="mt-7 rounded-2xl border border-cyan-400/20 bg-cyan-400/5 p-6">
                        <div className="mb-4 flex items-center gap-2 text-cyan-300">
                          <MessageSquareText size={20} />
                          <span className="text-sm font-medium">
                            Interview Question
                          </span>
                        </div>

                        <p className="text-lg font-medium leading-8 text-gray-100">
                          {currentQuestion.question}
                        </p>
                      </div>

                      <div className="mt-7">
                        <label className="mb-3 block font-semibold">
                          Your Answer
                        </label>

                        <textarea
                          value={
                            answers[currentQuestion.question_number] || ""
                          }
                          onChange={(event) =>
                            handleAnswerChange(event.target.value)
                          }
                          disabled={
                            isRecording || isTranscribing || timeExpired
                          }
                          rows={7}
                          placeholder="Write your answer here or use the microphone below..."
                          className="w-full resize-y rounded-2xl border border-white/10 bg-[#101629] p-5 text-sm leading-7 text-white outline-none transition placeholder:text-gray-500 focus:border-cyan-400/50 disabled:opacity-60"
                        />

                        <p className="mt-2 text-xs text-gray-500">
                          {(answers[currentQuestion.question_number] || "").trim().length}{" "}
                          characters entered
                        </p>

                        {/* Voice answer controls */}
                        <div className="mt-5 rounded-2xl border border-cyan-400/20 bg-cyan-400/5 p-5">
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <div>
                              <h3 className="font-semibold text-cyan-300">
                                Voice Answer
                              </h3>

                              <p className="mt-1 text-xs text-gray-400">
                                Record your spoken answer and convert it into text.
                              </p>
                            </div>

                            {isRecording && (
                              <span className="flex items-center gap-2 text-xs font-medium text-red-300">
                                <span className="h-2 w-2 animate-pulse rounded-full bg-red-400" />
                                Recording
                              </span>
                            )}
                          </div>

                          <div className="mt-4 flex flex-wrap gap-3">
                            {!isRecording ? (
                              <button
                                type="button"
                                onClick={handleStartRecording}
                                disabled={isTranscribing || isSubmitting}
                                className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-5 py-3 text-sm font-semibold transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                              >
                                {isTranscribing ? (
                                  <>
                                    <LoaderCircle
                                      size={17}
                                      className="animate-spin"
                                    />
                                    Transcribing...
                                  </>
                                ) : (
                                  <>
                                    <Mic size={17} />
                                    Start Recording
                                  </>
                                )}
                              </button>
                            ) : (
                              <button
                                type="button"
                                onClick={handleStopRecording}
                                className="flex items-center gap-2 rounded-xl bg-red-500 px-5 py-3 text-sm font-semibold transition hover:bg-red-600"
                              >
                                <MicOff size={17} />
                                Stop Recording
                              </button>
                            )}
                          </div>

                          {isTranscribing && (
                            <p className="mt-4 flex items-center gap-2 text-sm text-cyan-300">
                              <LoaderCircle
                                size={16}
                                className="animate-spin"
                              />
                              Converting your speech into text...
                            </p>
                          )}


{isTranscribing && (
  <p className="mt-4 flex items-center gap-2 text-sm text-cyan-300">
    <LoaderCircle
      size={16}
      className="animate-spin"
    />
    Converting your speech into text...
  </p>
)}

{isRecording && liveTranscript && (
  <div className="mt-4 rounded-xl border border-cyan-400/20 bg-[#101629] p-3">
    <p className="mb-2 text-xs font-semibold text-cyan-300">
      LIVE TRANSCRIPT
    </p>
    <p className="text-sm leading-6 text-gray-200">
      {liveTranscript}
    </p>
  </div>
)}


                          {recordingError && (
                            <p className="mt-4 text-sm text-red-300">
                              {recordingError}
                            </p>
                          )}

                          {!recordingError &&
                            !isRecording &&
                            !isTranscribing && (
                              <p className="mt-3 text-xs leading-5 text-gray-500">
                                Your transcript will appear in the answer box.
                                Review it before submitting.
                              </p>
                            )}
                        </div>
                      </div>

                      {submissionError && (
                        <p className="mt-4 text-sm text-red-300">
                          {submissionError}
                        </p>
                      )}

                      <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
                        <button
                          onClick={handlePrevious}
                          disabled={
                            currentQuestionIndex === 0 ||
                            isSubmitting ||
                            isRecording ||
                            isTranscribing
                          }
                          className="rounded-xl border border-white/10 px-5 py-3 text-sm text-gray-300 transition hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-30"
                        >
                          Previous
                        </button>

                        {currentQuestionIndex < questions.length - 1 ? (
                          <button
                            onClick={handleNext}
                            disabled={
                              isSubmitting || isRecording || isTranscribing
                            }
                            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {isSubmitting ? (
                              <>
                                <LoaderCircle
                                  size={16}
                                  className="animate-spin"
                                />
                                Saving...
                              </>
                            ) : (
                              <>
                                Next Question
                                <ArrowRight size={16} />
                              </>
                            )}
                          </button>
                        ) : (
                          <button
                            onClick={handleFinalSubmit}
                            disabled={
                              isSubmitting || isRecording || isTranscribing
                            }
                            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 px-6 py-3 text-sm font-semibold transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {isSubmitting ? (
                              <>
                                <LoaderCircle
                                  size={16}
                                  className="animate-spin"
                                />
                                Submitting...
                              </>
                            ) : (
                              <>
                                Submit Answer
                                <Send size={16} />
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </>
                  ) : (
  <div className="flex min-h-[350px] flex-col items-center justify-center text-center">
    <LoaderCircle
      size={38}
      className="animate-spin text-cyan-400"
    />

    <h2 className="mt-5 text-xl font-semibold">
      Preparing Your Interview
    </h2>

    <p className="mt-2 text-sm text-gray-400">
      Please wait while your session is being restored.
    </p>
  </div>
)}
                </section>
              </div>

              {/* Interview sidebar */}
              <aside className="space-y-5">
                {/* Continuous camera preview */}
                <div className="overflow-hidden rounded-2xl border border-cyan-400/20 bg-[#101629]">
                  <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
                    <div className="flex items-center gap-2 text-sm font-semibold">
                      <Camera size={17} className="text-cyan-300" />
                      Live Camera
                    </div>

                    <span
  className={`flex items-center gap-2 text-xs ${
    devicesReady ? "text-green-300" : "text-gray-400"
  }`}
>
  <span
    className={`h-2 w-2 rounded-full ${
      devicesReady ? "animate-pulse bg-green-400" : "bg-gray-500"
    }`}
  />
  {devicesReady ? "Active" : "Inactive"}
</span>
                  </div>

                
                  <div className="relative aspect-video bg-black">
  <video
    ref={videoRef}
    autoPlay
    muted
    playsInline
    className="h-full w-full object-cover"
  />

  {/* Live eye tracking diagnostic panel */}
  <div className="absolute left-2 right-2 top-2 rounded-xl border border-white/20 bg-black/80 p-3 text-xs text-white backdrop-blur-sm">
    <div className="mb-2 flex items-center justify-between gap-2">
      <span className="font-semibold">LIVE EYE TRACKING</span>

      <span
        className={`rounded-full px-2 py-1 font-bold ${
          !faceTrackingReady ||
          !eyeTrackingData ||
          !eyeTrackingData.face_detected ||
          eyeTrackingData.message.includes("uncertain") ||
          eyeTrackingData.message.includes("unavailable")
            ? "bg-yellow-500/20 text-yellow-300"
            : eyeTrackingData.camera_facing
            ? "bg-green-500/20 text-green-300"
            : "bg-red-500/20 text-red-300"
        }`}
      >
        {!faceTrackingReady
          ? "LOADING"
          : !eyeTrackingData
          ? "WAITING"
          : !eyeTrackingData.face_detected
          ? "NO FACE"
          : eyeTrackingData.message.includes("uncertain") ||
            eyeTrackingData.message.includes("unavailable")
          ? "UNCERTAIN"
          : eyeTrackingData.camera_facing
          ? "LOOKING AT CAMERA"
          : "LOOKING AWAY"}
      </span>
    </div>

    <div className="grid grid-cols-2 gap-x-4 gap-y-2">
      <div>
        Left iris X:{" "}
        <span className="font-mono text-cyan-300">
          {eyeTrackingData?.leftHorizontal != null
            ? eyeTrackingData.leftHorizontal.toFixed(3)
            : "--"}
        </span>
      </div>

      <div>
        Right iris X:{" "}
        <span className="font-mono text-cyan-300">
          {eyeTrackingData?.rightHorizontal != null
            ? eyeTrackingData.rightHorizontal.toFixed(3)
            : "--"}
        </span>
      </div>

      <div>
        Left iris Y:{" "}
        <span className="font-mono text-cyan-300">
          {eyeTrackingData?.leftVertical != null
            ? eyeTrackingData.leftVertical.toFixed(3)
            : "--"}
        </span>
      </div>

      <div>
        Right iris Y:{" "}
        <span className="font-mono text-cyan-300">
          {eyeTrackingData?.rightVertical != null
            ? eyeTrackingData.rightVertical.toFixed(3)
            : "--"}
        </span>
      </div>
    </div>

    <p className="mt-2 border-t border-white/10 pt-2 text-gray-300">
      {eyeTrackingData?.message || "Waiting for camera analysis..."}
    </p>
  </div>
  {/* Live facial-expression analysis */}
<div className="border-t border-purple-400/20 bg-[#101629] p-3 text-xs text-white">
  <div className="flex items-center justify-between gap-2">
    <span className="font-semibold text-purple-300">
      FACIAL EXPRESSION ESTIMATE
    </span>

    <span
      className={`rounded-full px-2 py-1 font-bold ${
        emotionData?.face_detected
          ? "bg-green-500/20 text-green-300"
          : "bg-yellow-500/20 text-yellow-300"
      }`}
    >
      {emotionData?.face_detected ? "DETECTED" : "WAITING"}
    </span>
  </div>

  <div className="mt-2">
    <span className="text-gray-400">Estimated expression: </span>
    <span className="font-semibold text-purple-200">
      {emotionData?.dominant_expression || "--"}
    </span>
  </div>

  <p className="mt-2 text-gray-400">
    {emotionAnalysisStatus}
  </p>

  <p className="mt-1 text-gray-500">
    Facial-expression estimates are not definitive measurements of emotions or personality.
  </p>
</div>
</div>  

                  <div className="space-y-2 p-4 text-xs">
                    <div className="flex items-center gap-2 text-green-300">
                      <Camera size={15} />
                      Camera active
                    </div>

                    <div className="flex items-center gap-2 text-green-300">
                      <Mic size={15} />
                      Microphone active
                    </div>

                     <div
  className={`flex items-center gap-2 ${
    !faceTrackingReady
      ? "text-gray-400"
      : !faceDetected
      ? "text-yellow-300"
      : cameraFacing
      ? "text-green-300"
      : "text-yellow-300"
  }`}
>
  <Camera size={15} />
  {faceTrackingReady
    ? facePositionMessage
    : "Camera analysis is loading..."}
</div>

                    <div className="flex items-center gap-2">
                      {isSessionRecording ? (
                        <>
                          <span className="h-2 w-2 animate-pulse rounded-full bg-red-400" />
                          <span className="text-red-300">
                            Full interview recording active
                          </span>
                        </>
                      ) : isUploadingRecordings ? (
                        <span className="text-cyan-300">
                          Uploading recordings...
                        </span>
                      ) : recordingsUploaded ? (
                        <span className="text-green-300">
                          Recordings uploaded
                        </span>
                      ) : (
                        <span className="text-gray-400">
                          Recording not active
                        </span>
                      )}
                    </div>

                    {sessionRecordingError && (
                      <p className="text-red-300">
                        {sessionRecordingError}
                      </p>
                    )}
                  </div>
                </div>

                {/* Session overview */}
                <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 backdrop-blur-xl">
                  <h3 className="font-semibold">Session Overview</h3>

                  <div className="mt-5 space-y-5 text-sm">
                    <div>
                      <p className="text-gray-500">Interview Type</p>
                      <p className="mt-1 font-medium">
                        {interviewConfig.interviewType}
                      </p>
                    </div>

                    <div>
                      <p className="text-gray-500">Difficulty</p>
                      <p className="mt-1 font-medium">
                        {interviewConfig.difficulty}
                      </p>
                    </div>

                    <div>
                      <p className="text-gray-500">Domain</p>
                      <p className="mt-1 font-medium">
                        {interviewConfig.domain}
                      </p>
                    </div>

                    <div>
                      <p className="text-gray-500">Total Questions</p>
                      <p className="mt-1 font-medium">
                        {questions.length || interviewConfig.questionCount}
                      </p>
                    </div>

                    <div>
                      <p className="text-gray-500">Progress</p>
                      <p className="mt-1 font-medium text-cyan-300">
                        {questions.length
                          ? `${submittedCount} / ${questions.length} answers saved`
                          : "Waiting"}
                      </p>
                    </div>

                    <div>
                      <p className="text-gray-500">Session ID</p>
                      <p className="mt-1 break-all font-medium text-cyan-300">
                        {activeSessionId ?? sessionId ?? "Generating..."}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Countdown */}
                <div className="rounded-2xl border border-purple-400/20 bg-purple-500/5 p-6">
                  <div className="flex items-center gap-3 text-purple-300">
                    <Clock3 size={21} />
                    <h3 className="font-semibold">Interview Timer</h3>
                  </div>

                  <p
                    className={`mt-4 text-4xl font-bold tabular-nums ${
                      timeLeft <= 60 ? "text-red-300" : "text-cyan-300"
                    }`}
                  >
                    {formatTime(timeLeft)}
                  </p>

                  <p className="mt-2 text-xs text-gray-400">
                    {interviewConfig.questionCount} questions ·{" "}
                    {interviewConfig.questionCount} minutes
                  </p>
                </div>

                <div className="rounded-2xl border border-cyan-400/20 bg-cyan-400/5 p-6">
                  <CheckCircle2 className="mb-3 text-cyan-300" size={24} />

                  <h3 className="font-semibold">Stay Focused</h3>

                  <p className="mt-2 text-sm leading-6 text-gray-400">
                    Read each question carefully and structure your answers
                    clearly.
                  </p>
                </div>

                <button
                  onClick={handleEndInterview}
                  disabled={isTranscribing || isUploadingRecordings}
                  className="w-full rounded-xl border border-red-400/20 bg-red-500/10 px-5 py-3 text-sm font-medium text-red-300 transition hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  End Interview
                </button>
              </aside>
            </section>
          </>
        )}

        <footer className="mt-10 border-t border-white/10 py-6 text-center text-sm text-gray-500">
          SmartHire AI · Interview Practice Environment
        </footer>
      </main>
    </div>
  );
};



export default InterviewRoom;