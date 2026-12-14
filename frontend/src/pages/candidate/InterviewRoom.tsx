
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, Link } from "react-router-dom";

import {
  createInterviewSession,
  updateInterviewSession,
  uploadInterviewRecording,
  type GenerateInterviewQuestionsResponse,
} from "../../api/interview";

import {
  getInterviewMediaStream,
  clearInterviewMediaStream,
} from "../../utils/interviewMedia";

import {
  ArrowLeft,
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  Flag,
  ShieldCheck,
  Camera,
  CameraOff,
  Mic,
  MicOff,
  Video,
  Loader2,
  Clock,
  Lock,
} from "lucide-react";

// Time allocation for each question.
const getQuestionTime = (difficulty?: string) => {
  switch (difficulty?.toLowerCase()) {
    case "easy":
      return 60;
    case "medium":
      return 120;
    case "hard":
      return 180;
    default:
      return 120;
  }
};

// Convert seconds into MM:SS.
const formatTime = (seconds: number) => {
  const safeSeconds = Math.max(0, seconds);
  const minutes = Math.floor(safeSeconds / 60);
  const remainingSeconds = safeSeconds % 60;

  return `${String(minutes).padStart(2, "0")}:${String(
    remainingSeconds
  ).padStart(2, "0")}`;
};

