import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Interview from "../Interview";
import { candidateApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  candidateApi: {
    getResumes: vi.fn(),
    getInterview: vi.fn(),
    generateInterview: vi.fn(),
    saveAnswer: vi.fn(),
    submitInterview: vi.fn(),
    updateMonitoringConsent: vi.fn(),
    uploadQuestionAudio: vi.fn(),
    analyzeVideoFrame: vi.fn(),
  },
}));

const BASE_SESSION = {
  id: "sess-123",
  job_role: "Backend Engineer",
  category: "Technical",
  difficulty: "Intermediate",
  question_count: 2,
  duration_seconds: 0,
  current_question_index: 0,
  status: "in_progress",
  monitoring_consent: false,
  monitoring_status: "not_started",
  questions: [
    {
      id: "q1",
      question_text: "How do you design a distributed cache?",
      category: "Technical",
      related_skill_or_topic: "Redis",
    },
    {
      id: "q2",
      question_text: "Explain database indexing strategies.",
      category: "Technical",
      related_skill_or_topic: "PostgreSQL",
    },
  ],
  responses: [
    { question_order: 1, question: "How do you design a distributed cache?", answer: "", audio_transcript: null, duration_seconds: 0 },
    { question_order: 2, question: "Explain database indexing strategies.", answer: "", audio_transcript: null, duration_seconds: 0 },
  ],
  speech_metrics: null,
  vision_metrics: null,
};

function renderInterview(initialEntry = "/app/interview?session_id=sess-123") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/app/interview" element={<Interview />} />
        <Route path="/app/report" element={<div data-testid="report-page">Report Page</div>} />
      </Routes>
    </MemoryRouter>
  );
}

