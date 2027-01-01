import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import App from "./App.jsx";
import { requestJson, uploadJsonWithProgress } from "./services/api.js";

let apiState;
let xhrControl;
let getUserMedia;

const profile = {
  id: 8,
  username: "candidate",
  email: "candidate@example.test",
  first_name: "Ava",
  last_name: "Candidate",
  role: "CANDIDATE",
};

function makeResume(overrides = {}) {
  return {
    id: 21,
    file: "/media/resumes/21/resume.pdf",
    uploaded_at: "2026-11-20T12:00:00Z",
    extracted_skills: [],
    extracted_qualifications: [],
    extracted_experience: [],
    extracted_projects: [],
    extracted_candidate_name: "",
    extracted_email: "",
    extracted_phone: "",
    extracted_summary: "",
    skills_extracted_at: null,
    extraction_source: "",
    ...overrides,
  };
}

function makeQuestions(count) {
  return Array.from({ length: count }, (_, index) => ({
    id: 41 + index,
    question_text: `Question ${index + 1}: discuss Python for this role.`,
    category: "Python",
    topic: `Python topic ${index + 1}`,
    difficulty: "ADVANCED",
    expected_criteria: ["Clear reasoning"],
    answer: null,
  }));
}

function makeInterview(overrides = {}) {
  return {
    id: 71,
    candidate: profile.id,
    resume: 21,
    target_role: "Backend Engineer",
    interview_type: "TECHNICAL",
    difficulty: "HARD",
    status: "CREATED",
    total_questions: 3,
    current_question: 0,
    elapsed_seconds: 0,
    generation_source: "fallback",
    recording: null,
    ...overrides,
  };
}

function jsonResponse(data, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name) => {
        const headers = {
          "Content-Type": "video/mp4",
          "Content-Disposition":
            'attachment; filename="smarthire-test.mp4"',
        };
        return headers[name] || null;
      },
    },
    json: async () => data,
    blob: async () => new Blob(["synthetic response"], { type: "video/webm" }),
  };
}

function apiFetch(url, options = {}) {
  const path = new URL(url).pathname.replace(/^\/api/, "");
  const method = options.method || "GET";

  if (path === "/auth/oauth/google/" && method === "GET") {
    return Promise.resolve(
      jsonResponse(apiState.googleOAuthConfig || { configured: false, client_id: "" }),
    );
  }
  if (path === "/auth/oauth/google/" && method === "POST") {
    apiState.googleOAuthPayload = JSON.parse(options.body || "{}");
    return Promise.resolve(
      jsonResponse({ access: "google-access-token", refresh: "google-refresh-token" }),
    );
  }
  if (path === "/auth/admin/users/" && method === "GET") {
    return Promise.resolve(jsonResponse(apiState.adminUsers || []));
  }
  if (path === "/auth/admin/users/" && method === "POST") {
    const body = JSON.parse(options.body || "{}");
    const created = {
      id: 901,
      username: body.username,
      email: body.email,
      first_name: body.first_name || "",
      last_name: body.last_name || "",
      role: "RECRUITER",
      is_active: true,
    };
    apiState.adminUsers = [created, ...(apiState.adminUsers || [])];
    return Promise.resolve(jsonResponse(created, 201));
  }
  if (path === "/interviews/recruiter/candidates/" && method === "GET") {
    return Promise.resolve(jsonResponse([]));
  }
  if (path === "/auth/login/" && method === "POST") {
    return Promise.resolve(
      jsonResponse({ access: "access-token", refresh: "refresh-token" }),
    );
  }
  if (path === "/auth/token/refresh/" && method === "POST") {
    return Promise.resolve(
      jsonResponse({ access: "refreshed-access-token" }),
    );
  }
  if (path === "/auth/profile/") {
    return Promise.resolve(jsonResponse(apiState.profile || profile));
  }
  if (path === "/auth/resumes/" && method === "GET") {
    return Promise.resolve(jsonResponse(apiState.resumes));
  }
  if (path === "/interviews/" && method === "GET") {
    return Promise.resolve(jsonResponse(apiState.interviews));
  }
  if (path === "/interviews/generate/" && method === "POST") {
    apiState.generatePayload = JSON.parse(options.body);
    apiState.interview = makeInterview({
      resume: apiState.generatePayload.resume,
      target_role: apiState.generatePayload.target_role,
      interview_type: apiState.generatePayload.interview_type,
      difficulty: apiState.generatePayload.difficulty,
      total_questions: apiState.generatePayload.total_questions,
    });
    apiState.questions = makeQuestions(
      apiState.generatePayload.total_questions,
    );
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(apiState.interview, 201));
  }
  if (path === `/interviews/${apiState.interview?.id}/`) {
    return Promise.resolve(jsonResponse(apiState.interview));
  }
  if (path === `/interviews/${apiState.interview?.id}/questions/`) {
    return Promise.resolve(jsonResponse(apiState.questions));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/start/` &&
    method === "POST"
  ) {
    apiState.interview = {
      ...apiState.interview,
      status: "IN_PROGRESS",
    };
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(apiState.interview));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/pause/` &&
    method === "POST"
  ) {
    const body = JSON.parse(options.body || "{}");
    apiState.interview = {
      ...apiState.interview,
      status: "PAUSED",
      elapsed_seconds: body.elapsed_seconds ?? apiState.interview.elapsed_seconds ?? 0,
    };
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(apiState.interview));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/resume/` &&
    method === "POST"
  ) {
    apiState.interview = {
      ...apiState.interview,
      status: "IN_PROGRESS",
    };
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(apiState.interview));
  }
  const answerMatch = path.match(/^\/interviews\/questions\/(\d+)\/answer\/$/);
  if (answerMatch && method === "POST") {
    const question = apiState.questions.find(
      (item) => item.id === Number(answerMatch[1]),
    );
    const answerBody = JSON.parse(options.body);
    apiState.answerPayloads.push(answerBody);
    question.answer = {
      id: 500 + question.id,
      answer_text: answerBody.answer_text,
      evaluation_source: "fallback",
      evaluation: {
        correctness: { score: 4, feedback: "Clear." },
        relevance: { score: 4, feedback: "Relevant." },
        clarity: { score: 4, feedback: "Concise." },
        completeness: { score: 4, feedback: "Complete." },
        overall_feedback: "Good practice answer.",
        improvement_suggestions: [],
        disclaimer: "Practice feedback only.",
      },
    };
    const currentQuestion = apiState.interview.current_question + 1;
    apiState.interview = {
      ...apiState.interview,
      current_question: currentQuestion,
      status:
        currentQuestion === apiState.interview.total_questions
          ? "COMPLETED"
          : "IN_PROGRESS",
    };
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(question.answer, 201));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/recording/` &&
    method === "POST"
  ) {
    apiState.recordingFile = options.body.get("recording");
    if (apiState.recordingUploadFailures > 0) {
      apiState.recordingUploadFailures -= 1;
      return Promise.resolve(
        jsonResponse({ detail: "Recording upload failed." }, 500),
      );
    }
    apiState.interview = {
      ...apiState.interview,
      recording: `interviews/${apiState.recordingFile.name}`,
    };
    apiState.interviews = [apiState.interview];
    return Promise.resolve(jsonResponse(apiState.interview));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/recording/download/`
  ) {
    return Promise.resolve(jsonResponse({ recording: true }));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/transcript/` &&
    method === "POST"
  ) {
    apiState.transcriptPayload = JSON.parse(options.body || "{}");
    apiState.transcript = {
      id: 1,
      interview: apiState.interview.id,
      answer: apiState.transcriptPayload.answer || null,
      text: "REST uses resources and stateless HTTP methods cleanly.",
      language: "en",
      status: "COMPLETED",
      provider: "local-whisper",
      error_message: "",
      duration_seconds: 15.0,
    };
    apiState.communicationMetrics = [
      {
        answer_id: apiState.transcriptPayload.answer || 541,
        word_count: 8,
        words_per_minute: 128.0,
        filler_word_count: 0,
        filler_word_rate: 0,
        grammar_issue_count: 0,
        response_completeness: 88.0,
        speech_clarity: 96.5,
        pronunciation_supported: true,
        pronunciation_score: 91.2,
      },
    ];
    return Promise.resolve(jsonResponse(apiState.transcript));
  }
  if (
    path === `/interviews/${apiState.interview?.id}/analyze-video/` &&
    method === "POST"
  ) {
    apiState.behavioralMetrics = {
      face_visible_percentage: 100.0,
      eye_contact_percentage: 95.0,
      facial_engagement_percentage: 100.0,
      attention_percentage: 100.0,
      tracking_status: "AVAILABLE",
      observations: {
        eye_gaze_supported: true,
        emotion_recognition_supported: true,
        dominant_expression: "positive_smile",
        emotion_summary: { positive_smile: 80.0, neutral: 20.0 },
        disclaimer: "Eye-gaze and facial expression signals are practice indicators only.",
      },
    };
    return Promise.resolve(
      jsonResponse({
        behavioral_metrics: apiState.behavioralMetrics,
        assessment: { overall_score: 89.0 },
      }),
    );
  }
  if (
    path === `/interviews/${apiState.interview?.id}/assessment/`
  ) {
    return Promise.resolve(
      jsonResponse({
        transcript: apiState.transcript || null,
        communication_metrics: apiState.communicationMetrics || [],
        behavioral_metrics: apiState.behavioralMetrics || null,
        assessment: {
          communication_score: apiState.communicationMetrics ? 92.5 : null,
          confidence_score: null,
          technical_score: 80,
          professionalism_score: 90,
          overall_score: apiState.communicationMetrics ? 87.5 : null,
          rating: apiState.communicationMetrics ? "Good" : "",
          missing_data: ["confidence"],
        },
        feedback: null,
      }),
    );
  }
  if (
    path === `/auth/resumes/${apiState.resume?.id}/extract-skills/` &&
    method === "POST"
  ) {
    apiState.resume = makeResume({
      ...apiState.resume,
      extracted_skills: ["Python", "Django"],
      extracted_candidate_name: "Ava Candidate",
      extracted_email: "candidate@example.test",
      extracted_phone: "+1 555 123 4567",
      extracted_summary: "Skills include Python and Django.",
      skills_extracted_at: "2026-11-20T12:00:00Z",
      extraction_source: "fallback",
    });
    apiState.resumes = [apiState.resume];
    return Promise.resolve(jsonResponse(apiState.resume));
  }

  return Promise.resolve(
    jsonResponse({ detail: `Unexpected API request: ${method} ${path}` }, 404),
  );
}