function InterviewRoom() {
  const location = useLocation();
  const navigate = useNavigate();

  const interview =
    location.state?.interview as
      | GenerateInterviewQuestionsResponse
      | undefined;

  const questions = interview?.questions ?? [];
  const totalQuestions = questions.length;

  // Calculate question time limits.
  const questionTimeLimits = useMemo(() => {
    return questions.map((question) =>
      getQuestionTime(question.difficulty || interview?.difficulty)
    );
  }, [interview?.difficulty, questions]);

  // Overall time = total question time + 2 minutes buffer.
  const totalInterviewSeconds = useMemo(() => {
    return (
      questionTimeLimits.reduce((total, time) => total + time, 0) + 120
    );
  }, [questionTimeLimits]);

  // Question and manually typed answer states.
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, string>>({});

  // Spoken transcripts are stored separately from typed answers.
  const [spokenTranscripts, setSpokenTranscripts] = useState<
    Record<number, string>
  >({});

  const [interimTranscript, setInterimTranscript] = useState("");

  const spokenTranscriptsRef = useRef<Record<number, string>>({});

  const [questionRemainingTimes, setQuestionRemainingTimes] = useState<
    number[]
  >([]);

  const [overallRemainingTime, setOverallRemainingTime] = useState(0);

  const [timersReady, setTimersReady] = useState(false);
  const [timerWarning, setTimerWarning] = useState(false);
  const [timerFinished, setTimerFinished] = useState(false);

  const [lockedQuestions, setLockedQuestions] = useState<number[]>([]);

  const [showFinishConfirmation, setShowFinishConfirmation] =
    useState(false);

  // Session states.
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [sessionError, setSessionError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [isUploadingRecording, setIsUploadingRecording] = useState(false);

  const sessionCreationStarted = useRef(false);
  const finishStartedRef = useRef(false);
  const autoSubmitAttemptedRef = useRef(false);

  const answersRef = useRef<Record<number, string>>({});
  const currentIndexRef = useRef(currentIndex);

  const questionRemainingTimesRef = useRef<number[]>([]);
  const overallRemainingTimeRef = useRef(0);

  const lockedQuestionsRef = useRef<Set<number>>(new Set());

  const timerFinishRef = useRef<(() => void) | null>(null);
  const autoAdvanceTimeoutRef = useRef<number | null>(null);

  // Camera and microphone states.
  const [mediaStream, setMediaStream] = useState<MediaStream | null>(null);
  const [cameraEnabled, setCameraEnabled] = useState(false);
  const [micEnabled, setMicEnabled] = useState(false);
  const [deviceError, setDeviceError] = useState("");

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);

  // Recording states.
  const [isRecording, setIsRecording] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordingUrl, setRecordingUrl] = useState<string | null>(null);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordingChunksRef = useRef<Blob[]>([]);

  // Keep the final Blob in a ref.
  // This avoids depending on asynchronous React state updates.
  const recordedBlobRef = useRef<Blob | null>(null);

  // Interview and speech recognition states.
  const [isInterviewStarted, setIsInterviewStarted] = useState(false);
  const [speechStatus, setSpeechStatus] = useState("Not started");
  const [speechError, setSpeechError] = useState("");

  const recognitionRef = useRef<any>(null);
  const recognitionShouldRunRef = useRef(false);
  const finalTranscriptRef = useRef("");

  const cleanupTimerRef = useRef<number | null>(null);

  // Keep refs updated.
  useEffect(() => {
    currentIndexRef.current = currentIndex;
  }, [currentIndex]);

  useEffect(() => {
    answersRef.current = answers;
  }, [answers]);

  useEffect(() => {
    spokenTranscriptsRef.current = spokenTranscripts;
  }, [spokenTranscripts]);

  // Check whether a question is locked.
  const isQuestionLocked = (index: number) => {
    return (
      lockedQuestionsRef.current.has(index) ||
      (questionRemainingTimesRef.current[index] ?? 0) <= 0
    );
  };

  // Find the next available, unlocked question.
  const findNextAvailableQuestion = (fromIndex: number) => {
    for (let index = fromIndex + 1; index < totalQuestions; index++) {
      if (!isQuestionLocked(index)) {
        return index;
      }
    }

    for (let index = 0; index <= fromIndex; index++) {
      if (!isQuestionLocked(index)) {
        return index;
      }
    }

    return -1;
  };

  // Find the previous available, unlocked question.
  const findPreviousAvailableQuestion = (fromIndex: number) => {
    for (let index = fromIndex - 1; index >= 0; index--) {
      if (!isQuestionLocked(index)) {
        return index;
      }
    }

    return -1;
  };

  // Initialize question and overall timers.
  useEffect(() => {
    if (!questions.length) return;

    const times = [...questionTimeLimits];

    questionRemainingTimesRef.current = times;
    overallRemainingTimeRef.current = totalInterviewSeconds;

    lockedQuestionsRef.current = new Set();

    setQuestionRemainingTimes(times);
    setOverallRemainingTime(totalInterviewSeconds);
    setLockedQuestions([]);

    setTimerWarning(false);
    setTimerFinished(false);
    setTimersReady(true);
  }, [questionTimeLimits, totalInterviewSeconds, questions.length]);

  // Create interview session.
  useEffect(() => {
    if (!interview || !interview.questions?.length) return;
    if (sessionCreationStarted.current) return;

    sessionCreationStarted.current = true;

    const startSession = async () => {
      try {
        const session = await createInterviewSession({
          interview_type: interview.question_type,
          difficulty: interview.difficulty,
          questions: interview.questions,
        });

        setSessionId(session.id);
        console.log("Interview session created:", session.id);
      } catch (error: any) {
        console.error("Session creation failed:", error);

        setSessionError(
          error.response?.data?.detail ||
            error.message ||
            "Failed to create interview session."
        );
      }
    };

    startSession();
  }, [interview]);

  // Start automatic recording using the already granted stream.
  const startRecordingWithStream = (stream: MediaStream) => {
    if (!window.MediaRecorder) {
      setDeviceError("Recording is not supported in this browser.");
      return;
    }

    if (
      mediaRecorderRef.current &&
      mediaRecorderRef.current.state !== "inactive"
    ) {
      return;
    }

    try {
      const mimeTypes = [
        "video/webm;codecs=vp9,opus",
        "video/webm;codecs=vp8,opus",
        "video/webm",
      ];

      const supportedType = mimeTypes.find((type) =>
        MediaRecorder.isTypeSupported(type)
      );

      const recorder = new MediaRecorder(
        stream,
        supportedType ? { mimeType: supportedType } : undefined
      );

      recordingChunksRef.current = [];

      recordedBlobRef.current = null;

      setRecordingSeconds(0);
      setRecordedBlob(null);
      setDeviceError("");

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          recordingChunksRef.current.push(event.data);
          console.log("Recording chunk received:", event.data.size);
        }
      };

      recorder.onstop = () => {
        const chunks = recordingChunksRef.current;

        if (chunks.length === 0) {
          console.error("Recording failed: No data chunks received.");

          recordedBlobRef.current = null;
          setRecordedBlob(null);

          setDeviceError(
            "Recording did not capture any data. Please check your camera and microphone."
          );

          setIsRecording(false);
          setIsPaused(false);
          return;
        }

        const blob = new Blob(chunks, {
          type: recorder.mimeType || "video/webm",
        });

        if (blob.size === 0) {
          recordedBlobRef.current = null;
          setRecordedBlob(null);

          setDeviceError("Recording is empty. Please try again.");

          setIsRecording(false);
          setIsPaused(false);
          return;
        }

        // Save synchronously in ref before updating React state.
        recordedBlobRef.current = blob;

        setRecordedBlob(blob);

        setRecordingUrl((previousUrl) => {
          if (previousUrl) {
            URL.revokeObjectURL(previousUrl);
          }

          return URL.createObjectURL(blob);
        });

        setIsRecording(false);
        setIsPaused(false);

        console.log("Recording completed:", blob.size, "bytes");
      };

      recorder.onerror = (event) => {
        console.error("MediaRecorder error:", event);

        setDeviceError("An error occurred during recording.");

        setIsRecording(false);
        setIsPaused(false);
      };

      mediaRecorderRef.current = recorder;

      recorder.start(1000);

      setIsRecording(true);
      setIsPaused(false);

      console.log("Recording started:", recorder.mimeType);
    } catch (error: any) {
      console.error("Recording start error:", error);

      setDeviceError(error.message || "Unable to start recording.");
    }
  };

  // Get the stream created on the Interview Setup page.
  useEffect(() => {
    if (!interview || !interview.questions?.length) return;

    const stream = getInterviewMediaStream();

    if (!stream || !stream.active) {
      setDeviceError(
        "Camera and microphone session not found. Please start the interview again."
      );

      navigate("/candidate/interview", { replace: true });
      return;
    }

    mediaStreamRef.current = stream;
    setMediaStream(stream);

    const videoTrack = stream.getVideoTracks()[0];
    const audioTrack = stream.getAudioTracks()[0];

    const cameraOn =
      !!videoTrack &&
      videoTrack.enabled &&
      videoTrack.readyState === "live";

    const micOn =
      !!audioTrack &&
      audioTrack.enabled &&
      audioTrack.readyState === "live";

    setCameraEnabled(cameraOn);
    setMicEnabled(micOn);

    if (!cameraOn || !micOn) {
      setDeviceError(
        "Camera and microphone must both be available to start the interview."
      );
    }

    setIsInterviewStarted(true);

    startRecordingWithStream(stream);
  }, [interview, navigate]);

  // Attach the existing camera stream to the video preview.
  useEffect(() => {
    const video = videoRef.current;

    if (!video) return;

    if (mediaStream) {
      video.srcObject = mediaStream;

      void video.play().catch((error) => {
        console.error("Video playback error:", error);
      });
    } else {
      video.srcObject = null;
    }
  }, [mediaStream]);

  // Cleanup media resources when leaving the room.
  useEffect(() => {
    if (cleanupTimerRef.current !== null) {
      window.clearTimeout(cleanupTimerRef.current);
      cleanupTimerRef.current = null;
    }

    return () => {
      cleanupTimerRef.current = window.setTimeout(() => {
        recognitionShouldRunRef.current = false;

        try {
          recognitionRef.current?.stop();
        } catch {
          // Recognition may already be stopped.
        }

        if (autoAdvanceTimeoutRef.current !== null) {
          window.clearTimeout(autoAdvanceTimeoutRef.current);
        }

        const recorder = mediaRecorderRef.current;

        if (
          recorder &&
          (recorder.state === "recording" ||
            recorder.state === "paused")
        ) {
          recorder.stop();
        }

        mediaStreamRef.current?.getTracks().forEach((track) => {
          track.stop();
        });

        mediaStreamRef.current = null;
        mediaRecorderRef.current = null;

        clearInterviewMediaStream();

        console.log("Interview media resources cleaned up.");
      }, 100);
    };
  }, []);

  // Revoke old recording preview URL.
  useEffect(() => {
    return () => {
      if (recordingUrl) {
        URL.revokeObjectURL(recordingUrl);
      }
    };
  }, [recordingUrl]);

  // Camera toggle.
  const handleToggleCamera = () => {
    const stream = mediaStreamRef.current;

    if (!stream) return;

    const nextState = !cameraEnabled;

    stream.getVideoTracks().forEach((track) => {
      track.enabled = nextState;
    });

    setCameraEnabled(nextState);
  };

  // Microphone toggle.
  const handleToggleMic = () => {
    const stream = mediaStreamRef.current;

    if (!stream) return;

    const nextState = !micEnabled;

    stream.getAudioTracks().forEach((track) => {
      track.enabled = nextState;
    });

    setMicEnabled(nextState);

    if (!nextState) {
      recognitionShouldRunRef.current = false;

      setInterimTranscript("");

      try {
        recognitionRef.current?.stop();
      } catch {
        // Recognition may already be stopped.
      }

      setSpeechStatus("Microphone muted");
    }
  };

  // Recording duration timer.
  useEffect(() => {
    if (!isRecording || isPaused) return;

    const timer = window.setInterval(() => {
      setRecordingSeconds((previous) => previous + 1);
    }, 1000);

    return () => window.clearInterval(timer);
  }, [isRecording, isPaused]);

  // Speech-to-text: captions only.
  // Recognized speech is NEVER written into the answer textarea.
  useEffect(() => {
    if (
      !isInterviewStarted ||
      !micEnabled ||
      !mediaStream ||
      isQuestionLocked(currentIndex)
    ) {
      recognitionShouldRunRef.current = false;

      setInterimTranscript("");

      setSpeechStatus(micEnabled ? "Not started" : "Microphone muted");

      return;
    }

    const SpeechRecognition =
      (window as any).SpeechRecognition ||
      (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setSpeechStatus("Not supported");

      setSpeechError(
        "Speech recognition is not supported in this browser. Please use Google Chrome."
      );

      return;
    }

    const questionIndex = currentIndex;

    // Restore the saved transcript for this question.
    finalTranscriptRef.current =
      spokenTranscriptsRef.current[questionIndex] || "";

    setInterimTranscript("");

    const recognition = new SpeechRecognition();

    recognitionRef.current = recognition;
    recognitionShouldRunRef.current = true;

    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    let restartTimer: number | undefined;

    recognition.onstart = () => {
      setSpeechStatus("Listening");
      setSpeechError("");
    };

    recognition.onresult = (event: any) => {
      if (
        currentIndexRef.current !== questionIndex ||
        isQuestionLocked(questionIndex) ||
        finishStartedRef.current
      ) {
        return;
      }

      let interim = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        const transcript = result[0].transcript.trim();

        if (result.isFinal && transcript) {
          finalTranscriptRef.current = [
            finalTranscriptRef.current,
            transcript,
          ]
            .filter(Boolean)
            .join(" ")
            .trim();
        } else if (transcript) {
          interim += `${transcript} `;
        }
      }

      // Save finalized spoken words separately.
      const updatedTranscripts = {
        ...spokenTranscriptsRef.current,
        [questionIndex]: finalTranscriptRef.current,
      };

      spokenTranscriptsRef.current = updatedTranscripts;

      setSpokenTranscripts(updatedTranscripts);

      // Interim words are displayed only in the video captions.
      setInterimTranscript(interim.trim());
    };

    recognition.onerror = (event: any) => {
      console.error("Speech recognition error:", event.error);

      if (event.error === "not-allowed") {
        setSpeechError(
          "Microphone permission is required for speech recognition."
        );

        setSpeechStatus("Permission denied");

        recognitionShouldRunRef.current = false;
      } else if (event.error === "no-speech") {
        setSpeechStatus("Waiting for speech...");
      } else if (event.error !== "aborted") {
        setSpeechError(`Speech recognition error: ${event.error}`);
      }
    };

    recognition.onend = () => {
      if (
        recognitionShouldRunRef.current &&
        currentIndexRef.current === questionIndex &&
        !finishStartedRef.current &&
        !isQuestionLocked(questionIndex)
      ) {
        restartTimer = window.setTimeout(() => {
          try {
            recognition.start();
          } catch (error) {
            console.log("Recognition restart:", error);
          }
        }, 300);
      } else {
        setInterimTranscript("");
        setSpeechStatus("Stopped");
      }
    };

    try {
      recognition.start();
    } catch (error) {
      console.error("Speech recognition start error:", error);

      setSpeechError("Unable to start speech recognition.");
    }

    return () => {
      recognitionShouldRunRef.current = false;

      if (restartTimer) {
        window.clearTimeout(restartTimer);
      }

      // Prevent the old recognition instance from restarting.
      recognition.onend = null;

      try {
        recognition.stop();
      } catch {
        // Recognition may already be stopped.
      }

      if (recognitionRef.current === recognition) {
        recognitionRef.current = null;
      }

      setInterimTranscript("");
    };
  }, [isInterviewStarted, currentIndex, micEnabled, mediaStream]);

  // Stop recording and return the final Blob.
  const stopRecordingAndWait = async (): Promise<Blob | null> => {
    const recorder = mediaRecorderRef.current;

    // If recording was already stopped, reuse the saved Blob.
    if (!recorder || recorder.state === "inactive") {
      return recordedBlobRef.current;
    }

    return new Promise<Blob | null>((resolve, reject) => {
      const handleStop = () => {
        const finalBlob = recordedBlobRef.current;

        if (!finalBlob || finalBlob.size === 0) {
          reject(
            new Error(
              "Recording could not be prepared. Please check your camera and microphone."
            )
          );

          return;
        }

        resolve(finalBlob);
      };

      recorder.addEventListener("stop", handleStop, { once: true });

      try {
        recorder.stop();
      } catch (error) {
        recorder.removeEventListener("stop", handleStop);

        reject(
          new Error("Unable to stop the interview recording.")
        );
      }
    });
  };

  // Update a question's manually typed answer.
  const handleAnswerChange = (value: string) => {
    if (isQuestionLocked(currentIndex) || timerFinished || isSaving) {
      return;
    }

    const updated = {
      ...answersRef.current,
      [currentIndex]: value,
    };

    answersRef.current = updated;
    setAnswers(updated);
  };

  // Previous available question.
  const handlePrevious = () => {
    if (timerFinished || isSaving || !timersReady) return;

    const previousIndex = findPreviousAvailableQuestion(currentIndex);

    if (previousIndex !== -1) {
      setCurrentIndex(previousIndex);
    }
  };

  // Next available question.
  const handleNext = () => {
    if (timerFinished || isSaving || !timersReady) return;

    const nextIndex = findNextAvailableQuestion(currentIndex);

    if (nextIndex !== -1 && nextIndex !== currentIndex) {
      setCurrentIndex(nextIndex);
    }
  };

  // Finish and save the interview.
  const handleFinish = async () => {
    if (finishStartedRef.current || isSaving) return;

    if (!sessionId) {
      setSessionError("Interview session is not ready. Please try again.");
      return;
    }

    finishStartedRef.current = true;

    setIsSaving(true);
    setIsUploadingRecording(false);

    setTimerFinished(true);
    setTimerWarning(false);

    setSessionError("");

    recognitionShouldRunRef.current = false;

    setInterimTranscript("");

    if (autoAdvanceTimeoutRef.current !== null) {
      window.clearTimeout(autoAdvanceTimeoutRef.current);
      autoAdvanceTimeoutRef.current = null;
    }

    try {
      // Stop speech recognition.
      try {
        recognitionRef.current?.stop();
      } catch {
        // Recognition may already be stopped.
      }

      // Stop recording and wait for final Blob.
      const finalRecordingBlob = await stopRecordingAndWait();

      if (!finalRecordingBlob || finalRecordingBlob.size === 0) {
        throw new Error(
          "Interview recording is not available. Please check your camera and microphone before finishing."
        );
      }

      // Upload recording first.
      // Answers are not marked completed until upload succeeds.
      setIsUploadingRecording(true);

      console.log(
        "Uploading interview recording:",
        finalRecordingBlob.size,
        "bytes"
      );

      const uploadResponse = await uploadInterviewRecording(
        sessionId,
        finalRecordingBlob
      );

      console.log(
        "Recording uploaded successfully:",
        uploadResponse
      );

      setIsUploadingRecording(false);

      // Read the latest answers and transcripts.
const latestAnswers = answersRef.current;
const latestSpokenTranscripts = spokenTranscriptsRef.current;

const evaluationAnswers: Record<number, string> = {};

// Save typed answers and spoken transcripts separately.
const formattedAnswers = questions.map((question, index) => {
  const typedAnswer = (latestAnswers[index] || "").trim();

  const spokenAnswer = (
    latestSpokenTranscripts[index] || ""
  ).trim();

  // Typed answer has priority for AI evaluation.
  const finalAnswer = typedAnswer || spokenAnswer;

  evaluationAnswers[index] = finalAnswer;

  return {
    question_number: question.question_number,
    answer: finalAnswer,
    typed_answer: typedAnswer,
    spoken_transcript: spokenAnswer,
  };
});
      // Mark session completed only after recording upload succeeds.
      await updateInterviewSession(sessionId, {
        answers: formattedAnswers,
        status: "completed",
      });

      console.log("Interview answers saved successfully.");

      setShowFinishConfirmation(false);

      // Navigate to result page.
      navigate(`/candidate/interview/result?sessionId=${sessionId}`, {
        state: {
          interview,
          answers: evaluationAnswers,
          typedAnswers: latestAnswers,
          spokenTranscripts: latestSpokenTranscripts,
          sessionId,
        },
      });
    } catch (error: any) {
      console.error("Failed to finish interview:", error);

      // Keep the Blob in memory so the user can retry uploading.
      setIsUploadingRecording(false);

      finishStartedRef.current = false;

      setTimerFinished(false);

      setSessionError(
        error.response?.data?.detail ||
          error.message ||
          "Failed to save interview. Please try again."
      );
    } finally {
      setIsSaving(false);
    }
  };

  // Keep the latest finish handler available to timer callbacks.
  useEffect(() => {
    timerFinishRef.current = () => {
      void handleFinish();
    };
  });

  // Overall interview countdown.
  useEffect(() => {
    if (
      !isInterviewStarted ||
      !timersReady ||
      !sessionId ||
      timerFinished ||
      finishStartedRef.current ||
      overallRemainingTime <= 0
    ) {
      return;
    }

    const interval = window.setInterval(() => {
      const remaining = overallRemainingTimeRef.current;

      if (remaining <= 1) {
        overallRemainingTimeRef.current = 0;

        setOverallRemainingTime(0);
        setTimerWarning(true);

        window.clearInterval(interval);

        if (!autoSubmitAttemptedRef.current) {
          autoSubmitAttemptedRef.current = true;
          timerFinishRef.current?.();
        }

        return;
      }

      const nextTime = remaining - 1;

      overallRemainingTimeRef.current = nextTime;

      setOverallRemainingTime(nextTime);

      if (nextTime <= 10) {
        setTimerWarning(true);
      }
    }, 1000);

    return () => window.clearInterval(interval);
  }, [
    isInterviewStarted,
    timersReady,
    sessionId,
    timerFinished,
    overallRemainingTime <= 0,
  ]);

  // Current question countdown.
  // Only the currently visible question loses time.
  useEffect(() => {
    if (
      !isInterviewStarted ||
      !timersReady ||
      !sessionId ||
      timerFinished ||
      finishStartedRef.current ||
      isQuestionLocked(currentIndex)
    ) {
      return;
    }

    const questionIndex = currentIndex;

    const interval = window.setInterval(() => {
      if (finishStartedRef.current) {
        window.clearInterval(interval);
        return;
      }

      const remaining =
        questionRemainingTimesRef.current[questionIndex] ?? 0;

      if (remaining <= 1) {
        window.clearInterval(interval);

        const updatedTimes = [...questionRemainingTimesRef.current];

        updatedTimes[questionIndex] = 0;

        questionRemainingTimesRef.current = updatedTimes;

        setQuestionRemainingTimes(updatedTimes);

        // Permanently lock the expired question.
        lockedQuestionsRef.current.add(questionIndex);

        setLockedQuestions(Array.from(lockedQuestionsRef.current));

        // Stop speech recognition for the expired question.
        recognitionShouldRunRef.current = false;

        setInterimTranscript("");

        try {
          recognitionRef.current?.stop();
        } catch {
          // Recognition may already be stopped.
        }

        // Move to the next available question.
        autoAdvanceTimeoutRef.current = window.setTimeout(() => {
          autoAdvanceTimeoutRef.current = null;

          if (finishStartedRef.current) return;

          const nextIndex = findNextAvailableQuestion(questionIndex);

          if (nextIndex !== -1) {
            setCurrentIndex(nextIndex);
          } else {
            timerFinishRef.current?.();
          }
        }, 0);

        return;
      }

      const updatedTimes = [...questionRemainingTimesRef.current];

      updatedTimes[questionIndex] = remaining - 1;

      questionRemainingTimesRef.current = updatedTimes;

      setQuestionRemainingTimes(updatedTimes);
    }, 1000);

    return () => window.clearInterval(interval);
  }, [
    currentIndex,
    isInterviewStarted,
    timersReady,
    sessionId,
    timerFinished,
    lockedQuestions,
  ]);

  // Prevent direct access without generated questions.
  if (!interview || !questions.length) {
    return (
      <div className="min-h-screen bg-[#F8FAFC] flex items-center justify-center p-6">
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 max-w-md text-center">
          <BrainCircuit
            size={45}
            className="text-[#0F766E] mx-auto mb-4"
          />

          <h2 className="text-xl font-bold text-[#172554] mb-2">
            No Active Interview
          </h2>

          <p className="text-slate-500 text-sm mb-6">
            Please generate your interview questions before entering the
            interview room.
          </p>

          <button
            onClick={() => navigate("/candidate/interview")}
            className="bg-[#172554] text-white px-6 py-3 rounded-xl font-semibold"
          >
            Go to Interview Setup
          </button>
        </div>
      </div>
    );
  }

  const currentQuestion = questions[currentIndex];

  const currentQuestionTime =
    questionRemainingTimes[currentIndex] ?? 0;

  const currentQuestionLocked = isQuestionLocked(currentIndex);

  const progress = ((currentIndex + 1) / totalQuestions) * 100;

  const answeredCount = questions.filter((_, index) => {
    const typedAnswer = answers[index] || "";
    const spokenAnswer = spokenTranscripts[index] || "";

    return (
      typedAnswer.trim().length > 0 ||
      spokenAnswer.trim().length > 0
    );
  }).length;

  const availableQuestionCount =
    totalQuestions - lockedQuestions.length;

  // Keep captions compact inside the camera preview.
  // The full transcript remains saved separately.
  const currentCaptionText = [
    spokenTranscripts[currentIndex] || "",
    interimTranscript,
  ]
    .filter(Boolean)
    .join(" ")
    .trim();

  const visibleCaptionText =
    currentCaptionText.length > 220
      ? `...${currentCaptionText.slice(-220)}`
      : currentCaptionText;

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      {/* Header */}
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link
            to="/candidate/dashboard"
            className="flex items-center gap-2 text-slate-500 hover:text-[#172554]"
          >
            <ArrowLeft size={19} />
            <span className="text-sm font-medium">Exit Interview</span>
          </Link>

          <div className="flex items-center gap-2">
            <div className="bg-[#172554] p-2 rounded-lg">
              <BrainCircuit size={21} className="text-white" />
            </div>

            <span className="font-bold text-[#172554] text-lg">
              SmartHire <span className="text-[#0F766E]">AI</span>
            </span>
          </div>

          <div className="flex items-center gap-2 text-xs sm:text-sm text-[#0F766E] font-semibold">
            <ShieldCheck size={17} />
            Interview in Progress
          </div>
        </div>
      </header>

      {sessionError && (
        <p className="text-red-500 text-sm text-center mt-3 px-4">
          {sessionError}
        </p>
      )}

      <main className="max-w-5xl mx-auto px-5 py-8">
        {/* Interview Info */}
        <div className="flex flex-wrap justify-between items-center gap-4 mb-7">
          <div>
            <h1 className="text-2xl font-bold text-[#172554]">
              Mock Interview
            </h1>

            <p className="text-sm text-slate-500 mt-1">
              Answer each question carefully and honestly.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="bg-blue-50 text-[#172554] px-3 py-2 rounded-lg text-sm font-semibold capitalize">
              {interview.difficulty} Level
            </span>

            <span className="bg-teal-50 text-[#0F766E] px-3 py-2 rounded-lg text-sm font-semibold capitalize">
              {interview.question_type}
            </span>
          </div>
        </div>

        {/* Dynamic Timers */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
            <div className="flex justify-between items-center mb-2">
              <span className="text-sm font-semibold text-[#172554]">
                Overall Interview Time
              </span>

              <Clock size={19} className="text-[#0F766E]" />
            </div>

            <p
              className={`text-3xl font-bold font-mono ${
                overallRemainingTime <= 60
                  ? "text-red-600"
                  : "text-[#0F766E]"
              }`}
            >
              {formatTime(overallRemainingTime)}
            </p>

            <p className="text-xs text-slate-500 mt-2">
              Total allocated time: {formatTime(totalInterviewSeconds)}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
            <div className="flex justify-between items-center mb-2">
              <span className="text-sm font-semibold text-[#172554]">
                Current Question Time
              </span>

              <Clock size={19} className="text-[#0F766E]" />
            </div>

            <p
              className={`text-3xl font-bold font-mono ${
                currentQuestionTime <= 10
                  ? "text-red-600"
                  : "text-[#0F766E]"
              }`}
            >
              {formatTime(currentQuestionTime)}
            </p>

            <p className="text-xs text-slate-500 mt-2">
              Time limit:{" "}
              {formatTime(questionTimeLimits[currentIndex] ?? 0)}
            </p>
          </div>
        </div>

        {timerWarning && (
          <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3 mb-5 text-sm font-semibold text-center">
            Only 10 seconds left in your overall interview!
          </div>
        )}

        {/* Webcam and Microphone Panel */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 mb-6">
          <div className="flex flex-wrap justify-between items-center gap-3 mb-4">
            <div>
              <h2 className="text-lg font-bold text-[#172554] flex items-center gap-2">
                <Video size={20} className="text-[#0F766E]" />
                Camera & Microphone
              </h2>

              <p className="text-xs text-slate-500 mt-1">
                Your camera and microphone are connected for this interview.
              </p>
            </div>

            {mediaStream && (
              <span className="bg-green-50 text-green-700 px-3 py-1.5 rounded-lg text-xs font-semibold">
                Devices Connected
              </span>
            )}
          </div>

          {/* Live Video Preview */}
          <div className="relative w-full max-w-xl mx-auto aspect-video bg-slate-900 rounded-xl overflow-hidden flex items-center justify-center">
            {mediaStream ? (
              <>
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${
                    cameraEnabled ? "" : "invisible"
                  }`}
                />

                {!cameraEnabled && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center text-white">
                    <CameraOff size={42} className="mb-3 text-slate-400" />

                    <p className="text-sm font-medium">
                      Camera is turned off
                    </p>
                  </div>
                )}

                {/* Live Speech Captions Overlay */}
                {cameraEnabled && (
                  <div className="absolute bottom-4 left-1/2 -translate-x-1/2 w-[92%] z-10 pointer-events-none">
                    <div className="bg-black/75 backdrop-blur-sm rounded-xl px-4 py-3 text-center shadow-lg">
                      <div className="flex items-center justify-center gap-2 mb-1">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            speechStatus === "Listening"
                              ? "bg-red-500 animate-pulse"
                              : "bg-slate-400"
                          }`}
                        />

                        <span className="text-[10px] tracking-widest font-bold text-white/70">
                          {speechStatus === "Listening"
                            ? "LIVE CAPTIONS"
                            : speechStatus.toUpperCase()}
                        </span>
                      </div>

                      <p className="text-white text-sm md:text-base font-medium leading-relaxed break-words">
                        {visibleCaptionText ||
                          (speechStatus === "Listening"
                            ? "Speak to see your captions here..."
                            : "Your speech captions will appear here.")}
                      </p>
                    </div>
                  </div>
                )}
              </>
            ) : (
              <div className="text-center text-white p-5">
                <Camera size={45} className="mx-auto mb-3 text-slate-400" />

                <p className="font-semibold">Camera Preview</p>

                <p className="text-xs text-slate-400 mt-2">
                  Camera stream is not available.
                </p>
              </div>
            )}
          </div>

          {/* Device Controls */}
          <div className="flex flex-wrap justify-center items-center gap-3 mt-5">
            <button
              onClick={handleToggleCamera}
              disabled={!mediaStream || isSaving}
              className={`flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold disabled:opacity-50 ${
                cameraEnabled
                  ? "bg-teal-50 text-[#0F766E] border border-teal-200"
                  : "bg-red-50 text-red-600 border border-red-200"
              }`}
            >
              {cameraEnabled ? (
                <Camera size={18} />
              ) : (
                <CameraOff size={18} />
              )}

              {cameraEnabled ? "Turn Camera Off" : "Turn Camera On"}
            </button>

            <button
              onClick={handleToggleMic}
              disabled={!mediaStream || isSaving}
              className={`flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold disabled:opacity-50 ${
                micEnabled
                  ? "bg-teal-50 text-[#0F766E] border border-teal-200"
                  : "bg-red-50 text-red-600 border border-red-200"
              }`}
            >
              {micEnabled ? (
                <Mic size={18} />
              ) : (
                <MicOff size={18} />
              )}

              {micEnabled ? "Mute Microphone" : "Unmute Microphone"}
            </button>
          </div>

          {/* Device Status */}
          {mediaStream && (
            <div className="flex justify-center flex-wrap gap-5 mt-4 text-xs">
              <span className="flex items-center gap-2 text-slate-600">
                <span
                  className={`w-2 h-2 rounded-full ${
                    cameraEnabled ? "bg-green-500" : "bg-red-500"
                  }`}
                />

                Camera {cameraEnabled ? "On" : "Off"}
              </span>

              <span className="flex items-center gap-2 text-slate-600">
                <span
                  className={`w-2 h-2 rounded-full ${
                    micEnabled ? "bg-green-500" : "bg-red-500"
                  }`}
                />

                Microphone {micEnabled ? "On" : "Muted"}
              </span>
            </div>
          )}

          {/* Speech Recognition Status */}
          <div className="mt-4 text-center">
            <p className="text-xs text-slate-500">
              Speech Recognition:{" "}
              <span
                className={`font-semibold ${
                  speechStatus === "Listening"
                    ? "text-green-600"
                    : "text-slate-600"
                }`}
              >
                {speechStatus}
              </span>
            </p>

            {speechError && (
              <p className="text-xs text-red-500 mt-2">
                {speechError}
              </p>
            )}
          </div>

          {/* Recording Status */}
          <div className="border-t border-slate-100 mt-5 pt-5">
            <div className="flex flex-wrap justify-between items-center gap-3">
              <h3 className="font-bold text-[#172554] text-sm">
                Interview Recording
              </h3>

              <div className="flex items-center gap-2">
                {isRecording && (
                  <>
                    <span className="w-2 h-2 bg-red-500 rounded-full animate-pulse" />

                    <span className="text-red-600 text-sm font-semibold">
                      Recording
                    </span>
                  </>
                )}

                {!isRecording && recordedBlob && (
                  <span className="text-green-600 text-sm font-semibold">
                    Recording ready
                  </span>
                )}

                {isUploadingRecording && (
                  <span className="text-blue-600 text-sm font-semibold flex items-center gap-2">
                    <Loader2 size={15} className="animate-spin" />
                    Uploading
                  </span>
                )}

                <span className="font-mono text-sm font-bold text-[#172554]">
                  {formatTime(recordingSeconds)}
                </span>
              </div>
            </div>

            {isRecording && (
              <p className="text-xs text-slate-500 mt-3">
                Your interview video and audio are being recorded automatically.
              </p>
            )}

            {recordingUrl && (
              <div className="mt-4">
                <p className="text-sm font-semibold text-[#172554] mb-2">
                  Recording Preview
                </p>

                <video
                  src={recordingUrl}
                  controls
                  className="w-full max-w-xl mx-auto rounded-xl bg-black"
                />
              </div>
            )}

            <p className="text-xs text-slate-400 mt-3">
              Your recording will be uploaded securely when you finish the
              interview.
            </p>
          </div>

          {deviceError && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-xl p-3">
              <p className="text-sm text-red-600 text-center">
                {deviceError}
              </p>
            </div>
          )}

          <p className="text-xs text-slate-400 text-center mt-4">
            Camera, microphone and recording start automatically after you
            enter this room.
          </p>
        </div>

        {/* Progress Card */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 mb-6">
          <div className="flex justify-between items-center mb-3">
            <span className="text-sm font-semibold text-[#172554]">
              Interview Progress
            </span>

            <span className="text-sm font-bold text-[#0F766E]">
              {currentIndex + 1} / {totalQuestions}
            </span>
          </div>

          <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-[#0F766E] rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>

          <div className="flex justify-between mt-3 text-xs text-slate-500">
            <span>{answeredCount} Answered</span>

            <span>
              {availableQuestionCount} Questions Available
            </span>
          </div>
        </div>

        {/* Question Card */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 md:p-9">
          <div className="flex flex-wrap justify-between items-center gap-3 mb-7">
            <span className="bg-blue-50 text-[#172554] px-4 py-2 rounded-lg text-sm font-bold">
              Question {currentQuestion.question_number}
            </span>

            <div className="flex items-center gap-2">
              <span className="bg-teal-50 text-[#0F766E] px-3 py-2 rounded-lg text-xs font-semibold">
                {currentQuestion.category}
              </span>

              <span className="bg-slate-100 text-slate-600 px-3 py-2 rounded-lg text-xs font-semibold capitalize">
                {currentQuestion.difficulty || interview.difficulty}
              </span>
            </div>
          </div>

          <div className="mb-9">
            <h2 className="text-xl md:text-2xl font-bold text-[#172554] leading-relaxed">
              {currentQuestion.question}
            </h2>

            {currentQuestionTime <= 10 &&
              currentQuestionTime > 0 && (
                <p className="text-red-600 text-sm font-semibold mt-4">
                  Your question time is almost over!
                </p>
              )}

            {currentQuestionLocked && (
              <div className="flex items-center gap-2 text-red-600 text-sm font-semibold mt-4">
                <Lock size={16} />

                Time is over. This question is locked.
              </div>
            )}
          </div>

          {/* Manual Answer Input */}
          <div>
            <div className="flex flex-wrap justify-between items-center gap-2 mb-3">
              <label
                htmlFor="interview-answer"
                className="font-semibold text-[#172554]"
              >
                Your Answer
              </label>

              <span className="text-xs font-medium text-slate-500">
                Manual typing only
              </span>
            </div>

            <textarea
              id="interview-answer"
              value={answers[currentIndex] || ""}
              onChange={(event) =>
                handleAnswerChange(event.target.value)
              }
              disabled={
                timerFinished ||
                isSaving ||
                currentQuestionLocked ||
                !timersReady
              }
              placeholder={
                currentQuestionLocked
                  ? "This question's time has expired. Your saved answer cannot be edited."
                  : "Type your answer here manually..."
              }
              rows={8}
              className="w-full border border-slate-200 rounded-xl p-5 text-sm text-slate-700 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#0F766E] focus:border-transparent resize-y disabled:bg-slate-50"
            />

            <p className="text-xs text-slate-400 mt-2">
              Your typed answer is saved separately from your spoken
              transcript. Spoken captions appear inside the camera preview.
            </p>

            {spokenTranscripts[currentIndex] && (
              <div className="mt-4 rounded-xl border border-teal-100 bg-teal-50/60 p-4">
                <p className="text-xs font-bold text-[#0F766E] mb-2">
                  SPOKEN TRANSCRIPT
                </p>

                <p className="text-sm text-slate-700 leading-relaxed">
                  {spokenTranscripts[currentIndex]}
                </p>
              </div>
            )}
          </div>

          {/* Navigation */}
          <div className="border-t border-slate-100 mt-8 pt-6 flex flex-wrap justify-between items-center gap-4">
            <button
              onClick={handlePrevious}
              disabled={
                findPreviousAvailableQuestion(currentIndex) === -1 ||
                timerFinished ||
                isSaving ||
                !timersReady
              }
              className="flex items-center gap-2 border border-slate-200 text-slate-600 px-5 py-3 rounded-xl font-semibold text-sm hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <ArrowLeft size={17} />
              Previous
            </button>

            <button
              onClick={handleNext}
              disabled={
                findNextAvailableQuestion(currentIndex) === currentIndex ||
                timerFinished ||
                isSaving ||
                !timersReady
              }
              className="flex items-center gap-2 bg-[#172554] hover:bg-[#1E3A8A] text-white px-6 py-3 rounded-xl font-semibold text-sm transition disabled:opacity-50"
            >
              Next Question
              <ArrowRight size={17} />
            </button>

            <button
              onClick={() => setShowFinishConfirmation(true)}
              disabled={timerFinished || isSaving || !sessionId}
              className="flex items-center gap-2 bg-[#0F766E] hover:bg-teal-800 text-white px-6 py-3 rounded-xl font-semibold text-sm transition disabled:opacity-50"
            >
              <Flag size={17} />
              Finish Interview
            </button>
          </div>
        </div>

        {/* Question Navigator */}
        <div className="bg-white border border-slate-200 rounded-2xl p-5 mt-6">
          <h3 className="font-bold text-[#172554] mb-4 text-sm">
            Question Navigator
          </h3>

          <div className="flex flex-wrap gap-3">
            {questions.map((question, index) => {
              const isLocked = isQuestionLocked(index);

              const hasAnswer =
                !!answers[index]?.trim() ||
                !!spokenTranscripts[index]?.trim();

              return (
                <button
                  key={question.question_number}
                  onClick={() => {
                    if (
                      !isLocked &&
                      !timerFinished &&
                      !isSaving
                    ) {
                      setCurrentIndex(index);
                    }
                  }}
                  disabled={
                    isLocked ||
                    timerFinished ||
                    isSaving ||
                    !timersReady
                  }
                  title={
                    isLocked
                      ? "This question's time has expired"
                      : `Go to question ${index + 1}`
                  }
                  className={`w-10 h-10 rounded-lg text-sm font-bold transition relative disabled:cursor-not-allowed ${
                    isLocked
                      ? "bg-red-100 text-red-500 opacity-70"
                      : currentIndex === index
                        ? "bg-[#172554] text-white"
                        : hasAnswer
                          ? "bg-teal-100 text-[#0F766E]"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {isLocked ? (
                    <Lock size={15} className="mx-auto" />
                  ) : (
                    index + 1
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap gap-4 mt-4 text-xs text-slate-500">
            <span className="flex items-center gap-2">
              <span className="w-3 h-3 rounded bg-[#172554]" />
              Current
            </span>

            <span className="flex items-center gap-2">
              <span className="w-3 h-3 rounded bg-teal-100" />
              Answered
            </span>

            <span className="flex items-center gap-2">
              <span className="w-3 h-3 rounded bg-red-100" />
              Locked
            </span>
          </div>

          <p className="text-xs text-slate-400 mt-4">
            You can revisit any unlocked question. Its remaining time will
            be preserved when you navigate away. Expired questions cannot
            be reopened.
          </p>
        </div>
      </main>

      {/* Finish Confirmation */}
      {showFinishConfirmation && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-5 z-50">
          <div className="bg-white rounded-2xl p-7 max-w-md w-full shadow-xl">
            <div className="bg-teal-50 w-12 h-12 rounded-xl flex items-center justify-center mb-5">
              <CheckCircle2 size={26} className="text-[#0F766E]" />
            </div>

            <h2 className="text-xl font-bold text-[#172554] mb-2">
              Finish Your Interview?
            </h2>

            <p className="text-sm text-slate-500 mb-5">
              You have answered {answeredCount} out of {totalQuestions}{" "}
              questions. Unanswered questions will remain blank.
            </p>

            <p className="text-xs text-slate-500 mb-4">
              Your recording will be stopped and uploaded before your
              answers are saved.
            </p>

            {recordedBlob && (
              <p className="text-xs text-green-600 mb-3">
                Recording ready:{" "}
                {(recordedBlob.size / (1024 * 1024)).toFixed(2)} MB
              </p>
            )}

            {sessionError && (
              <p className="text-red-500 text-sm mt-2 mb-3 text-center">
                {sessionError}
              </p>
            )}

            <div className="flex gap-3">
              <button
                onClick={() => setShowFinishConfirmation(false)}
                disabled={isSaving}
                className="flex-1 border border-slate-200 text-slate-600 py-3 rounded-xl font-semibold text-sm disabled:opacity-50"
              >
                Continue
              </button>

              <button
                onClick={handleFinish}
                disabled={isSaving || !sessionId}
                className="flex-1 bg-[#0F766E] text-white py-3 rounded-xl font-semibold text-sm disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {isSaving ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />

                    {isUploadingRecording
                      ? "Uploading..."
                      : "Saving..."}
                  </>
                ) : (
                  recordedBlob
                    ? "Retry / Finish"
                    : "Finish"
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default InterviewRoom;
