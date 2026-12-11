import { useEffect, useRef, useState } from "react";

/**
 * Dual-mode interview answer input supporting Text mode and Voice mode
 * with live browser SpeechRecognition, audio waveform visualization,
 * editable transcript review, and consent-aware submission.
 */
export default function AnswerInputPanel({
  question,
  questionNumber,
  totalQuestions,
  answerText,
  onChangeAnswerText,
  answerAiConsent,
  onChangeAnswerAiConsent,
  isSubmittingAnswer,
  onSubmit,
  existingMediaStream,
}) {
  const [answerMode, setAnswerMode] = useState("text"); // "text" | "voice"
  const [speechState, setSpeechState] = useState("idle"); // "idle" | "listening" | "paused"
  const [interimTranscript, setInterimTranscript] = useState("");
  const [voiceError, setVoiceError] = useState("");
  const [micPermissionState, setMicPermissionState] = useState("unknown"); // "unknown" | "granted" | "denied" | "unsupported"
  const [speechRecognitionConsent, setSpeechRecognitionConsent] = useState(false);
  const [validationError, setValidationError] = useState("");

  const recognitionRef = useRef(null);
  const voiceStreamRef = useRef(null);
  const ownsStreamRef = useRef(false);
  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const waveformRafRef = useRef(null);
  const canvasRef = useRef(null);
  const speechStateRef = useRef("idle");
  const answerTextRef = useRef(answerText);

  useEffect(() => {
    answerTextRef.current = answerText;
  }, [answerText]);

  useEffect(() => {
    speechStateRef.current = speechState;
  }, [speechState]);

  const SpeechRecognitionCtor =
    typeof window !== "undefined"
      ? window.SpeechRecognition || window.webkitSpeechRecognition || null
      : null;

  function stopWaveform() {
    if (waveformRafRef.current) {
      window.cancelAnimationFrame(waveformRafRef.current);
      waveformRafRef.current = null;
    }
    if (audioContextRef.current) {
      try {
        audioContextRef.current.close();
      } catch {
        // Ignore already-closed AudioContext.
      }
      audioContextRef.current = null;
      analyserRef.current = null;
    }
    if (ownsStreamRef.current && voiceStreamRef.current) {
      voiceStreamRef.current.getTracks().forEach((track) => {
        try {
          track.stop();
        } catch {
          // Ignore already-stopped track.
        }
      });
      voiceStreamRef.current = null;
      ownsStreamRef.current = false;
    }
  }

  function stopRecognitionInstance() {
    const rec = recognitionRef.current;
    recognitionRef.current = null;
    if (rec) {
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        rec.stop();
      } catch {
        // Ignore stop errors when recognition already ended.
      }
    }
  }

  useEffect(() => {
    return () => {
      stopRecognitionInstance();
      stopWaveform();
    };
  }, []);

  // Stop active listening when switching questions so audio does not bleed across questions.
  useEffect(() => {
    stopRecognitionInstance();
    stopWaveform();
    setSpeechState("idle");
    setInterimTranscript("");
    setValidationError("");
  }, [question?.id]);

  function startWaveform(stream) {
    if (typeof window === "undefined") return;
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx || !stream) return;
    try {
      const ctx = new AudioCtx();
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      source.connect(analyser);
      audioContextRef.current = ctx;
      analyserRef.current = analyser;

      const bufferLength = analyser.frequencyBinCount;
      const dataArray = new Uint8Array(bufferLength);

      const draw = () => {
        if (!analyserRef.current || !canvasRef.current) return;
        const canvas = canvasRef.current;
        const context = canvas.getContext("2d");
        if (!context) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        context.clearRect(0, 0, canvas.width, canvas.height);
        const barWidth = Math.max(3, Math.floor(canvas.width / bufferLength) - 2);
        for (let i = 0; i < bufferLength; i += 1) {
          const val = dataArray[i] / 255;
          const barHeight = Math.max(4, Math.round(val * canvas.height));
          const x = i * (barWidth + 2);
          const y = Math.floor((canvas.height - barHeight) / 2);
          context.fillStyle = "#4f46e5";
          context.fillRect(x, y, barWidth, barHeight);
        }
        waveformRafRef.current = window.requestAnimationFrame(draw);
      };
      draw();
    } catch {
      // Waveform visualization is optional; speech recognition still runs.
    }
  }

  async function ensureMicrophoneAccess() {
    if (existingMediaStream) {
      const liveAudio = existingMediaStream
        .getAudioTracks?.()
        .find((t) => t.readyState === "live");
      if (liveAudio) {
        setMicPermissionState("granted");
        voiceStreamRef.current = existingMediaStream;
        ownsStreamRef.current = false;
        return existingMediaStream;
      }
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setMicPermissionState("unsupported");
      throw new Error("Microphone access is not supported in this browser.");
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const audioTrack = stream.getAudioTracks?.().find((t) => t.readyState === "live");
      if (!audioTrack) {
        stream.getTracks().forEach((t) => t.stop());
        throw new Error("No active microphone track was found.");
      }
      setMicPermissionState("granted");
      voiceStreamRef.current = stream;
      ownsStreamRef.current = true;
      return stream;
    } catch (err) {
      if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
        setMicPermissionState("denied");
        throw new Error("Microphone permission was denied. Allow microphone access or switch to Text mode.");
      }
      throw new Error(err?.message || "Could not access microphone.");
    }
  }

  async function handleStartSpeaking() {
    setVoiceError("");
    setValidationError("");
    if (!speechRecognitionConsent) {
      setVoiceError("Please confirm browser speech recognition consent before starting live transcription.");
      return;
    }
    if (!SpeechRecognitionCtor) {
      setVoiceError(
        "Live browser speech recognition (Web Speech API) is not supported in this browser. You can still type your answer or use post-interview Whisper transcription on your uploaded recording.",
      );
      return;
    }
    try {
      const stream = await ensureMicrophoneAccess();
      startWaveform(stream);

      const recognition = new SpeechRecognitionCtor();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = "en-US";

      recognition.onresult = (event) => {
        let finalChunk = "";
        let interimChunk = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const result = event.results[i];
          const transcript = result?.[0]?.transcript || "";
          if (result.isFinal) {
            finalChunk += transcript;
          } else {
            interimChunk += transcript;
          }
        }
        if (finalChunk.trim()) {
          const prev = answerTextRef.current;
          const separator = prev && !/\s$/.test(prev) ? " " : "";
          onChangeAnswerText(`${prev}${separator}${finalChunk.trim()}`);
        }
        setInterimTranscript(interimChunk.trim());
      };

      recognition.onerror = (event) => {
        const code = event?.error || "unknown";
        if (code === "not-allowed" || code === "service-not-allowed") {
          setMicPermissionState("denied");
          setVoiceError("Microphone or speech recognition permission was denied.");
        } else if (code !== "aborted") {
          setVoiceError(`Speech recognition error (${code}). You can edit the transcript below or continue typing.`);
        }
        setSpeechState("idle");
        setInterimTranscript("");
        stopWaveform();
      };

      recognition.onend = () => {
        if (speechStateRef.current === "listening") {
          setSpeechState("idle");
          setInterimTranscript("");
          stopWaveform();
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
      setSpeechState("listening");
    } catch (error) {
      setVoiceError(error.message);
      setSpeechState("idle");
      stopWaveform();
    }
  }

  function handlePauseSpeaking() {
    stopRecognitionInstance();
    stopWaveform();
    setInterimTranscript("");
    setSpeechState("paused");
  }

  function handleResumeSpeaking() {
    handleStartSpeaking();
  }

  function handleStopSpeaking() {
    stopRecognitionInstance();
    stopWaveform();
    setInterimTranscript("");
    setSpeechState("idle");
  }

  function handleClearTranscription() {
    if (!answerText.trim()) return;
    if (!window.confirm("Clear your current answer transcription? This cannot be undone.")) {
      return;
    }
    onChangeAnswerText("");
    setInterimTranscript("");
  }

  function handleFormSubmit(event) {
    event.preventDefault();
    if (isSubmittingAnswer) return;
    if (!answerText.trim()) {
      setValidationError("Please enter or speak an answer before submitting.");
      return;
    }
    setValidationError("");
    if (speechState === "listening") {
      handleStopSpeaking();
    }
    onSubmit(event);
  }

  return (
    <form className="answer-form" onSubmit={handleFormSubmit} noValidate>
      <div className="room-question-card">
        <p className="question-count">
          Question {questionNumber ?? question.order} of {totalQuestions ?? 1}
        </p>
        <h4>{question.question_text}</h4>
        <p className="muted">
          Topic: {question.topic} · {question.difficulty}
        </p>
      </div>

      <div className="room-response-card">
        <div className="answer-mode-header">
          <div className="practice-subnav" role="tablist" aria-label="Answer input mode" style={{ marginBottom: 0 }}>
            <button
              type="button"
              role="tab"
              aria-selected={answerMode === "text"}
              className={`practice-subtab${answerMode === "text" ? " active" : ""}`}
              onClick={() => setAnswerMode("text")}
            >
              Text Answer
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={answerMode === "voice"}
              className={`practice-subtab${answerMode === "voice" ? " active" : ""}`}
              onClick={() => setAnswerMode("voice")}
            >
              Voice Answer (Live STT)
            </button>
          </div>
          {answerMode === "voice" && (
            <span className="source-badge">
              Browser Speech Recognition · Live Draft
            </span>
          )}
        </div>

        {answerMode === "voice" && (
          <div className="voice-recorder-box">
            <label className="consent-field">
              <input
                checked={speechRecognitionConsent}
                onChange={(event) => {
                  setSpeechRecognitionConsent(event.target.checked);
                  if (event.target.checked) setVoiceError("");
                }}
                type="checkbox"
              />
              <span>
                I consent to use my browser&apos;s speech recognition service for live draft transcription (some browsers route speech audio to vendor cloud services).
              </span>
            </label>
            <div className="voice-controls-row">
              {speechState === "idle" && (
                <button
                  type="button"
                  className="primary-button"
                  onClick={handleStartSpeaking}
                  disabled={isSubmittingAnswer}
                >
                  Start Speaking
                </button>
              )}
              {speechState === "listening" && (
                <>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={handlePauseSpeaking}
                  >
                    Pause Speaking
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={handleStopSpeaking}
                  >
                    Stop Speaking
                  </button>
                </>
              )}
              {speechState === "paused" && (
                <>
                  <button
                    type="button"
                    className="primary-button"
                    onClick={handleResumeSpeaking}
                  >
                    Resume Speaking
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={handleStopSpeaking}
                  >
                    Stop Speaking
                  </button>
                </>
              )}
              {answerText.trim() && (
                <button
                  type="button"
                  className="text-button danger-button"
                  onClick={handleClearTranscription}
                  disabled={isSubmittingAnswer}
                >
                  Clear Transcription
                </button>
              )}
              <span
                className={`voice-status-pill ${speechState === "listening" ? "listening" : ""}`}
                role="status"
              >
                {speechState === "listening"
                  ? "Listening (Live)"
                  : speechState === "paused"
                    ? "Paused"
                    : "Ready"}
              </span>
            </div>

            <div className="waveform-wrap" aria-label="Audio waveform">
              <canvas
                ref={canvasRef}
                width={320}
                height={40}
                className="waveform-canvas"
              />
              {speechState !== "listening" && (
                <span className="muted" style={{ fontSize: 12 }}>
                  {micPermissionState === "denied"
                    ? "Microphone permission denied"
                    : "Click Start Speaking to capture live speech"}
                </span>
              )}
            </div>

            {interimTranscript && (
              <p className="interim-transcript" aria-live="polite">
                <strong>Live speech:</strong> {interimTranscript}
              </p>
            )}

            {voiceError && (
              <p className="form-message error" role="alert">
                {voiceError}
              </p>
            )}
            <p className="muted" style={{ fontSize: 12, margin: 0 }}>
              Your edited transcript below is used for technical evaluation; uploaded recording audio is processed separately by Whisper for speech pace and pronunciation analysis.
            </p>
          </div>
        )}

        <label>
          {answerMode === "voice" ? "Your answer (editable transcript)" : "Your answer"}
          <textarea
            aria-label="Your answer"
            onChange={(event) => {
              setValidationError("");
              onChangeAnswerText(event.target.value);
            }}
            placeholder={
              answerMode === "voice"
                ? "Speak using Start Speaking above, or review and edit your transcribed answer here before submitting..."
                : "Type your structured answer here. Speak to key architectural tradeoffs, problem breakdown, or relevant project experience..."
            }
            required
            rows={6}
            value={answerText}
          />
        </label>

        {validationError && (
          <p className="form-message error" role="alert">
            {validationError}
          </p>
        )}

        <label className="consent-field">
          <input
            checked={answerAiConsent}
            onChange={(event) => onChangeAnswerAiConsent(event.target.checked)}
            type="checkbox"
          />
          <span>
            Optional: I consent to send this answer and its question, with
            best-effort redaction, to Gemini for practice feedback. Review
            Google&apos;s Gemini API terms before consenting. Do not include
            sensitive, confidential, or personal information; redaction is not
            guaranteed.
          </span>
        </label>
        <p className="muted">
          Leave unchecked for local heuristic feedback; your answer is saved here
          but not sent to Google. Review Google&apos;s{" "}
          <a
            href="https://ai.google.dev/gemini-api/docs/terms"
            rel="noreferrer"
            target="_blank"
          >
            current API terms
          </a>
          .
        </p>

        <button
          className="primary-button"
          disabled={isSubmittingAnswer || !answerText.trim()}
        >
          {isSubmittingAnswer ? "Saving answer..." : "Submit answer"}
        </button>
      </div>
    </form>
  );
}