class MockXMLHttpRequest {
  constructor() {
    this.listeners = {};
    this.uploadListeners = {};
    this.upload = {
      addEventListener: (type, listener) => {
        this.uploadListeners[type] = listener;
      },
    };
    xhrControl.request = this;
  }

  open(method, url) {
    this.method = method;
    this.url = url;
  }

  setRequestHeader(name, value) {
    this.headers = { ...this.headers, [name]: value };
  }

  addEventListener(type, listener) {
    this.listeners[type] = listener;
  }

  send(body) {
    this.body = body;
    this.uploadListeners.progress?.({
      lengthComputable: true,
      loaded: 50,
      total: 100,
    });
  }

  complete(status, data) {
    this.status = status;
    this.responseText = JSON.stringify(data);
    this.listeners.load?.();
  }
}

class MockMediaRecorder {
  static instances = [];

  static isTypeSupported() {
    return true;
  }

  constructor(stream, options = {}) {
    this.stream = stream;
    this.mimeType = options.mimeType || "video/webm";
    this.state = "inactive";
    this.listeners = {};
    MockMediaRecorder.instances.push(this);
  }

  addEventListener(type, listener) {
    this.listeners[type] = listener;
  }

  start() {
    this.state = "recording";
  }

  pause() {
    this.state = "paused";
  }

  resume() {
    this.state = "recording";
  }

  emitData(text) {
    this.ondataavailable?.({
      data: new Blob([text], { type: this.mimeType }),
    });
  }

  stop() {
    this.state = "inactive";
    this.emitData("final-chunk");
    this.listeners.stop?.();
  }
}

async function signIn(user) {
  render(<App />);
  await user.type(screen.getByLabelText("Username"), "candidate");
  await user.type(screen.getByLabelText("Password"), "StrongPass123!");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByRole("heading", {
    name: "Build confidence, one interview at a time.",
  });
}

function setMediaDevices({ rejectWith, includeAudio = true } = {}) {
  const tracks = [
    { kind: "video", enabled: true, readyState: "live", stop: vi.fn() },
    ...(includeAudio
      ? [{ kind: "audio", enabled: true, readyState: "live", stop: vi.fn() }]
      : []),
  ];
  const stream = {
    getTracks: () => tracks,
    getVideoTracks: () => tracks.filter((track) => track.kind === "video"),
    getAudioTracks: () => tracks.filter((track) => track.kind === "audio"),
  };
  getUserMedia = vi.fn(
    rejectWith
      ? () => Promise.reject(rejectWith)
      : () => Promise.resolve(stream),
  );
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia },
  });
  return { stream, tracks };
}

