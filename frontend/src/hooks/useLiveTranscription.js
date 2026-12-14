import { useCallback, useEffect, useRef, useState } from "react";

export function useLiveTranscription({ onTranscriptUpdate } = {}) {
  const recognitionRef = useRef(null);
  const [speechState, setSpeechState] = useState("idle"); // idle | listening | paused | error
  const [speechError, setSpeechError] = useState("");
  const speechSupported =
    typeof window !== "undefined" &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  const stopSpeechRecognition = useCallback(() => {
    const rec = recognitionRef.current;
    if (rec) {
      try {
        rec.onresult = null;
        rec.onerror = null;
        rec.onend = null;
        rec.stop();
      } catch {
        // Ignore already-stopped recognition instances.
      }
      recognitionRef.current = null;
    }
    setSpeechState("idle");
  }, []);

  const startSpeechRecognition = useCallback(() => {
    if (!speechSupported) {
      setSpeechError("Browser speech recognition is unsupported in this browser. Type your answer or record audio for Whisper.");
      setSpeechState("error");
      return;
    }
    stopSpeechRecognition();
    setSpeechError("");

    const SpeechCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechCtor();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    recognition.onresult = (event) => {
      let finalChunk = "";
      let interimChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        const transcript = res[0]?.transcript || "";
        if (res.isFinal) finalChunk += `${transcript} `;
        else interimChunk += transcript;
      }
      if (onTranscriptUpdate) {
        onTranscriptUpdate({ finalChunk, interimChunk });
      }
    };

    recognition.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setSpeechError("Microphone permission denied for live speech recognition.");
      } else {
        setSpeechError(`Speech recognition error: ${event.error || "unavailable"}.`);
      }
      setSpeechState("error");
    };

    recognition.onend = () => {
      setSpeechState((prev) => (prev === "listening" ? "idle" : prev));
    };

    try {
      recognition.start();
      recognitionRef.current = recognition;
      setSpeechState("listening");
    } catch (err) {
      setSpeechError(err.message || "Could not start speech recognition.");
      setSpeechState("error");
    }
  }, [onTranscriptUpdate, speechSupported, stopSpeechRecognition]);

  const pauseSpeechRecognition = useCallback(() => {
    const rec = recognitionRef.current;
    if (rec) {
      try {
        rec.stop();
      } catch {
        // Ignore stop errors while pausing.
      }
      recognitionRef.current = null;
    }
    setSpeechState("paused");
  }, []);

  useEffect(() => stopSpeechRecognition, [stopSpeechRecognition]);

  return {
    speechSupported,
    speechState,
    speechError,
    startSpeechRecognition,
    pauseSpeechRecognition,
    stopSpeechRecognition,
  };
}