describe("Interview Room — Milestone 3 Consent, Audio, Transcript & Webcam Sampling", () => {
  let trackStops;
  let mockRecorderInstance;

  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    sessionStorage.clear();
    trackStops = [];

    candidateApi.getResumes.mockResolvedValue({ data: [] });
    candidateApi.getInterview.mockResolvedValue({ data: structuredClone(BASE_SESSION) });
    candidateApi.saveAnswer.mockImplementation(async (_id, payload) => {
      const updated = structuredClone(BASE_SESSION);
      updated.responses[payload.question_index].answer = payload.answer;
      return { data: updated };
    });
    candidateApi.submitInterview.mockResolvedValue({
      data: { ...structuredClone(BASE_SESSION), status: "completed" },
    });

    const createTrack = (kind) => {
      const stopSpy = vi.fn();
      trackStops.push({ kind, stopSpy });
      return { kind, enabled: true, readyState: "live", stop: stopSpy };
    };

    const mockStream = {
      getTracks: () => [createTrack("video"), createTrack("audio")],
      getVideoTracks: () => [createTrack("video")],
      getAudioTracks: () => [createTrack("audio")],
    };

    Object.defineProperty(global.navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockResolvedValue(mockStream),
      },
    });

    global.MediaStream = class {
      constructor(tracks = []) {
        this._tracks = tracks;
      }
      getTracks() {
        return this._tracks;
      }
      getAudioTracks() {
        return this._tracks;
      }
    };

    class MockMediaRecorder {
      static isTypeSupported(mime) {
        return mime === "audio/webm;codecs=opus";
      }
      constructor(stream, options = {}) {
        this.stream = stream;
        this.mimeType = options.mimeType || "audio/webm";
        this.state = "inactive";
        this.ondataavailable = null;
        this.onstop = null;
        this.onerror = null;
        mockRecorderInstance = this;
      }
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        if (this.ondataavailable) {
          this.ondataavailable({ data: new Blob(["mock-webm-bytes"], { type: this.mimeType }) });
        }
        if (this.onstop) {
          this.onstop();
        }
      }
    }
    global.window.MediaRecorder = MockMediaRecorder;
    global.MediaRecorder = MockMediaRecorder;
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("displays explicit monitoring consent and supports written-only interview without media access", async () => {
    renderInterview();

    const consentPanel = await screen.findByTestId("monitoring-consent-panel");
    expect(consentPanel).toBeInTheDocument();
    expect(screen.getByText(/Raw frames are never saved/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Continue in Written-Only Mode/i }));

    expect(screen.queryByTestId("monitoring-consent-panel")).not.toBeInTheDocument();
    expect(screen.getByTestId("monitoring-stopped-banner")).toHaveTextContent(/Written-only mode/i);
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled();

    // Candidate can still type, save, and submit written-only interview
    const textarea = screen.getByPlaceholderText(/Type your structured answer here/i);
    fireEvent.change(textarea, { target: { value: "Cache-aside pattern with Redis TTL." } });
    fireEvent.click(screen.getByRole("button", { name: /Save Now/i }));

    await waitFor(() => {
      expect(candidateApi.saveAnswer).toHaveBeenCalledWith("sess-123", expect.objectContaining({
        question_index: 0,
        answer: "Cache-aside pattern with Redis TTL.",
      }));
    });
  });

  it("handles microphone and camera permission denial gracefully", async () => {
    candidateApi.updateMonitoringConsent.mockResolvedValue({
      data: { interview_id: "sess-123", monitoring_consent: true, monitoring_status: "active" },
    });
    navigator.mediaDevices.getUserMedia.mockRejectedValue(new DOMException("Denied", "NotAllowedError"));

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");

    fireEvent.click(screen.getByRole("button", { name: /Enable Audio & Video Monitoring/i }));

    await waitFor(() => {
      expect(screen.getByText(/Camera or microphone permission was denied/i)).toBeInTheDocument();
    });
    // Typed response input remains available
    expect(screen.getByPlaceholderText(/Type your structured answer here/i)).toBeEnabled();
  });

  it("records audio per question and displays transcript separately without overwriting typed answer", async () => {
    candidateApi.updateMonitoringConsent.mockResolvedValue({
      data: { interview_id: "sess-123", monitoring_consent: true, monitoring_status: "active" },
    });
    candidateApi.uploadQuestionAudio.mockResolvedValue({
      data: {
        interview_id: "sess-123",
        question_index: 0,
        transcription_status: "completed",
        audio_transcript: "Um, we use Redis cache-aside with TTL.",
        audio_duration_seconds: 12,
        filler_analysis: { total_fillers: 1, spoken_word_count: 8 },
        pronunciation_status: "unavailable",
        speech_metrics: {
          status: "completed",
          per_question: {
            "0": {
              transcription_status: "completed",
              audio_transcript: "Um, we use Redis cache-aside with TTL.",
              filler_analysis: { total_fillers: 1 },
              speaking_pace: { wpm: 120.0 },
            },
          },
        },
      },
    });

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");

    // Type manual answer first
    const textarea = screen.getByPlaceholderText(/Type your structured answer here/i);
    fireEvent.change(textarea, { target: { value: "My manually typed answer." } });

    // Grant monitoring consent
    fireEvent.click(screen.getByRole("button", { name: /Enable Audio & Video Monitoring/i }));
    await screen.findByTestId("monitoring-active-banner");

    // Start & stop audio recording
    fireEvent.click(screen.getByRole("button", { name: /Record Spoken Answer/i }));
    await screen.findByText(/Microphone recording active/i);

    fireEvent.click(screen.getByRole("button", { name: /Stop & Transcribe/i }));

    await waitFor(() => {
      expect(candidateApi.uploadQuestionAudio).toHaveBeenCalledWith(
        "sess-123",
        expect.objectContaining({ questionIndex: 0 })
      );
    });

    // Transcript preview displays separately while manual typed answer is untouched
    const transcriptBox = await screen.findByTestId("transcript-preview-box");
    expect(transcriptBox).toHaveTextContent("Um, we use Redis cache-aside with TTL.");
    expect(transcriptBox).toHaveTextContent("1 filler(s)");
    expect(transcriptBox).toHaveTextContent("120 WPM");
    expect(screen.getByPlaceholderText(/Type your structured answer here/i)).toHaveValue(
      "My manually typed answer."
    );
  });

  it("samples webcam frames every 3 seconds when consent is active and revokes immediately", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });

    candidateApi.updateMonitoringConsent.mockImplementation(async (_id, consented) => ({
      data: {
        interview_id: "sess-123",
        monitoring_consent: consented,
        monitoring_status: consented ? "active" : "revoked",
      },
    }));
    candidateApi.analyzeVideoFrame.mockResolvedValue({
      data: {
        interview_id: "sess-123",
        frame_status: "valid",
        face_detected: true,
        face_count: 1,
        lighting_status: "adequate",
        vision_metrics: {
          total_frames: 1,
          valid_observation_frames: 1,
          last_frame_status: "valid",
          last_lighting_status: "adequate",
        },
      },
    });

    // Mock video dimensions and canvas blob export in jsdom
    Object.defineProperty(HTMLVideoElement.prototype, "videoWidth", { configurable: true, value: 640 });
    Object.defineProperty(HTMLVideoElement.prototype, "videoHeight", { configurable: true, value: 480 });
    const origCreateElement = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag) => {
      const el = origCreateElement(tag);
      if (tag === "canvas") {
        el.getContext = () => ({ drawImage: vi.fn() });
        el.toBlob = (cb) => cb(new Blob(["jpeg-frame"], { type: "image/jpeg" }));
      }
      return el;
    });

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");

    // Type answer before monitoring
    const textarea = screen.getByPlaceholderText(/Type your structured answer here/i);
    fireEvent.change(textarea, { target: { value: "Typed answer preserved across revocation." } });

    fireEvent.click(screen.getByRole("button", { name: /Enable Audio & Video Monitoring/i }));
    await screen.findByTestId("monitoring-active-banner");

    // Advance 3 seconds -> 1 frame sampled
    await act(async () => {
      vi.advanceTimersByTime(3100);
    });

    await waitFor(() => {
      expect(candidateApi.analyzeVideoFrame).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByTestId("vision-status-box")).toHaveTextContent("Face detected");
    expect(screen.getByTestId("vision-status-box")).toHaveTextContent("1 / 1");
    // Raw frames must never be stored in browser storage
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);

    // Start recording, then immediately revoke consent mid-recording
    fireEvent.click(screen.getByRole("button", { name: /Record Spoken Answer/i }));
    await screen.findByText(/Microphone recording active/i);

    fireEvent.click(screen.getByRole("button", { name: /Revoke Consent & Stop Monitoring/i }));

    // Immediate UI & hardware teardown assertions
    await screen.findByTestId("monitoring-stopped-banner");
    expect(screen.getByTestId("monitoring-stopped-banner")).toHaveTextContent(/Monitoring stopped/i);
    expect(candidateApi.uploadQuestionAudio).not.toHaveBeenCalled();
    expect(trackStops.some((t) => t.stopSpy.mock.calls.length > 0)).toBe(true);
    expect(candidateApi.updateMonitoringConsent).toHaveBeenLastCalledWith("sess-123", false);

    // Advance timers by 9 more seconds -> zero additional frame uploads
    await act(async () => {
      vi.advanceTimersByTime(9000);
    });
    expect(candidateApi.analyzeVideoFrame).toHaveBeenCalledTimes(1);

    // Typed answer remains intact
    expect(screen.getByPlaceholderText(/Type your structured answer here/i)).toHaveValue(
      "Typed answer preserved across revocation."
    );
  });

  it("supports question navigation and submission workflow cleanly", async () => {
    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");

    fireEvent.click(screen.getByRole("button", { name: /Continue in Written-Only Mode/i }));
    fireEvent.click(screen.getByRole("button", { name: /Next Question/i }));

    await waitFor(() => {
      expect(screen.getByText(/Question 2 of 2/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Final Review & Submit/i }));
    await screen.findByText(/Final Review & Submit Interview/i);
    fireEvent.click(screen.getByRole("button", { name: /Confirm & Submit Interview/i }));

    await waitFor(() => {
      expect(candidateApi.submitInterview).toHaveBeenCalledWith("sess-123", expect.any(Object));
      expect(screen.getByTestId("report-page")).toBeInTheDocument();
    });
  });

  it("handles audio upload errors, empty recordings, and failed webcam frame checks safely", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    candidateApi.updateMonitoringConsent.mockResolvedValue({
      data: { interview_id: "sess-123", monitoring_consent: true, monitoring_status: "active" },
    });
    candidateApi.uploadQuestionAudio.mockRejectedValue(new Error("Service unavailable"));
    candidateApi.analyzeVideoFrame.mockRejectedValue(new Error("Frame timeout"));

    Object.defineProperty(HTMLVideoElement.prototype, "videoWidth", { configurable: true, value: 640 });
    Object.defineProperty(HTMLVideoElement.prototype, "videoHeight", { configurable: true, value: 480 });
    const origCreateElement = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag) => {
      const el = origCreateElement(tag);
      if (tag === "canvas") {
        el.getContext = () => ({ drawImage: vi.fn() });
        el.toBlob = (cb) => cb(new Blob(["jpeg-frame"], { type: "image/jpeg" }));
      }
      return el;
    });

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");

    fireEvent.click(screen.getByRole("button", { name: /Enable Audio & Video Monitoring/i }));
    await screen.findByTestId("monitoring-active-banner");

    // Failed frame check displays clean error status
    await act(async () => {
      vi.advanceTimersByTime(3100);
    });
    await waitFor(() => {
      expect(screen.getByText(/Camera analysis temporarily unavailable/i)).toBeInTheDocument();
    });

    // Audio upload failure preserves session and displays friendly fallback error
    fireEvent.click(screen.getByRole("button", { name: /Record Spoken Answer/i }));
    await screen.findByText(/Microphone recording active/i);
    fireEvent.click(screen.getByRole("button", { name: /Stop & Transcribe/i }));

    await waitFor(() => {
      expect(screen.getByText(/Service unavailable/i)).toBeInTheDocument();
    });
  });

  it("recovers cleanly if submit request drops after server already completed the interview", async () => {
    candidateApi.getInterview.mockReset();
    candidateApi.getInterview
      .mockResolvedValueOnce({ data: structuredClone(BASE_SESSION) })
      .mockResolvedValueOnce({
        data: { ...structuredClone(BASE_SESSION), status: "completed" },
      });
    candidateApi.submitInterview.mockRejectedValueOnce(
      new Error("The request timed out while waiting for assessment processing.")
    );

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");
    fireEvent.click(screen.getByRole("button", { name: /Continue in Written-Only Mode/i }));
    fireEvent.click(screen.getByRole("button", { name: /^Submit Interview$/i }));
    await screen.findByText(/Final Review & Submit Interview/i);
    fireEvent.click(screen.getByRole("button", { name: /Confirm & Submit Interview/i }));

    await waitFor(() => {
      expect(screen.getByTestId("report-page")).toBeInTheDocument();
    });
  });

  it("keeps review modal open with error for safe retry when submission genuinely fails", async () => {
    candidateApi.getInterview.mockReset();
    candidateApi.getInterview.mockResolvedValue({ data: structuredClone(BASE_SESSION) });
    candidateApi.submitInterview.mockReset();
    candidateApi.submitInterview
      .mockRejectedValueOnce(new Error("Temporary server error"))
      .mockResolvedValueOnce({
        data: { ...structuredClone(BASE_SESSION), status: "completed" },
      });

    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");
    fireEvent.click(screen.getByRole("button", { name: /Continue in Written-Only Mode/i }));
    fireEvent.click(screen.getByRole("button", { name: /^Submit Interview$/i }));
    await screen.findByText(/Final Review & Submit Interview/i);
    fireEvent.click(screen.getByRole("button", { name: /Confirm & Submit Interview/i }));

    await waitFor(() => {
      expect(screen.getByText(/Temporary server error/i)).toBeInTheDocument();
    });

    // Retry succeeds cleanly
    fireEvent.click(screen.getByRole("button", { name: /Confirm & Submit Interview/i }));
    await waitFor(() => {
      expect(screen.getByTestId("report-page")).toBeInTheDocument();
    });
  });

  it("retains contextual privacy disclosures at interview inputs and recording controls", async () => {
    renderInterview();
    await screen.findByTestId("monitoring-consent-panel");
    expect(screen.getByTestId("interview-input-privacy-note")).toHaveTextContent(
      /structured assessment feedback|assessment feedback/i
    );
    expect(screen.getByTestId("spoken-response-panel")).toHaveTextContent(
      /discarded after processing/i
    );
  });
});