beforeEach(() => {
  apiState = {
    resumes: [],
    resume: null,
    interviews: [],
    interview: null,
    questions: [],
    generatePayload: null,
    answerPayloads: [],
    recordingFile: null,
    recordingUploadFailures: 0,
  };
  xhrControl = { request: null };
  MockMediaRecorder.instances = [];
  vi.stubGlobal("fetch", vi.fn(apiFetch));
  vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
  vi.stubGlobal("MediaRecorder", MockMediaRecorder);
  Object.defineProperty(URL, "createObjectURL", {
    configurable: true,
    value: vi.fn(() => "blob:smarthire-test"),
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    configurable: true,
    value: vi.fn(),
  });
});

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("candidate milestone two workflow", () => {
  it("logs in, uploads a resume with progress, and displays its extracted profile", async () => {
    const user = userEvent.setup();
    await signIn(user);

    expect(
      screen.getByRole("heading", { name: "Ava Candidate" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "My resume" }));
    const file = new File(["synthetic PDF"], "resume.pdf", {
      type: "application/pdf",
    });
    await user.upload(screen.getByLabelText("Choose a PDF file"), file);
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));

    expect(
      await screen.findByRole("progressbar", {
        name: "Resume upload progress",
      }),
    ).toHaveValue(50);
    expect(
      screen.getByRole("button", { name: "Uploading 50%..." }),
    ).toBeDisabled();
    expect(xhrControl.request.headers.Authorization).toBe("Bearer access-token");
    expect(xhrControl.request.body.get("file").name).toBe("resume.pdf");

    apiState.resume = makeResume({ id: 21 });
    apiState.resumes = [apiState.resume];
    await act(async () => {
      xhrControl.request.complete(201, apiState.resume);
    });
    expect(
      await screen.findByText("Resume uploaded successfully."),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Extract locally" }));
    expect(await screen.findByText("Candidate: Ava Candidate")).toBeInTheDocument();
    expect(screen.getByText("Email: candidate@example.test")).toBeInTheDocument();
    expect(screen.getByText(/Skills:/i)).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
    expect(screen.getByText("Django")).toBeInTheDocument();
    expect(screen.getByText(/Summary: Skills include Python and Django/)).toBeInTheDocument();
  });

  it("generates and completes an interview, uploads final media, and supports playback/download", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["Python", "Django"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    apiState.recordingUploadFailures = 1;
    setMediaDevices();
    vi.spyOn(MockMediaRecorder, "isTypeSupported").mockImplementation(
      (type) =>
        type === "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
    );
    vi.spyOn(HTMLMediaElement.prototype, "canPlayType").mockImplementation(
      (type) =>
        type === "video/mp4;codecs=avc1.42E01E,mp4a.40.2" ? "maybe" : "",
    );
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));

    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    await user.clear(screen.getByLabelText("Target role"));
    await user.type(screen.getByLabelText("Target role"), "Backend Engineer");
    await user.selectOptions(screen.getByLabelText("Interview type"), "APTITUDE");
    await user.selectOptions(screen.getByLabelText("Difficulty"), "HARD");
    await user.selectOptions(
      screen.getByLabelText("Number of questions"),
      "3",
    );
    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );

    expect(
      await screen.findByRole("heading", { name: "Backend Engineer" }),
    ).toBeInTheDocument();
    expect(apiState.generatePayload).toMatchObject({
      target_role: "Backend Engineer",
      interview_type: "APTITUDE",
      difficulty: "HARD",
      total_questions: 3,
      ai_consent: false,
    });
    expect(
      await screen.findByRole("button", { name: "Start interview" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Start interview" }));
    expect(await screen.findByText("Question 1 of 3")).toBeInTheDocument();
    expect(getUserMedia).toHaveBeenCalledWith({ video: true, audio: true });
    expect(screen.getByText("Recording")).toBeInTheDocument();
    expect(document.querySelector(".media-preview video").muted).toBe(true);

    const recorder = MockMediaRecorder.instances[0];
    expect(recorder.mimeType).toBe(
      "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
    );
    expect(recorder.stream.getAudioTracks()).toHaveLength(1);
    recorder.emitData("first-chunk");
    for (let index = 0; index < 3; index += 1) {
      await user.type(
        screen.getByLabelText("Your answer"),
        `Answer ${index + 1}`,
      );
      await user.click(screen.getByRole("button", { name: "Submit answer" }));
      if (index < 2) {
        expect(
          await screen.findByText(`Question ${index + 2} of 3`),
        ).toBeInTheDocument();
      }
      if (index === 0) {
        await user.click(
          screen.getByRole("button", { name: "Previous question" }),
        );
        expect(
          screen.getByText(
            "You are reviewing a previously answered question.",
          ),
        ).toBeInTheDocument();
        await user.click(
          screen.getByRole("button", { name: "Next question" }),
        );
        expect(await screen.findByText("Question 2 of 3")).toBeInTheDocument();
      }
    }

    expect(
      await screen.findByText("You completed all 3 questions in this session."),
    ).toBeInTheDocument();
    expect(apiState.answerPayloads).toHaveLength(3);
    expect(apiState.answerPayloads.map((answer) => answer.answer_text)).toEqual([
      "Answer 1",
      "Answer 2",
      "Answer 3",
    ]);
    expect(apiState.interview.status).toBe("COMPLETED");
    expect(
      await screen.findByText("Recording upload failed."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Retry recording upload" }),
    ).toBeInTheDocument();

    const pendingFile = apiState.recordingFile;
    expect(pendingFile.type).toBe(
      "video/mp4;codecs=avc1.42e01e,mp4a.40.2",
    );
    expect(pendingFile.name).toBe("interview-71.mp4");
    expect(pendingFile.size).toBe("first-chunk".length + "final-chunk".length);

    await user.click(
      screen.getByRole("button", { name: "Retry recording upload" }),
    );
    expect(
      await screen.findByRole("button", { name: "Play interview recording" }),
    ).toBeInTheDocument();
    expect(apiState.interviews[0].status).toBe("COMPLETED");

    await user.click(
      screen.getByRole("button", { name: "Play interview recording" }),
    );
    const player = await screen.findByLabelText(
      "Interview recording playback",
    );
    expect(player).toHaveAttribute("controls");
    expect(player).toHaveAttribute("src", "blob:smarthire-test");

    await user.click(
      screen.getByRole("button", { name: "Download interview recording" }),
    );
    await waitFor(() =>
      expect(vi.mocked(fetch)).toHaveBeenCalledWith(
        expect.stringContaining(
          "/interviews/71/recording/download/?download=1",
        ),
        expect.any(Object),
      ),
    );
    expect(URL.createObjectURL).toHaveBeenCalled();
  }, 10000);

  it("reports camera permission denial and still allows local interview answers", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["Python"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    setMediaDevices({ rejectWith: new DOMException("Denied", "NotAllowedError") });
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));

    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    await user.selectOptions(
      screen.getByLabelText("Number of questions"),
      "3",
    );
    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );
    await user.click(await screen.findByRole("button", { name: "Start interview" }));
    expect(
      await screen.findByRole("alert"),
    ).toHaveTextContent("Camera or microphone permission was denied.");

    await user.type(screen.getByLabelText("Your answer"), "A local practice answer.");
    await user.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(await screen.findByText("Question 2 of 3")).toBeInTheDocument();
    expect(apiState.answerPayloads[0].ai_consent).toBe(false);
  });

  it("refreshes an expired access token and retries answer submission once", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["C++"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    setMediaDevices();
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));

    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );
    await user.click(
      await screen.findByRole("button", { name: "Start interview" }),
    );

    let answerAttempts = 0;
    vi.stubGlobal("fetch", vi.fn(async (url, options = {}) => {
      const path = new URL(url).pathname.replace(/^\/api/, "");
      if (path === "/auth/token/refresh/") {
        return jsonResponse({ access: "refreshed-access-token" });
      }
      if (path.includes("/answer/")) {
        answerAttempts += 1;
        if (answerAttempts === 1) {
          return jsonResponse(
            { detail: "Given token not valid for any token type" },
            401,
          );
        }
        return jsonResponse(
          { answer_text: "Synthetic retry answer", evaluation_source: "fallback" },
          201,
        );
      }
      return apiFetch(url, options);
    }));

    await user.type(
      screen.getByLabelText("Your answer"),
      "Synthetic retry answer",
    );
    await user.click(screen.getByRole("button", { name: "Submit answer" }));

    await waitFor(() => expect(answerAttempts).toBe(2));
    expect(sessionStorage.getItem("smarthire.access")).toBe(
      "refreshed-access-token",
    );
  });

  it("does not start a recording when the browser supplies no microphone track", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["Python"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    const { tracks } = setMediaDevices({ includeAudio: false });
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));

    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );
    await user.click(
      await screen.findByRole("button", { name: "Start interview" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No active microphone was found.",
    );
    expect(screen.queryByText("Recording")).not.toBeInTheDocument();
    expect(MockMediaRecorder.instances).toHaveLength(0);
    expect(tracks[0].stop).toHaveBeenCalled();
  });

  it("logs out safely without active media references", async () => {
    const user = userEvent.setup();
    await signIn(user);

    await user.click(screen.getByRole("button", { name: "Sign out" }));

    expect(
      await screen.findByRole("heading", { name: "Welcome back." }),
    ).toBeInTheDocument();
    expect(sessionStorage.getItem("smarthire.access")).toBeNull();
  });

  it("logs out safely and stops active recording tracks", async () => {
    const user = userEvent.setup();
    const { tracks } = setMediaDevices();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["Python"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));
    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );
    await user.click(
      await screen.findByRole("button", { name: "Start interview" }),
    );
    expect(await screen.findByText("Recording")).toBeInTheDocument();

    const signOut = screen.getByRole("button", { name: "Sign out" });
    await user.click(signOut);

    expect(
      await screen.findByRole("heading", { name: "Welcome back." }),
    ).toBeInTheDocument();
    tracks.forEach((track) => {
      expect(track.stop).toHaveBeenCalled();
    });
  });

  it("shows login and resume upload errors", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockImplementation(async (url, options = {}) => {
      const path = new URL(url).pathname.replace(/^\/api/, "");
      if (path === "/auth/login/") {
        return jsonResponse({ detail: "Invalid credentials." }, 401);
      }
      return apiFetch(url, options);
    });
    render(<App />);
    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.type(screen.getByLabelText("Password"), "bad-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid credentials.",
    );

    vi.mocked(fetch).mockImplementation(apiFetch);
    await user.clear(screen.getByLabelText("Username"));
    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByRole("heading", {
      name: "Build confidence, one interview at a time.",
    });
    await user.click(screen.getByRole("link", { name: "My resume" }));

    const file = new File(["invalid content"], "resume.pdf", {
      type: "application/pdf",
    });
    await user.upload(screen.getByLabelText("Choose a PDF file"), file);
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    await waitFor(() => expect(xhrControl.request).not.toBeNull());
    await act(async () => {
      xhrControl.request.complete(400, { file: ["The uploaded PDF is invalid."] });
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The uploaded PDF is invalid.",
    );
  });

  it("supports template selection, domain customization, and displays enriched resume profile", async () => {
    const user = userEvent.setup();
    apiState.resumes = [
      makeResume({
        id: 30,
        extracted_skills: ["Python", "Django"],
        extracted_technologies: ["PostgreSQL", "Docker"],
        extracted_education: [
          { degree: "B.Tech", institution: "Tech University", year: "2023" },
        ],
        extracted_certifications: ["AWS Certified Solutions Architect"],
        skills_extracted_at: "2026-11-20T12:00:00Z",
      }),
    ];

    render(<App />);
    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await user.click(await screen.findByRole("link", { name: "My resume" }));
    // Verify enriched resume profile is displayed
    expect(await screen.findByText(/Technologies:/i)).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("Docker")).toBeInTheDocument();
    expect(screen.getByText(/Education: B.Tech · Tech University · 2023/i)).toBeInTheDocument();
    expect(screen.getByText(/Certifications: AWS Certified Solutions Architect/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Start Mock Interview" }));
    // Verify interview templates and domain selector
    expect(screen.getByRole("group", { name: "Interview Templates" })).toBeInTheDocument();
    const quickTemplate = screen.getByRole("button", { name: /Quick Technical Screen/i });
    await user.click(quickTemplate);

    expect(screen.getByLabelText("Target role")).toHaveValue("Backend Engineer");
    expect(screen.getByLabelText("Technical domain")).toHaveValue("backend_developer");
    expect(screen.getByLabelText("Time limit")).toHaveValue("900");

    // Select resume and generate interview
    await user.selectOptions(screen.getByLabelText("Resume"), "30");
    await user.click(screen.getByRole("button", { name: "Generate interview" }));

    await screen.findByText("INTERVIEW ROOM");
    expect(apiState.generatePayload.domain).toBe("backend_developer");
    expect(apiState.generatePayload.time_limit_seconds).toBe(900);
  });

  it("requests speech transcription for an answer and displays updated metrics and limitations", async () => {
    const user = userEvent.setup();
    apiState.interview = makeInterview({
      id: 88,
      status: "COMPLETED",
      total_questions: 1,
      current_question: 1,
      recording: "interviews/interview-88.webm",
    });
    apiState.interviews = [apiState.interview];
    apiState.questions = [
      {
        id: 41,
        question_text: "Explain REST API design.",
        category: "Backend",
        topic: "REST",
        difficulty: "MEDIUM",
        expected_criteria: ["resources", "methods"],
        order: 1,
        answer: {
          id: 541,
          answer_text: "Typed draft answer.",
          evaluation_source: "fallback",
          evaluation: {
            correctness: { score: 4, feedback: "Good." },
            relevance: { score: 4, feedback: "Relevant." },
            clarity: { score: 4, feedback: "Clear." },
            completeness: { score: 4, feedback: "Complete." },
            overall_feedback: "Solid response.",
            improvement_suggestions: [],
          },
        },
      },
    ];

    render(<App />);
    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await user.click(await screen.findByRole("button", { name: "Review" }));
    expect(
      await screen.findByText(/Camera metrics not captured yet/i),
    ).toBeInTheDocument();

    const transcribeButton = await screen.findByRole("button", {
      name: "Generate speech transcription",
    });
    await user.click(transcribeButton);

    const transcriptMatches = await screen.findAllByText(
      "REST uses resources and stateless HTTP methods cleanly.",
    );
    expect(transcriptMatches.length).toBeGreaterThanOrEqual(1);
    expect(screen.getByLabelText("Edit Whisper transcript")).toHaveValue(
      "REST uses resources and stateless HTTP methods cleanly.",
    );
    expect(screen.getByText(/Progress:\s*100%/i)).toBeInTheDocument();
    expect(screen.getByText(/Question 1: Explain REST API design\./i)).toBeInTheDocument();
    expect(screen.getByText(/Provider: local-whisper/i)).toBeInTheDocument();
    expect(screen.getByText("128")).toBeInTheDocument();
    expect(screen.getByText("96.5")).toBeInTheDocument();
    expect(screen.getByText("91.2")).toBeInTheDocument();
    expect(apiState.transcriptPayload.answer).toBe(541);
    expect(apiState.transcriptPayload.ai_consent).toBe(false);

    const analyzeVideoButton = screen.getByRole("button", {
      name: "Analyze video (eye-gaze & expressions)",
    });
    await user.click(analyzeVideoButton);
    expect(await screen.findByText("Eye contact (iris gaze)")).toBeInTheDocument();
    expect(screen.getByText("95.0%")).toBeInTheDocument();
    expect(screen.getByText(/Dominant: positive_smile/i)).toBeInTheDocument();

    // Verify non-duplicated evaluation dimension formatting (label separate from 4/5 pill)
    expect(screen.getByText("Correctness")).toBeInTheDocument();
    expect(screen.queryByText(/Correctness:\s*4\/54\/5/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download report" })).toBeInTheDocument();
  });

  it("supports voice answer mode with live SpeechRecognition, transcript editing, and clear confirmation", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 41,
      extracted_skills: ["React", "TypeScript"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    setMediaDevices();

    let lastRecognitionInstance = null;
    class MockSpeechRecognition {
      constructor() {
        this.continuous = false;
        this.interimResults = false;
        this.lang = "en-US";
        this.onresult = null;
        this.onerror = null;
        this.onend = null;
        lastRecognitionInstance = this;
      }
      start() {}
      stop() {}
    }
    window.SpeechRecognition = MockSpeechRecognition;
    vi.spyOn(window, "confirm").mockReturnValue(true);

    try {
      render(<App />);
      await user.type(screen.getByLabelText("Username"), "candidate");
      await user.type(screen.getByLabelText("Password"), "StrongPass123!");
      await user.click(screen.getByRole("button", { name: "Sign in" }));

      await user.click(await screen.findByRole("link", { name: "Practice interviews" }));
      await user.selectOptions(screen.getByLabelText("Resume"), "41");
      await user.click(screen.getByRole("button", { name: "Generate interview" }));
      await user.click(await screen.findByRole("button", { name: "Start interview" }));

      // Switch from Text Answer to Voice Answer (Live STT)
      await user.click(await screen.findByRole("tab", { name: /Voice Answer/i }));
      expect(screen.getByText(/Browser Speech Recognition · Live Draft/i)).toBeInTheDocument();

      // Verify explicit speech recognition consent is required before listening
      await user.click(screen.getByRole("button", { name: "Start Speaking" }));
      expect(
        await screen.findByText(/confirm browser speech recognition consent/i),
      ).toBeInTheDocument();

      await user.click(
        screen.getByLabelText(/I consent to use my browser's speech recognition service/i),
      );
      await user.click(screen.getByRole("button", { name: "Start Speaking" }));
      expect(screen.getByText("Listening (Live)")).toBeInTheDocument();

      // Simulate live speech result
      lastRecognitionInstance.onresult({
        resultIndex: 0,
        results: [
          Object.assign([{ transcript: "React uses virtual DOM" }], { isFinal: true }),
        ],
      });

      const editor = await screen.findByLabelText("Your answer");
      expect(editor).toHaveValue("React uses virtual DOM");

      // Edit transcript before submitting
      await user.type(editor, " for efficient updates.");
      expect(editor).toHaveValue("React uses virtual DOM for efficient updates.");

      // Test Clear Transcription with confirmation
      await user.click(screen.getByRole("button", { name: "Clear Transcription" }));
      expect(editor).toHaveValue("");

      // Re-enter and submit corrected transcript
      await user.type(editor, "Final voice answer transcript.");
      await user.click(screen.getByRole("button", { name: "Submit answer" }));
      expect(await screen.findByText("Question 2 of 5")).toBeInTheDocument();
    } finally {
      delete window.SpeechRecognition;
    }
  }, 15000);

  it("handles unsupported SpeechRecognition gracefully and supports live face tracking, question navigation, and pause/resume", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 42,
      extracted_skills: ["Python"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    setMediaDevices();
    delete window.SpeechRecognition;
    delete window.webkitSpeechRecognition;

    render(<App />);
    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await user.click(await screen.findByRole("link", { name: "Practice interviews" }));
    await user.selectOptions(screen.getByLabelText("Resume"), "42");
    await user.click(screen.getByRole("button", { name: "Generate interview" }));
    await user.click(await screen.findByRole("button", { name: "Start interview" }));

    // Verify Session Overview fields and Live Face & Framing Monitoring panel
    expect(await screen.findByLabelText("Live face and framing monitoring")).toBeInTheDocument();
    expect(screen.getByText("Total Questions")).toBeInTheDocument();
    expect(screen.getByText("Remaining Questions")).toBeInTheDocument();
    expect(screen.getByText("Tracking inactive")).toBeInTheDocument();
    expect(screen.getAllByText("Tracking unavailable").length).toBeGreaterThanOrEqual(1);

    // Start and stop live face tracking
    await user.click(screen.getByRole("button", { name: "Start Tracking" }));
    expect(await screen.findByText(/Tracking active|Eye tracking active/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Stop Tracking" }));
    expect(await screen.findByText("Tracking inactive")).toBeInTheDocument();

    // Webcam and mic toggles
    await user.click(screen.getByRole("button", { name: "Turn camera off" }));
    expect(screen.getByRole("button", { name: "Turn camera on" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mute microphone" }));
    expect(screen.getByRole("button", { name: "Unmute microphone" })).toBeInTheDocument();

    // Unsupported SpeechRecognition warning in Voice mode
    await user.click(screen.getByRole("tab", { name: /Voice Answer/i }));
    await user.click(
      screen.getByLabelText(/I consent to use my browser's speech recognition service/i),
    );
    await user.click(screen.getByRole("button", { name: "Start Speaking" }));
    expect(
      await screen.findByText(/Live browser speech recognition \(Web Speech API\) is not supported/i),
    ).toBeInTheDocument();

    // Switch back to Text mode, answer Q1, and test Previous/Next question navigation
    await user.click(screen.getByRole("tab", { name: "Text Answer" }));
    await user.type(screen.getByLabelText("Your answer"), "Answer to Q1");
    await user.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(await screen.findByText("Question 2 of 5")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Previous question" }));
    expect(await screen.findByText(/reviewing a previously answered question/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next question" }));
    expect(await screen.findByText("Question 2 of 5")).toBeInTheDocument();

    // Pause and resume session
    await user.click(screen.getByRole("button", { name: "Pause session" }));
    expect(await screen.findByText(/Interview timer is paused/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Resume session" }));
    expect(await screen.findByText("Question 2 of 5")).toBeInTheDocument();
  });

  it("renders Continue with Google on login and redirects Recruiter and Admin to role-specific dashboards", async () => {
    const user = userEvent.setup();
    apiState.profile = {
      id: 99,
      username: "recruiter",
      email: "recruiter@example.test",
      first_name: "Riley",
      last_name: "Recruiter",
      role: "RECRUITER",
    };

    render(<App />);
    const googleBtn = screen.getByRole("button", { name: "Continue with Google" });
    expect(googleBtn).toBeInTheDocument();
    await user.click(googleBtn);
    expect(
      await screen.findByText(/Google OAuth2 login is not configured on this server/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Recruiter/i }));
    await user.type(screen.getByLabelText("Username"), "recruiter");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("link", { name: "Recruiter Overview" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Candidate Comparison" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Interview Templates" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My resume" })).not.toBeInTheDocument();
  });

  it("initializes Google Identity Services only once per client ID and exchanges credential for JWTs", async () => {
    apiState.googleOAuthConfig = {
      configured: true,
      client_id: "test-google-client-id.apps.googleusercontent.com",
    };
    apiState.profile = {
      id: 101,
      username: "oauth_admin",
      email: "admin@example.test",
      first_name: "Alex",
      last_name: "Admin",
      role: "ADMIN",
    };

    let capturedCallback = null;
    const initializeMock = vi.fn((cfg) => {
      capturedCallback = cfg.callback;
    });
    const renderButtonMock = vi.fn();
    const cancelMock = vi.fn();
    window.google = {
      accounts: {
        id: {
          initialize: initializeMock,
          renderButton: renderButtonMock,
          prompt: vi.fn(),
          cancel: cancelMock,
        },
      },
    };

    try {
      render(<App />);
      await waitFor(() => expect(initializeMock).toHaveBeenCalledTimes(1));
      expect(initializeMock).toHaveBeenCalledWith(
        expect.objectContaining({
          client_id: "test-google-client-id.apps.googleusercontent.com",
          use_fedcm_for_button: false,
        }),
      );
      expect(renderButtonMock).toHaveBeenCalledTimes(1);

      capturedCallback({ credential: "mock-google-id-token" });
      await waitFor(() =>
        expect(apiState.googleOAuthPayload).toEqual({ id_token: "mock-google-id-token" }),
      );
      expect(await screen.findByRole("link", { name: "Platform Overview" })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Users & Recruiters" })).toBeInTheDocument();
    } finally {
      delete window.google;
    }
  });

  it("renders Recruiter comparison, templates, and session monitor views cleanly", async () => {
    const user = userEvent.setup();
    apiState.profile = {
      id: 202,
      username: "recruiter_ui",
      email: "recruiter@example.test",
      first_name: "Riley",
      last_name: "Recruiter",
      role: "RECRUITER",
    };

    render(<App />);
    await user.click(screen.getByRole("button", { name: /Recruiter/i }));
    await user.type(screen.getByLabelText("Username"), "recruiter_ui");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("link", { name: "Recruiter Overview" })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Candidate Comparison" }));
    expect(await screen.findByText("Candidate Performance Comparison")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Interview Templates" }));
    expect(await screen.findByText("Create & Manage Templates")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Session Monitor" }));
    expect(await screen.findByText("Candidate Session Inspection")).toBeInTheDocument();
  });

  it("supports Candidate, Recruiter, and Admin portal selection and rejects mismatched roles", async () => {
    const user = userEvent.setup();
    apiState.profile = {
      id: 1,
      username: "candidate",
      email: "candidate@example.test",
      first_name: "Ada",
      last_name: "Lovelace",
      role: "CANDIDATE",
    };

    render(<App />);
    expect(screen.getByRole("button", { name: /Candidate/i })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: /Recruiter/i })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: /Admin/i })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create an account" })).toBeInTheDocument();

    // Selecting Admin hides Candidate-only Google OAuth & registration and rejects a CANDIDATE account
    await user.click(screen.getByRole("button", { name: /Admin/i }));
    expect(screen.getByText("Admin sign in.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Continue with Google" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create an account" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("Username"), "candidate");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(
      await screen.findByText(/Role mismatch: this account is registered as CANDIDATE, not ADMIN/i),
    ).toBeInTheDocument();
    expect(sessionStorage.getItem("smarthire.access")).toBeNull();

    // Matching ADMIN role succeeds and redirects to Admin Dashboard
    apiState.profile = {
      id: 303,
      username: "dev_admin",
      email: "dev_admin@smarthire.local",
      first_name: "Dev",
      last_name: "Admin",
      role: "ADMIN",
    };
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("link", { name: "Platform Overview" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "AI & System Config" })).toBeInTheDocument();

    // Admin can create a Recruiter account from Users & Recruiters
    await user.click(screen.getByRole("link", { name: "Users & Recruiters" }));
    expect(await screen.findByText("Create Recruiter Account")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Recruiter username"), "recruiter_jane");
    await user.type(screen.getByLabelText("Recruiter email"), "jane@company.com");
    await user.type(screen.getByLabelText("Temporary password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Create recruiter account" }));
    expect(await screen.findByText(/Recruiter account "recruiter_jane" created\./i)).toBeInTheDocument();
    expect(screen.getByText("jane@company.com")).toBeInTheDocument();
  });

  it("re-renders the Google sign-in button when switching back to Candidate portal", async () => {
    const user = userEvent.setup();
    apiState.googleOAuthConfig = {
      configured: true,
      client_id: "test-google-client-id.apps.googleusercontent.com",
    };

    const initializeMock = vi.fn();
    const renderButtonMock = vi.fn();
    window.google = {
      accounts: {
        id: {
          initialize: initializeMock,
          renderButton: renderButtonMock,
          prompt: vi.fn(),
          cancel: vi.fn(),
        },
      },
    };

    try {
      render(<App />);
      await waitFor(() => expect(renderButtonMock).toHaveBeenCalledTimes(1));
      await user.click(screen.getByRole("button", { name: /Recruiter/i }));
      await user.click(screen.getByRole("button", { name: /Candidate/i }));
      await waitFor(() => expect(renderButtonMock).toHaveBeenCalledTimes(2));
      expect(initializeMock).toHaveBeenCalledTimes(1);
    } finally {
      delete window.google;
    }
  });

  it("refreshes an expired access token and retries resume upload once with progress preserved", async () => {
    const user = userEvent.setup();
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "My resume" }));

    let refreshCalls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url, options = {}) => {
        const path = new URL(url).pathname.replace(/^\/api/, "");
        if (path === "/auth/token/refresh/") {
          refreshCalls += 1;
          return jsonResponse({ access: "refreshed-upload-token" });
        }
        return apiFetch(url, options);
      }),
    );

    const file = new File(["%PDF-1.4\n"], "resume.pdf", {
      type: "application/pdf",
    });
    await user.upload(screen.getByLabelText("Choose a PDF file"), file);
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));

    const firstRequest = xhrControl.request;
    expect(firstRequest.headers.Authorization).toBe("Bearer access-token");
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "value",
      "50",
    );

    await act(async () => {
      firstRequest.complete(401, {
        detail: "Given token not valid for any token type",
      });
    });

    await waitFor(() => expect(refreshCalls).toBe(1));
    await waitFor(() =>
      expect(xhrControl.request).not.toBe(firstRequest),
    );
    const retryRequest = xhrControl.request;
    expect(retryRequest.headers.Authorization).toBe(
      "Bearer refreshed-upload-token",
    );

    const uploadedResume = makeResume({ id: 22, original_filename: "resume.pdf" });
    apiState.resume = uploadedResume;
    apiState.resumes = [uploadedResume];
    await act(async () => {
      retryRequest.complete(201, uploadedResume);
    });

    expect(
      await screen.findByText("Resume uploaded successfully."),
    ).toBeInTheDocument();
    expect(sessionStorage.getItem("smarthire.access")).toBe(
      "refreshed-upload-token",
    );
  });

  it("handles refresh failure during resume upload without retrying infinitely", async () => {
    const user = userEvent.setup();
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "My resume" }));

    let refreshCalls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url, options = {}) => {
        const path = new URL(url).pathname.replace(/^\/api/, "");
        if (path === "/auth/token/refresh/") {
          refreshCalls += 1;
          return jsonResponse({ detail: "Token is invalid or expired" }, 401);
        }
        return apiFetch(url, options);
      }),
    );

    const file = new File(["%PDF-1.4\n"], "resume.pdf", {
      type: "application/pdf",
    });
    await user.upload(screen.getByLabelText("Choose a PDF file"), file);
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));

    const firstRequest = xhrControl.request;
    await act(async () => {
      firstRequest.complete(401, {
        detail: "Given token not valid for any token type",
      });
    });

    await waitFor(() => expect(refreshCalls).toBe(1));
    expect(
      await screen.findByText("Your session expired. Please sign in again."),
    ).toBeInTheDocument();
    expect(xhrControl.request).toBe(firstRequest);
    expect(sessionStorage.getItem("smarthire.access")).toBeNull();
    expect(sessionStorage.getItem("smarthire.refresh")).toBeNull();
  });

  it("deduplicates concurrent refresh requests across uploadJsonWithProgress and requestJson", async () => {
    sessionStorage.setItem("smarthire.access", "expired-token");
    sessionStorage.setItem("smarthire.refresh", "valid-refresh");

    let refreshCalls = 0;
    let profileCalls = 0;
    let resolveRefresh;
    const refreshDeferred = new Promise((resolve) => {
      resolveRefresh = resolve;
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url) => {
        const path = new URL(url).pathname.replace(/^\/api/, "");
        if (path === "/auth/token/refresh/") {
          refreshCalls += 1;
          return refreshDeferred;
        }
        if (path === "/auth/profile/") {
          profileCalls += 1;
          if (profileCalls === 1) {
            return jsonResponse({ detail: "Token expired" }, 401);
          }
          return jsonResponse(profile);
        }
        return jsonResponse({ detail: "Unexpected" }, 404);
      }),
    );

    const progressValues = [];
    const form = new FormData();
    form.append("file", new File(["%PDF-1.4\n"], "resume.pdf", { type: "application/pdf" }));

    const uploadPromise = uploadJsonWithProgress("/auth/resumes/", {
      token: "expired-token",
      body: form,
      onProgress: (pct) => progressValues.push(pct),
    });
    const uploadFirstXhr = xhrControl.request;

    const fetchPromise = requestJson("/auth/profile/", {
      token: "expired-token",
    });

    uploadFirstXhr.complete(401, { detail: "Token expired" });

    await waitFor(() => expect(refreshCalls).toBe(1));
    resolveRefresh(jsonResponse({ access: "shared-refreshed-token" }));

    await waitFor(() => expect(xhrControl.request).not.toBe(uploadFirstXhr));
    const uploadRetryXhr = xhrControl.request;
    expect(uploadRetryXhr.headers.Authorization).toBe(
      "Bearer shared-refreshed-token",
    );
    uploadRetryXhr.complete(201, { id: 99, original_filename: "resume.pdf" });

    const [uploadResult, profileResult] = await Promise.all([
      uploadPromise,
      fetchPromise,
    ]);

    expect(refreshCalls).toBe(1);
    expect(uploadResult.id).toBe(99);
    expect(profileResult.username).toBe("candidate");
    expect(progressValues).toContain(50);
    expect(progressValues.at(-1)).toBe(100);
  });

  it("allows setting a custom number of questions starting from 1", async () => {
    const user = userEvent.setup();
    apiState.resume = makeResume({
      id: 21,
      extracted_skills: ["Python"],
      skills_extracted_at: "2026-11-20T12:00:00Z",
    });
    apiState.resumes = [apiState.resume];
    await signIn(user);
    await user.click(screen.getByRole("link", { name: "Practice interviews" }));

    await user.selectOptions(screen.getByLabelText("Resume"), "21");
    const customInput = screen.getByLabelText("Or enter custom count (1–10)");
    await user.clear(customInput);
    await user.type(customInput, "1");
    expect(customInput).toHaveValue(1);

    await user.click(
      screen.getByRole("button", { name: "Generate interview" }),
    );

    expect(
      await screen.findByRole("button", { name: "Start interview" }),
    ).toBeInTheDocument();
    expect(apiState.generatePayload.total_questions).toBe(1);
  });

  it("downloads candidate assessment PDF report with loading and error states", async () => {
    const user = userEvent.setup();
    apiState.interviews = [
      {
        id: 55,
        target_role: "Backend Engineer",
        interview_type: "TECHNICAL",
        difficulty: "MEDIUM",
        status: "COMPLETED",
        total_questions: 1,
        current_question: 1,
        generation_source: "fallback",
        questions: [
          {
            id: 551,
            order: 1,
            question_text: "Explain Django migrations.",
            category: "Backend",
            topic: "Django",
            difficulty: "MEDIUM",
            question_type: "TECHNICAL",
            expected_criteria: ["Schema versioning"],
            answer: { id: 5511, answer_text: "Migrations track schema changes.", evaluation: null },
          },
        ],
      },
    ];

    const prevFetch = globalThis.fetch;
    let resolvePdf;
    let pdfFailNext = false;
    const pdfCalls = [];
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      if (target.endsWith("/interviews/55/")) {
        return Promise.resolve(jsonResponse(apiState.interviews[0]));
      }
      if (target.endsWith("/interviews/55/questions/")) {
        return Promise.resolve(jsonResponse(apiState.interviews[0].questions));
      }
      if (target.endsWith("/interviews/55/assessment/")) {
        return Promise.resolve(
          jsonResponse({
            assessment: { overall_score: 85, communication_score: 84, confidence_score: 82, technical_score: 86, professionalism_score: 88, rating: "Good" },
            feedback: { strengths: ["Clear structure"], weaknesses: [], practice_recommendations: [], is_preliminary: false },
          }),
        );
      }
      if (target.endsWith("/interviews/55/status/")) {
        return Promise.resolve(jsonResponse({ overall_status: "COMPLETED", steps: {} }));
      }
      if (target.endsWith("/interviews/55/transcript/") || target.endsWith("/interviews/55/behavioral/")) {
        return Promise.resolve(jsonResponse({ status: "UNAVAILABLE" }));
      }
      if (target.includes("/interviews/55/report/?format=pdf")) {
        pdfCalls.push({ url: String(url), headers: options.headers || {} });
        if (pdfFailNext) {
          return Promise.resolve(new Response("Server error", { status: 500 }));
        }
        return new Promise((resolve) => {
          resolvePdf = resolve;
        });
      }
      return prevFetch(url, options);
    });

    try {
      await signIn(user);
      await user.click(screen.getByRole("link", { name: "Practice interviews" }));
      await user.click(await screen.findByRole("tab", { name: /Your sessions/i }));
      await user.click(await screen.findByRole("button", { name: "Review" }));

      const pdfBtn = await screen.findByRole("button", { name: "Download PDF" });
      await user.click(pdfBtn);

      expect(await screen.findByRole("button", { name: "Downloading PDF..." })).toBeDisabled();
      expect(pdfCalls).toHaveLength(1);
      expect(pdfCalls[0].url).toContain("/api/interviews/55/report/?format=pdf");
      expect(pdfCalls[0].headers.Authorization).toMatch(/^Bearer /);

      resolvePdf(
        new Response("%PDF-1.4\n", {
          status: 200,
          headers: { "Content-Type": "application/pdf" },
        }),
      );

      expect(await screen.findByRole("button", { name: "Download PDF" })).toBeEnabled();

      pdfFailNext = true;
      await user.click(screen.getByRole("button", { name: "Download PDF" }));
      expect(
        await screen.findByText("PDF report download failed with status 500."),
      ).toBeInTheDocument();
    } finally {
      globalThis.fetch = prevFetch;
    }
  });

  it("downloads recruiter interview PDF report from session monitor and handles errors", async () => {
    const user = userEvent.setup();
    apiState.profile = {
      id: 303,
      username: "recruiter_pdf",
      email: "recruiter.pdf@example.test",
      first_name: "Riley",
      last_name: "Recruiter",
      role: "RECRUITER",
    };

    const prevFetch = globalThis.fetch;
    let pdfFailNext = false;
    const pdfCalls = [];
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      if (target.endsWith("/interviews/recruiter/sessions/")) {
        return Promise.resolve(
          jsonResponse([
            {
              id: 88,
              candidate_username: "candidate",
              target_role: "Backend Engineer",
              interview_type: "TECHNICAL",
              difficulty: "MEDIUM",
              status: "COMPLETED",
              overall_score: 84.5,
            },
          ]),
        );
      }
      if (target.endsWith("/interviews/recruiter/interviews/88/")) {
        return Promise.resolve(
          jsonResponse({
            interview: {
              id: 88,
              target_role: "Backend Engineer",
              interview_type: "TECHNICAL",
              difficulty: "MEDIUM",
              status: "COMPLETED",
            },
            questions: [],
            assessment: { overall_score: 84.5, communication_score: 82, technical_score: 86, rating: "Good" },
            feedback: null,
          }),
        );
      }
      if (target.includes("/interviews/88/report/?format=pdf")) {
        pdfCalls.push({ url: target, headers: options.headers || {} });
        if (pdfFailNext) {
          return Promise.resolve(new Response("Forbidden", { status: 403 }));
        }
        return Promise.resolve(
          new Response("%PDF-1.4\n", {
            status: 200,
            headers: { "Content-Type": "application/pdf" },
          }),
        );
      }
      return prevFetch(url, options);
    });

    try {
      render(<App />);
      await user.click(screen.getByRole("button", { name: /Recruiter/i }));
      await user.type(screen.getByLabelText("Username"), "recruiter_pdf");
      await user.type(screen.getByLabelText("Password"), "StrongPass123!");
      await user.click(screen.getByRole("button", { name: "Sign in" }));

      await user.click(await screen.findByRole("link", { name: "Session Monitor" }));
      await user.click(await screen.findByRole("button", { name: "Inspect" }));

      const pdfBtn = await screen.findByRole("button", { name: "Download PDF" });
      await user.click(pdfBtn);

      await waitFor(() => expect(pdfCalls).toHaveLength(1));
      expect(pdfCalls[0].url).toContain("/api/interviews/88/report/?format=pdf");
      expect(pdfCalls[0].headers.Authorization).toMatch(/^Bearer /);

      pdfFailNext = true;
      await user.click(screen.getByRole("button", { name: "Download PDF" }));
      expect(
        await screen.findByText("PDF report download failed with status 403."),
      ).toBeInTheDocument();
    } finally {
      globalThis.fetch = prevFetch;
    }
  });

  it("candidate can schedule an interview, sees past-date validation, and sees scheduled time", async () => {
    const user = userEvent.setup();
    const generatePayloads = [];
    const createdInterview = {
      id: 901,
      target_role: "Platform Engineer",
      interview_type: "TECHNICAL",
      difficulty: "MEDIUM",
      status: "CREATED",
      current_question: 0,
      total_questions: 3,
      scheduled_at: "2099-06-15T14:30:00.000Z",
      generation_source: "local-fallback",
    };
    const prevFetch = globalThis.fetch;
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      if (target.endsWith("/auth/login/")) {
        return Promise.resolve(
          jsonResponse({
            access: "cand-access",
            refresh: "cand-refresh",
            user: {
              id: 21,
              username: "cand_sched",
              email: "cand_sched@example.com",
              role: "CANDIDATE",
            },
          }),
        );
      }
      if (target.endsWith("/auth/me/")) {
        return Promise.resolve(
          jsonResponse({
            id: 21,
            username: "cand_sched",
            email: "cand_sched@example.com",
            role: "CANDIDATE",
          }),
        );
      }
      if (target.endsWith("/auth/resumes/")) {
        return Promise.resolve(
          jsonResponse([
            { id: 1, original_filename: "resume.pdf", parsed_skills: ["Python"] },
          ]),
        );
      }
      if (target.endsWith("/interviews/")) {
        return Promise.resolve(jsonResponse([]));
      }
      if (target.endsWith("/interviews/generate/")) {
        generatePayloads.push(JSON.parse(options.body));
        return Promise.resolve(jsonResponse(createdInterview, 201));
      }
      if (target.endsWith("/interviews/901/")) {
        return Promise.resolve(jsonResponse(createdInterview));
      }
      if (target.endsWith("/interviews/901/questions/")) {
        return Promise.resolve(
          jsonResponse([
            { id: 1, order: 1, question_text: "Explain queues.", topic: "Systems" },
          ]),
        );
      }
      return prevFetch(url, options);
    });

    try {
      render(<App />);
      await user.type(screen.getByLabelText("Username"), "cand_sched");
      await user.type(screen.getByLabelText("Password"), "StrongPass123!");
      await user.click(screen.getByRole("button", { name: "Sign in" }));

      await user.click(await screen.findByRole("link", { name: "Practice interviews" }));
      const scheduleInput = await screen.findByLabelText("Schedule for later (optional)");
      const generateBtn = screen.getByRole("button", { name: "Generate interview" });
      await waitFor(() => expect(generateBtn).toBeEnabled());
      await user.selectOptions(screen.getByLabelText("Resume"), "1");

      fireEvent.change(scheduleInput, { target: { value: "2020-01-01T10:00" } });
      await user.click(generateBtn);
      expect(
        await screen.findByText("Scheduled date and time must be in the future."),
      ).toBeInTheDocument();
      expect(generatePayloads).toHaveLength(0);

      fireEvent.change(scheduleInput, { target: { value: "2099-06-15T14:30" } });
      await user.click(screen.getByRole("button", { name: "Generate interview" }));

      await waitFor(() => expect(generatePayloads).toHaveLength(1));
      expect(generatePayloads[0].scheduled_at).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/);
      expect(await screen.findByText(/Scheduled:/)).toBeInTheDocument();

      await user.click(screen.getByRole("tab", { name: /Your sessions/i }));
      expect(await screen.findByText(/Scheduled:/)).toBeInTheDocument();
    } finally {
      globalThis.fetch = prevFetch;
    }
  });
});
