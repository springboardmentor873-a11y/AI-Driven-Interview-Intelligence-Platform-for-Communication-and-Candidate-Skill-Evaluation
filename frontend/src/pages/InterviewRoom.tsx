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

  const [deviceStream, setDeviceStream] = useState<MediaStream | null>(null);
  const [devicesReady, setDevicesReady] = useState(false);
  const [deviceError, setDeviceError] = useState("");
  const [deviceRetry, setDeviceRetry] = useState(0);

  const deviceStreamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const [emotionData, setEmotionData] =
    useState<EmotionAnalysisResponse | null>(null);
  const [emotionAnalysisStatus, setEmotionAnalysisStatus] =
    useState("Waiting for camera...");

  const emotionRequestInProgressRef = useRef(false);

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

  const faceTrackingMetricsRef = useRef({
    totalSamples: 0,
    faceDetectedSamples: 0,
    validGazeSamples: 0,
    cameraFacingSamples: 0,
  });

  const spokenTranscriptsRef = useRef<Record<number, string>>({});

  const answerDeliveryMetricsRef = useRef<
    Record<number, {
      word_count: number;
      filler_word_count: number;
    }>
  >({});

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

  const buildInterviewDeliveryEvidence =
    (): InterviewDeliveryEvidence => {
      const camera = faceTrackingMetricsRef.current;
      const answerMetrics = Object.values(answerDeliveryMetricsRef.current);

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
            totalWordCount > 0 ? (fillerWordCount / totalWordCount) * 100 : 0,
        },
      };
    };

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

  const [timeLeft, setTimeLeft] = useState(
    Number(config.questionCount || 10) * 60
  );

  const [timeExpired, setTimeExpired] = useState(false);

  const stopInterviewDevices = () => {
    deviceStreamRef.current?.getTracks().forEach((track) => {
      track.stop();
    });

    deviceStreamRef.current = null;
    setDeviceStream(null);
    setDevicesReady(false);
  };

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

      if (timestamp - lastFaceUpdateRef.current < 500) {
        return;
      }

      lastFaceUpdateRef.current = timestamp;

      const video = videoRef.current;

      if (!video || video.readyState < 2) return;

      try {
        const result = detectFacePosition(video, timestamp);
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
          previous === result.face_detected ? previous : result.face_detected
        );

        setCameraFacing((previous) =>
          previous === result.camera_facing ? previous : result.camera_facing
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
  }, [
    faceTrackingReady,
    recordingConsent,
    devicesReady,
    deviceStream,
    activeSessionId,
    loading,
    isCompleted,
    timeExpired,
  ]);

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

  useEffect(() => {
    if (!devicesReady || !recordingConsent) return;

    const requestKey = `${
      sessionId && !isPreview ? sessionId : "new"
    }-${retryKey}`;

    if (requestStarted.current === requestKey) return;

    requestStarted.current = requestKey;

    const loadQuestions = async () => {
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

  const getSupportedMimeType = (types: string[]) => {
    if (typeof MediaRecorder === "undefined") return "";

    return (
      types.find((type) => MediaRecorder.isTypeSupported(type)) || ""
    );
  };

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
      // Handled by caller
    });

    return uploadTask;
  };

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

  useEffect(() => {
    if (timeLeft === 0 && activeSessionId && !isCompleted) {
      setTimeExpired(true);
    }
  }, [timeLeft, activeSessionId, isCompleted]);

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

    delete spokenTranscriptsRef.current[questionNumber];
    delete answerDeliveryMetricsRef.current[questionNumber];

    setAnswers((previous) => ({
      ...previous,
      [questionNumber]: value,
    }));

    setSubmissionError("");
  };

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
            // Stopped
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

    if (!result) return;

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

    navigate("/job-seeker");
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
    <div className="min-h-screen bg-[#eef2f6] px-3 pb-28 pt-4 text-slate-800 sm:px-6 lg:px-8">
      <main className="mx-auto max-w-[1600px] pt-[74px]">
        {/* Fixed Top Ticker + Portal Header */}
        <div className="fixed left-0 right-0 top-0 z-50 mx-auto max-w-[1600px] bg-white shadow-sm">
          <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
            <div className="shrink-0 bg-[#083b68] px-3.5 py-1 text-[10px] font-bold uppercase tracking-wider text-white">
              Live Session
            </div>
            <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-3 py-1 text-[11px] font-semibold">
              <span>
                SmartHire AI Assessment Room — Keep camera &amp; microphone active throughout the session.
              </span>
            </div>
          </div>

          <header className="flex h-[52px] items-center justify-between gap-3 border-b border-slate-200 bg-[#0b4f8a] px-4 text-white">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="rounded bg-[#f4b400] px-2 py-0.5 text-[11px] font-bold text-slate-950">
                SMARTHIRE AI
              </span>
              <h1 className="truncate text-sm font-bold sm:text-base">
                Interview Room
              </h1>
            </div>

            {!isCompleted && !timeExpired && recordingConsent && (
              <div className="flex min-w-0 flex-1 justify-center">
                <div className="flex items-center gap-2 rounded border border-amber-300 bg-[#083b68] px-3 py-1 text-center">
                  <Clock3 size={14} className="text-[#f4b400]" />
                  <span className="hidden text-[11px] font-bold uppercase text-amber-200 sm:inline">
                    Time
                  </span>
                  <p
                    className={`text-sm font-bold tabular-nums sm:text-base ${
                      timeLeft <= 60 ? "text-red-300" : "text-[#f4b400]"
                    }`}
                  >
                    {formatTime(timeLeft)}
                  </p>
                  <span className="hidden text-[11px] text-blue-200 lg:inline">
                    · {interviewConfig.questionCount} Qs
                  </span>
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={handleEndInterview}
              disabled={isTranscribing || isUploadingRecordings}
              className="flex shrink-0 items-center gap-1.5 rounded bg-white/10 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-red-600 disabled:opacity-40"
            >
              <ArrowLeft size={15} />
              End Interview
            </button>
          </header>
        </div>

        {/* Device permission error */}
        {deviceError ? (
          <section className="mt-6 overflow-hidden rounded border border-slate-200 bg-white text-center shadow-sm">
            <div className="bg-[#0b4f8a] px-5 py-2.5 text-left text-xs font-bold uppercase tracking-wider text-white">
              Device Verification Notice
            </div>
            <div className="border-l-4 border-l-red-600 p-8">
              <CameraOff size={40} className="mx-auto text-red-600" />
              <h2 className="mt-4 text-xl font-bold text-slate-900">
                Camera and Microphone Required
              </h2>
              <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-red-700">
                {deviceError}
              </p>
              <button
                type="button"
                onClick={handleDeviceRetry}
                className="mt-6 inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-6 py-2.5 text-xs font-bold uppercase tracking-wide text-white hover:bg-[#083b68]"
              >
                <RefreshCw size={15} />
                Retry Device Access
              </button>
            </div>
          </section>
        ) : !devicesReady && !isCompleted && !timeExpired ? (
          <section className="mt-6 flex min-h-[340px] flex-col items-center justify-center rounded border border-slate-200 bg-white p-6 text-center shadow-sm">
            <LoaderCircle size={40} className="animate-spin text-[#0b4f8a]" />
            <h2 className="mt-4 text-xl font-bold text-[#0b4f8a]">
              Activating Camera and Microphone
            </h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Please allow access to both devices.
            </p>
          </section>
        ) : !recordingConsent ? (
          <section className="mx-auto mt-6 max-w-2xl overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-3 text-white">
              <span className="text-xs font-bold uppercase tracking-wider">
                Mandatory Recording Consent
              </span>
              <span className="rounded bg-[#f4b400] px-2 py-0.5 text-[10px] font-bold text-slate-950">
                STEP 1
              </span>
            </div>

            <div className="border-l-4 border-l-[#f4b400] p-6 sm:p-8">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-[#0b4f8a]">
                <ShieldCheck size={30} />
              </div>

              <h2 className="mt-4 text-center text-2xl font-bold text-[#0b4f8a]">
                Interview Recording Consent
              </h2>

              <p className="mt-3 text-center text-sm leading-6 text-slate-600">
                SmartHire AI will record your interview session using your
                camera and microphone. A combined video recording and a
                separate audio recording will be created and uploaded to your
                interview session.
              </p>

              <div className="mt-5 space-y-2.5 rounded border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
                <div className="flex items-center gap-3">
                  <Video size={17} className="text-[#0b4f8a]" />
                  <span>Full interview video recording</span>
                </div>

                <div className="flex items-center gap-3">
                  <Mic size={17} className="text-[#0b4f8a]" />
                  <span>Separate interview audio recording</span>
                </div>

                <div className="flex items-center gap-3">
                  <ShieldCheck size={17} className="text-emerald-700" />
                  <span>Recordings are associated with your interview session</span>
                </div>
              </div>

              <label className="mt-5 flex cursor-pointer items-start gap-3 rounded border border-amber-200 bg-amber-50/60 p-3.5 text-sm leading-6 text-slate-800">
                <input
                  type="checkbox"
                  checked={recordingConsentChecked}
                  onChange={(event) =>
                    setRecordingConsentChecked(event.target.checked)
                  }
                  className="mt-1 h-4 w-4 accent-[#0b4f8a]"
                />
                <span>
                  I understand and consent to the recording of my interview
                  video and audio for this session.
                </span>
              </label>

              <button
                type="button"
                onClick={handleRecordingConsent}
                disabled={!recordingConsentChecked}
                className="mt-6 w-full rounded bg-[#0b4f8a] px-6 py-3 text-xs font-bold uppercase tracking-wider text-white shadow-sm transition hover:bg-[#083b68] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Continue to Interview
              </button>

              <p className="mt-3 text-center text-xs text-slate-500">
                No full-session recording starts before you provide consent.
              </p>
            </div>
          </section>
        ) : (
          <section className="mt-4 grid items-start gap-5 pb-6 lg:grid-cols-[minmax(0,1.12fr)_minmax(380px,0.88fr)] xl:gap-6">
            <div className="min-w-0 space-y-4">
              {/* Session Banner Card */}
              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0b4f8a] px-5 py-2.5 text-white">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                    <Sparkles size={15} className="text-[#f4b400]" />
                    <span>AI-Generated Interview</span>
                  </div>

                  <span className="rounded bg-[#f4b400] px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
                    LIVE AI QUESTIONS
                  </span>
                </div>

                <div className="flex items-center gap-3.5 border-l-4 border-l-[#f4b400] p-4 sm:p-5">
                  <div className="rounded bg-blue-50 p-3 text-[#0b4f8a]">
                    <BrainCircuit size={24} />
                  </div>

                  <div>
                    <h2 className="text-lg font-bold text-[#0b4f8a] sm:text-xl">
                      {interviewConfig.interviewType} Interview
                    </h2>

                    <p className="mt-0.5 text-xs font-medium text-slate-600 sm:text-sm">
                      {interviewConfig.domain} · {interviewConfig.difficulty}
                    </p>
                  </div>
                </div>
              </motion.div>

              {/* Main Question / Completion Card */}
              <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
                {loading ? (
                  <div className="flex min-h-[340px] flex-col items-center justify-center p-6 text-center">
                    <LoaderCircle size={40} className="animate-spin text-[#0b4f8a]" />
                    <h2 className="mt-4 text-xl font-bold text-[#0b4f8a]">
                      {sessionId && !isPreview
                        ? "Restoring Your Interview"
                        : "Generating Your Interview"}
                    </h2>
                    <p className="mt-2 max-w-sm text-sm text-slate-600">
                      Please wait while your interview session is loaded.
                    </p>
                  </div>
                ) : error ? (
                  <div className="flex min-h-[340px] flex-col items-center justify-center p-6 text-center">
                    <div className="rounded bg-red-50 p-3.5 text-red-600">
                      <BrainCircuit size={30} />
                    </div>
                    <h2 className="mt-4 text-xl font-bold text-slate-900">
                      Interview Loading Failed
                    </h2>
                    <p className="mt-2 max-w-md text-sm text-red-700">
                      {error}
                    </p>
                    <button
                      type="button"
                      onClick={handleRetry}
                      className="mt-5 inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-6 py-2.5 text-xs font-bold uppercase tracking-wide text-white hover:bg-[#083b68]"
                    >
                      <RefreshCw size={15} />
                      Try Again
                    </button>
                  </div>
                ) : isCompleted ? (
                  <div className="p-6 text-center">
                    <div className="mx-auto w-fit rounded-full bg-emerald-100 p-4 text-emerald-700">
                      <CheckCircle2 size={38} />
                    </div>

                    <h2 className="mt-4 text-2xl font-bold text-[#0b4f8a]">
                      Interview Completed!
                    </h2>

                    <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
                      All your answers have been successfully saved.
                    </p>

                    <p className="mt-2 text-xs font-bold uppercase text-[#0b4f8a]">
                      {submittedCount} of {questions.length} answers submitted
                    </p>

                    {/* AI Evaluation Results */}
                    <div className="mx-auto mt-6 w-full max-w-2xl overflow-hidden rounded border border-slate-200 bg-slate-50 text-left">
                      <div className="bg-[#0b4f8a] px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-white">
                        AI Interview Evaluation
                      </div>

                      <div className="p-5">
                        {evaluationLoading ? (
                          <p className="flex items-center gap-2 text-sm text-[#0b4f8a]">
                            <LoaderCircle size={16} className="animate-spin" />
                            Loading your evaluation...
                          </p>
                        ) : evaluationError ? (
                          <p className="text-sm font-medium text-amber-800">
                            {evaluationError}
                          </p>
                        ) : evaluation ? (
                          <>
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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
                                  className="rounded border border-slate-200 border-l-4 border-l-[#0b4f8a] bg-white p-3.5"
                                >
                                  <p className="text-[11px] font-bold uppercase text-slate-500">
                                    {item.label}
                                  </p>
                                  <p className="mt-1.5 text-2xl font-bold text-[#0b4f8a]">
                                    {item.score !== null ? `${item.score}/100` : "N/A"}
                                  </p>
                                </div>
                              ))}
                            </div>

                            <div className="mt-3 rounded border border-amber-200 bg-amber-50 p-3.5 text-xs leading-5 text-amber-950">
                              This experimental indicator uses camera-facing estimates and
                              filler-word counts from recognized spoken answers. It is not
                              a psychological confidence, personality, emotion, or attention
                              measurement. If there is insufficient evidence, the score
                              appears as N/A.
                            </div>

                            <div className="mt-4 rounded border border-slate-200 border-l-4 border-l-[#f4b400] bg-white p-4">
                              <p className="text-xs font-bold uppercase text-slate-500">
                                Overall Score
                              </p>
                              <p className="mt-1 text-3xl font-bold text-[#0b4f8a]">
                                {evaluation.overall_score !== null
                                  ? `${evaluation.overall_score}/100`
                                  : "Not available"}
                              </p>

                              {evaluation.overall_score !== null && (
                                <p className="mt-1.5 text-xs font-bold uppercase text-emerald-700">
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
                              <div key={section.title} className="mt-4">
                                <h4 className="text-xs font-bold uppercase tracking-wide text-[#0b4f8a]">
                                  {section.title}
                                </h4>

                                {section.items.length > 0 ? (
                                  <ul className="mt-1.5 list-disc space-y-1.5 pl-5 text-sm text-slate-700">
                                    {section.items.map((item, idx) => (
                                      <li key={idx}>{item}</li>
                                    ))}
                                  </ul>
                                ) : (
                                  <p className="mt-1 text-xs text-slate-500">
                                    No information available.
                                  </p>
                                )}
                              </div>
                            ))}
                          </>
                        ) : (
                          <p className="text-sm text-slate-600">
                            Evaluation results are not available yet.
                          </p>
                        )}
                      </div>
                    </div>

                    {isUploadingRecordings && (
                      <p className="mt-4 flex items-center justify-center gap-2 text-xs font-bold text-[#0b4f8a]">
                        <LoaderCircle size={15} className="animate-spin" />
                        Uploading interview recordings...
                      </p>
                    )}

                    {recordingsUploaded && (
                      <p className="mt-4 text-xs font-bold text-emerald-700">
                        Interview recordings uploaded successfully.
                      </p>
                    )}

                    {sessionRecordingError && (
                      <div className="mt-4">
                        <p className="text-xs font-semibold text-red-700">
                          {sessionRecordingError}
                        </p>
                        <button
                          type="button"
                          onClick={handleRetryRecordingUpload}
                          disabled={isUploadingRecordings}
                          className="mt-2 rounded border border-[#0b4f8a] bg-blue-50 px-4 py-1.5 text-xs font-bold text-[#0b4f8a] disabled:opacity-50"
                        >
                          Retry Recording Upload
                        </button>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={() => navigate("/interviews")}
                      className="mt-6 rounded bg-[#0b4f8a] px-6 py-2.5 text-xs font-bold uppercase tracking-wide text-white hover:bg-[#083b68]"
                    >
                      Back to Interviews
                    </button>
                  </div>
                ) : timeExpired ? (
                  <div className="flex min-h-[340px] flex-col items-center justify-center p-6 text-center">
                    <div className="rounded-full bg-red-100 p-4 text-red-700">
                      <Clock3 size={38} />
                    </div>

                    <h2 className="mt-4 text-2xl font-bold text-slate-900">
                      Interview Time Expired
                    </h2>

                    <p className="mt-2 max-w-md text-sm text-slate-600">
                      Your interview timer has ended. Your previously
                      submitted answers remain saved.
                    </p>

                    <p className="mt-2 text-xs font-bold uppercase text-[#0b4f8a]">
                      {submittedCount} of {questions.length} answers saved
                    </p>

                    {isUploadingRecordings && (
                      <p className="mt-4 flex items-center gap-2 text-xs font-bold text-[#0b4f8a]">
                        <LoaderCircle size={15} className="animate-spin" />
                        Uploading interview recordings...
                      </p>
                    )}

                    {recordingsUploaded && (
                      <p className="mt-4 text-xs font-bold text-emerald-700">
                        Interview recordings uploaded successfully.
                      </p>
                    )}

                    {sessionRecordingError && (
                      <div className="mt-4">
                        <p className="text-xs font-semibold text-red-700">
                          {sessionRecordingError}
                        </p>
                        <button
                          type="button"
                          onClick={handleRetryRecordingUpload}
                          disabled={isUploadingRecordings}
                          className="mt-2 rounded border border-[#0b4f8a] bg-blue-50 px-4 py-1.5 text-xs font-bold text-[#0b4f8a] disabled:opacity-50"
                        >
                          Retry Recording Upload
                        </button>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={handleEndInterview}
                      disabled={isUploadingRecordings}
                      className="mt-6 rounded bg-[#0b4f8a] px-6 py-2.5 text-xs font-bold uppercase tracking-wide text-white disabled:opacity-50"
                    >
                      Exit Interview
                    </button>
                  </div>
                ) : currentQuestion ? (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0b4f8a] px-5 py-3 text-white">
                      <div>
                        <p className="text-[10px] font-bold uppercase tracking-wider text-amber-300">
                          AI-Generated Question
                        </p>
                        <h2 className="text-base font-bold">
                          Question {currentQuestionIndex + 1} of {questions.length}
                        </h2>
                      </div>

                      <span className="rounded bg-[#f4b400] px-3 py-1 text-xs font-bold text-slate-950">
                        {currentQuestion.category}
                      </span>
                    </div>

                    <div className="p-5 sm:p-6">
                      <div className="rounded border border-slate-200 border-l-4 border-l-[#0b4f8a] bg-slate-50 p-5">
                        <div className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#0b4f8a]">
                          <MessageSquareText size={16} />
                          <span>Interview Question</span>
                        </div>

                        <p className="text-lg font-semibold leading-8 text-slate-900 sm:text-xl">
                          {currentQuestion.question}
                        </p>
                      </div>

                      <div className="mt-6">
                        <label className="mb-2 block text-xs font-bold uppercase tracking-wide text-slate-700">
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
                          rows={6}
                          placeholder="Write your answer here or use the microphone below..."
                          className="w-full resize-y rounded border border-slate-300 bg-white p-4 text-sm leading-6 text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-[#0b4f8a] disabled:bg-slate-100"
                        />

                        <p className="mt-1.5 text-xs text-slate-500">
                          {(answers[currentQuestion.question_number] || "").trim().length}{" "}
                          characters entered
                        </p>

                        {/* Voice answer controls */}
                        <div className="mt-4 rounded border border-slate-200 border-l-4 border-l-[#f4b400] bg-slate-50 p-4">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <h3 className="text-sm font-bold text-[#0b4f8a]">
                                Voice Answer
                              </h3>

                              <p className="text-xs text-slate-600">
                                Record your spoken answer and convert it into text.
                              </p>
                            </div>

                            {isRecording && (
                              <span className="flex items-center gap-1.5 rounded bg-red-100 px-2.5 py-0.5 text-xs font-bold text-red-700">
                                <span className="h-2 w-2 animate-pulse rounded-full bg-red-600" />
                                Recording
                              </span>
                            )}
                          </div>

                          <div className="mt-3.5 flex flex-wrap gap-3">
                            {!isRecording ? (
                              <button
                                type="button"
                                onClick={handleStartRecording}
                                disabled={isTranscribing || isSubmitting}
                                className="inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-4 py-2 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68] disabled:cursor-not-allowed disabled:opacity-50"
                              >
                                {isTranscribing ? (
                                  <>
                                    <LoaderCircle size={15} className="animate-spin" />
                                    Transcribing...
                                  </>
                                ) : (
                                  <>
                                    <Mic size={15} />
                                    Start Recording
                                  </>
                                )}
                              </button>
                            ) : (
                              <button
                                type="button"
                                onClick={handleStopRecording}
                                className="inline-flex items-center gap-2 rounded bg-red-600 px-4 py-2 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-red-700"
                              >
                                <MicOff size={15} />
                                Stop Recording
                              </button>
                            )}
                          </div>

                          {isTranscribing && (
                            <p className="mt-3 flex items-center gap-2 text-xs font-semibold text-[#0b4f8a]">
                              <LoaderCircle size={15} className="animate-spin" />
                              Converting your speech into text...
                            </p>
                          )}

                          {isRecording && liveTranscript && (
                            <div className="mt-3 rounded border border-slate-200 bg-white p-3">
                              <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-[#0b4f8a]">
                                Live Transcript
                              </p>
                              <p className="text-xs leading-5 text-slate-700">
                                {liveTranscript}
                              </p>
                            </div>
                          )}

                          {recordingError && (
                            <p className="mt-3 text-xs font-semibold text-red-700">
                              {recordingError}
                            </p>
                          )}

                          {!recordingError &&
                            !isRecording &&
                            !isTranscribing && (
                              <p className="mt-2.5 text-xs text-slate-500">
                                Your transcript will appear in the answer box.
                                Review it before submitting.
                              </p>
                            )}
                        </div>
                      </div>

                      {submissionError && (
                        <div className="mt-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-semibold text-red-800">
                          {submissionError}
                        </div>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="flex min-h-[340px] flex-col items-center justify-center p-6 text-center">
                    <LoaderCircle size={38} className="animate-spin text-[#0b4f8a]" />
                    <h2 className="mt-4 text-xl font-bold text-[#0b4f8a]">
                      Preparing Your Interview
                    </h2>
                    <p className="mt-1.5 text-sm text-slate-600">
                      Please wait while your session is being restored.
                    </p>
                  </div>
                )}
              </section>
            </div>

            {/* Interview sidebar */}
            <aside className="grid min-w-0 grid-cols-1 items-start gap-4 md:grid-cols-2 lg:sticky lg:top-[92px] lg:grid-cols-1">
              {/* Continuous camera preview */}
              <div className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center justify-between bg-[#0b4f8a] px-4 py-2.5 text-white">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                    <Camera size={15} className="text-[#f4b400]" />
                    <span>Live Camera</span>
                  </div>

                  <span
                    className={`flex items-center gap-1.5 rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                      devicesReady
                        ? "bg-emerald-400 text-slate-950"
                        : "bg-slate-200 text-slate-700"
                    }`}
                  >
                    {devicesReady ? "Active" : "Inactive"}
                  </span>
                </div>

                <div className="relative aspect-[16/10] bg-slate-950">
                  <video
                    ref={videoRef}
                    autoPlay
                    muted
                    playsInline
                    className="h-full w-full object-cover"
                  />

                  {/* Live eye tracking diagnostic panel */}
                  <div className="absolute left-2 right-2 top-2 rounded border border-white/25 bg-slate-950/90 p-2.5 text-[11px] text-white backdrop-blur-sm">
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <span className="font-bold uppercase tracking-wider text-amber-300">
                        Live Eye Tracking
                      </span>

                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                          !faceTrackingReady ||
                          !eyeTrackingData ||
                          !eyeTrackingData.face_detected ||
                          eyeTrackingData.message.includes("uncertain") ||
                          eyeTrackingData.message.includes("unavailable")
                            ? "bg-amber-200 text-amber-950"
                            : eyeTrackingData.camera_facing
                            ? "bg-emerald-200 text-emerald-950"
                            : "bg-red-200 text-red-950"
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

                    <div className="grid grid-cols-2 gap-x-3 gap-y-1">
                      <div>
                        Left iris X:{" "}
                        <span className="font-mono text-amber-300">
                          {eyeTrackingData?.leftHorizontal != null
                            ? eyeTrackingData.leftHorizontal.toFixed(3)
                            : "--"}
                        </span>
                      </div>

                      <div>
                        Right iris X:{" "}
                        <span className="font-mono text-amber-300">
                          {eyeTrackingData?.rightHorizontal != null
                            ? eyeTrackingData.rightHorizontal.toFixed(3)
                            : "--"}
                        </span>
                      </div>

                      <div>
                        Left iris Y:{" "}
                        <span className="font-mono text-amber-300">
                          {eyeTrackingData?.leftVertical != null
                            ? eyeTrackingData.leftVertical.toFixed(3)
                            : "--"}
                        </span>
                      </div>

                      <div>
                        Right iris Y:{" "}
                        <span className="font-mono text-amber-300">
                          {eyeTrackingData?.rightVertical != null
                            ? eyeTrackingData.rightVertical.toFixed(3)
                            : "--"}
                        </span>
                      </div>
                    </div>

                    <p className="mt-1.5 border-t border-white/15 pt-1.5 text-slate-300">
                      {eyeTrackingData?.message || "Waiting for camera analysis..."}
                    </p>
                  </div>
                </div>

                {/* Live facial-expression analysis */}
                <div className="border-t border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold uppercase text-[#0b4f8a]">
                      Facial Expression Estimate
                    </span>

                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                        emotionData?.face_detected
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-900"
                      }`}
                    >
                      {emotionData?.face_detected ? "DETECTED" : "WAITING"}
                    </span>
                  </div>

                  <div className="mt-1.5">
                    <span className="text-slate-500">Estimated expression: </span>
                    <span className="font-bold text-[#0b4f8a]">
                      {emotionData?.dominant_expression || "--"}
                    </span>
                  </div>

                  <p className="mt-1 text-[11px] text-slate-500">
                    {emotionAnalysisStatus}
                  </p>

                  <p className="mt-1 text-[11px] text-slate-400">
                    Facial-expression estimates are not definitive measurements of emotions or personality.
                  </p>
                </div>

                <div className="space-y-1.5 border-t border-slate-200 bg-white p-4 text-xs">
                  <div className="flex items-center gap-2 font-semibold text-emerald-700">
                    <Camera size={14} />
                    Camera active
                  </div>

                  <div className="flex items-center gap-2 font-semibold text-emerald-700">
                    <Mic size={14} />
                    Microphone active
                  </div>

                  <div
                    className={`flex items-center gap-2 font-medium ${
                      !faceTrackingReady
                        ? "text-slate-500"
                        : !faceDetected
                        ? "text-amber-700"
                        : cameraFacing
                        ? "text-emerald-700"
                        : "text-amber-700"
                    }`}
                  >
                    <Camera size={14} />
                    {faceTrackingReady
                      ? facePositionMessage
                      : "Camera analysis is loading..."}
                  </div>

                  <div className="flex items-center gap-2 font-medium">
                    {isSessionRecording ? (
                      <>
                        <span className="h-2 w-2 animate-pulse rounded-full bg-red-600" />
                        <span className="text-red-700">
                          Full interview recording active
                        </span>
                      </>
                    ) : isUploadingRecordings ? (
                      <span className="text-[#0b4f8a]">
                        Uploading recordings...
                      </span>
                    ) : recordingsUploaded ? (
                      <span className="text-emerald-700">
                        Recordings uploaded
                      </span>
                    ) : (
                      <span className="text-slate-500">
                        Recording not active
                      </span>
                    )}
                  </div>

                  {sessionRecordingError && (
                    <p className="font-semibold text-red-700">
                      {sessionRecordingError}
                    </p>
                  )}
                </div>
              </div>

              {/* Session Overview */}
              <div className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
                <div className="bg-[#0b4f8a] px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-white">
                  Session Overview
                </div>
                <div className="space-y-2.5 border-l-4 border-l-[#f4b400] p-4 text-xs">
                  <div>
                    <p className="font-bold uppercase text-slate-400">Interview Type</p>
                    <p className="mt-0.5 font-semibold text-slate-800">{interviewConfig.interviewType}</p>
                  </div>
                  <div>
                    <p className="font-bold uppercase text-slate-400">Difficulty</p>
                    <p className="mt-0.5 font-semibold text-slate-800">{interviewConfig.difficulty}</p>
                  </div>
                  <div>
                    <p className="font-bold uppercase text-slate-400">Domain</p>
                    <p className="mt-0.5 font-semibold text-slate-800">{interviewConfig.domain}</p>
                  </div>
                  <div>
                    <p className="font-bold uppercase text-slate-400">Total Questions</p>
                    <p className="mt-0.5 font-semibold text-slate-800">{questions.length || interviewConfig.questionCount}</p>
                  </div>
                  <div>
                    <p className="font-bold uppercase text-slate-400">Session ID</p>
                    <p className="mt-0.5 break-all font-bold text-[#0b4f8a]">{activeSessionId ?? sessionId ?? "Generating..."}</p>
                  </div>
                </div>
              </div>
            </aside>
          </section>
        )}

        {recordingConsent && !isCompleted && !timeExpired && devicesReady && !loading && !error && (
          <div className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-300 bg-white px-3 py-2.5 shadow-md sm:px-6">
            <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-3">
              <div className="flex flex-1 items-center justify-start">
                <span className="text-xs font-bold uppercase tracking-wide text-[#0b4f8a]">
                  Interview Controls
                </span>
              </div>
              <div className="flex items-center gap-2 sm:gap-3">
                <button
                  type="button"
                  onClick={handlePrevious}
                  disabled={currentQuestionIndex === 0 || isSubmitting || isRecording || isTranscribing}
                  className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-slate-50 px-3 py-2.5 text-xs font-bold uppercase text-slate-700 transition hover:bg-slate-100 disabled:opacity-30 sm:px-4"
                >
                  <ArrowLeft size={15} />
                  <span className="hidden sm:inline">Previous</span>
                </button>
                <button
                  type="button"
                  onClick={isRecording ? handleStopRecording : handleStartRecording}
                  disabled={isTranscribing || isSubmitting || !currentQuestion || timeExpired}
                  aria-label={isRecording ? "Stop voice recording" : "Start voice recording"}
                  className={`flex h-11 w-11 items-center justify-center rounded-full border shadow-sm transition disabled:opacity-40 ${
                    isRecording
                      ? "border-red-700 bg-red-600 text-white"
                      : "border-[#083b68] bg-[#f4b400] text-slate-950 hover:bg-amber-400"
                  }`}
                >
                  {isRecording ? <MicOff size={18} /> : <Mic size={18} />}
                </button>
                {currentQuestionIndex < questions.length - 1 ? (
                  <button
                    type="button"
                    onClick={handleNext}
                    disabled={isSubmitting || isRecording || isTranscribing}
                    className="inline-flex items-center gap-1.5 rounded bg-[#0b4f8a] px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68] disabled:opacity-40 sm:px-5"
                  >
                    <span className="hidden sm:inline">Next</span>
                    <ArrowRight size={15} />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handleFinalSubmit}
                    disabled={isSubmitting || isRecording || isTranscribing}
                    className="inline-flex items-center gap-1.5 rounded bg-[#0b4f8a] px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68] disabled:opacity-40 sm:px-5"
                  >
                    <span className="hidden sm:inline">Submit</span>
                    <Send size={15} />
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        <footer className="mt-8 border-t border-slate-300 py-5 text-center text-xs text-slate-500">
          SmartHire AI · Interview Practice Environment
        </footer>
      </main>
    </div>
  );
};

export default InterviewRoom;
