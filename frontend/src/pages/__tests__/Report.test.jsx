import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Report from "../Report";
import { candidateApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  candidateApi: {
    getInterview: vi.fn(),
    getInterviews: vi.fn(),
    evaluateInterview: vi.fn(),
    downloadInterviewReportPdf: vi.fn(),
  },
}));

const COMPLETE_SESSION = {
  id: "969217f6-1111-2222-3333-444455556666",
  job_role: "Full Stack Developer",
  category: "Technical",
  difficulty: "Intermediate",
  question_count: 1,
  duration_seconds: 95,
  status: "completed",
  score: 84,
  created_at: "2026-12-14T10:00:00Z",
  questions: [
    {
      id: "q1",
      question_text: "Explain cache invalidation with Redis.",
      category: "Technical",
      related_skill_or_topic: "Caching",
    },
  ],
  responses: [
    {
      question_order: 1,
      question: "Explain cache invalidation with Redis.",
      answer: "Typed note: Use TTL with pub/sub invalidation.",
      audio_transcript: "Um, we pair TTL expiration with event-driven cache busting.",
      audio_duration_seconds: 20,
      transcription_status: "completed",
    },
  ],
  speech_metrics: {
    status: "completed",
    transcribed_question_count: 1,
    total_spoken_words: 42,
    total_audio_duration_seconds: 20,
    total_fillers: 1,
    filler_rate_percent: 2.38,
    per_filler_counts: { um: 1 },
    average_wpm: 126.0,
    average_clarity_score: 85,
    average_grammar_score: 88,
    average_completeness_score: 82,
    grammar_observations: ["Clean sentence mechanics with minor opening hesitation."],
    pronunciation_status: "unavailable",
    per_question: {
      "0": {
        transcription_status: "completed",
        filler_analysis: { total_fillers: 1 },
        speaking_pace: { wpm: 126.0 },
      },
    },
  },
  vision_metrics: {
    status: "completed",
    analysis_engine: "mediapipe_face_landmarker",
    total_frames: 5,
    valid_observation_frames: 5,
    face_detected_frames: 5,
    face_visibility_percentage: 100.0,
    eye_contact_percentage: 86.0,
    facial_engagement_score: 84,
    expression_counts: { attentive_neutral: 3, smiling_engaged: 2 },
    dominant_observable_expression: "attentive_neutral",
    poor_lighting_frames: 0,
    multiple_face_frames: 0,
    observation_note:
      "Metrics reflect indicative visual presentation signals only and do not infer internal emotions, honesty, or personality traits.",
  },
  evaluation: {
    overall_score: 84,
    rating_label: "Good",
    technical_proficiency: 82,
    communication_and_clarity: 85,
    problem_solving: 80,
    relevance_and_depth: 84,
    summary: "Strong understanding of distributed caching strategies.",
    ai_provider: "google_gemini",
    key_strengths: ["Clear architectural breakdown."],
    key_gaps: ["Mention cache stampede locks."],
    recommended_topics: ["Cache Stampede Prevention"],
    next_steps: ["Practice high-concurrency design scenarios."],
    pillar_scores: {
      communication: 85,
      confidence: 83,
      technical_relevance: 83,
      professionalism: 87,
    },
    scoring_breakdown: {
      nominal_weights: {
        communication: 0.3,
        confidence: 0.25,
        technical_relevance: 0.3,
        professionalism: 0.15,
      },
      effective_weights: {
        communication: 0.3,
        confidence: 0.25,
        technical_relevance: 0.3,
        professionalism: 0.15,
      },
      available_weight_coverage: 1.0,
      is_complete_assessment: true,
      assessment_completeness: "complete",
      calculation_method:
        "Weighted sum across all 4 pillars: (Communication x 0.30) + (Confidence x 0.25) + (Technical Relevance x 0.30) + (Professionalism x 0.15).",
    },
    monitoring_feedback: {
      communication_strengths: ["Controlled conversational pace (126.0 WPM)."],
      filler_word_observations: "Low hesitation filler frequency (2.38% across 42 words).",
      speaking_pace_feedback: "Average speaking pace of 126.0 WPM falls within the ideal 100–160 WPM window.",
      eye_contact_observations: "Consistent camera eye-contact alignment across 86.0% of valid frames.",
      facial_engagement_observations: "Observable presentation score 84/100; most frequent visual state: 'attentive neutral'.",
      pronunciation_note: "Phoneme-level pronunciation scoring is unavailable with the configured speech service.",
    },
    question_evaluations: [
      {
        question_order: 1,
        question: "Explain cache invalidation with Redis.",
        category: "Technical",
        submitted_answer: "Typed note: Use TTL with pub/sub invalidation.",
        audio_transcript: "Um, we pair TTL expiration with event-driven cache busting.",
        status: "answered",
        score: 8,
        what_went_well: "Identified TTL and pub/sub patterns.",
        areas_for_improvement: "Elaborate on probabilistic early expiration.",
        suggestions: "Add a failover cache strategy.",
        sample_strong_answer: "Combine short TTLs with CDC events and Redlock stampede guards.",
      },
    ],
  },
};

function renderReport(url = "/app/report?id=969217f6-1111-2222-3333-444455556666") {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/app/report" element={<Report />} />
      </Routes>
    </MemoryRouter>
  );
}

describe("Report Page — Milestone 3 Weighted Assessment & Multimodal Insights", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders complete 4-pillar assessment, speech insights, vision insights, and separate answers", async () => {
    candidateApi.getInterview.mockResolvedValue({ data: structuredClone(COMPLETE_SESSION) });
    renderReport();

    await screen.findByTestId("four-pillar-breakdown");
    expect(screen.getByText(/Full Stack Developer – Interview Assessment/i)).toBeInTheDocument();
    expect(screen.getByText(/Complete Assessment \(100%\)/i)).toBeInTheDocument();
    expect(screen.getByText("84")).toBeInTheDocument();
    expect(screen.getByText("Good")).toBeInTheDocument();

    // 4 pillars + nominal weights
    const pillarBox = screen.getByTestId("four-pillar-breakdown");
    expect(pillarBox).toHaveTextContent("Communication");
    expect(pillarBox).toHaveTextContent("Confidence");
    expect(pillarBox).toHaveTextContent("Technical Relevance");
    expect(pillarBox).toHaveTextContent("Professionalism");
    expect(pillarBox).toHaveTextContent("100% Weight Coverage");

    // Speech insights
    const speechPanel = screen.getByTestId("speech-insights-panel");
    expect(speechPanel).toHaveTextContent("126 WPM");
    expect(speechPanel).toHaveTextContent("1 (2.38%)");
    expect(speechPanel).toHaveTextContent("Unavailable"); // Pronunciation

    // Vision insights + non-psychological disclaimer
    const visionPanel = screen.getByTestId("vision-insights-panel");
    expect(visionPanel).toHaveTextContent("100%");
    expect(visionPanel).toHaveTextContent("86%");
    expect(visionPanel).toHaveTextContent("5 / 5");
    expect(visionPanel).toHaveTextContent("Attentive neutral (3)");
    expect(visionPanel).toHaveTextContent(/do not infer internal emotions, honesty, or personality/i);

    // Typed answer and spoken transcript kept separate
    expect(screen.getByText("Typed note: Use TTL with pub/sub invalidation.")).toBeInTheDocument();
    expect(screen.getByText("Um, we pair TTL expiration with event-driven cache busting.")).toBeInTheDocument();
    // Never expose internal UUID
    expect(document.body.textContent).not.toContain("969217f6");
  });

  it("renders incomplete assessment cleanly with renormalized weights and unavailable confidence", async () => {
    const partial = structuredClone(COMPLETE_SESSION);
    partial.speech_metrics = null;
    partial.vision_metrics = null;
    partial.responses[0].audio_transcript = null;
    partial.score = 81;
    partial.evaluation.overall_score = 81;
    partial.evaluation.pillar_scores.confidence = null;
    partial.evaluation.scoring_breakdown = {
      nominal_weights: { communication: 0.3, confidence: 0.25, technical_relevance: 0.3, professionalism: 0.15 },
      effective_weights: { communication: 0.4, confidence: 0.0, technical_relevance: 0.4, professionalism: 0.2 },
      available_weight_coverage: 0.75,
      is_complete_assessment: false,
      assessment_completeness: "partial_written_only",
      calculation_method:
        "Incomplete assessment (75% nominal weight coverage). Confidence unavailable without audio/video observations; renormalized over available pillars.",
    };
    partial.evaluation.monitoring_feedback = {
      filler_word_observations: "Unavailable — no spoken audio responses were recorded for this session.",
      speaking_pace_feedback: "Unavailable — speaking pace requires recorded audio responses.",
      eye_contact_observations: "Unavailable — camera monitoring was not enabled or no valid frames were captured.",
      facial_engagement_observations: "Unavailable — no facial engagement observations recorded.",
    };

    candidateApi.getInterview.mockResolvedValue({ data: partial });
    renderReport();

    await screen.findByTestId("four-pillar-breakdown");
    expect(screen.getByText(/Incomplete Assessment \(75% coverage\)/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Effective 40%/i)).toHaveLength(2);
    expect(screen.getByText(/Effective 20%/i)).toBeInTheDocument();
    expect(screen.getByText(/Excluded \(Unavailable\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Not measured \(never scored as zero\)/i)).toBeInTheDocument();
    expect(screen.getByTestId("scoring-transparency-note")).toHaveTextContent(
      /Weight Renormalization Applied/i
    );
    expect(screen.getByTestId("speech-insights-panel")).toHaveTextContent("Unavailable");
    expect(screen.getByTestId("vision-insights-panel")).toHaveTextContent("0 / 0");
  });

  it("preserves Not Assessed behavior on zero-answer submissions", async () => {
    const zeroSession = structuredClone(COMPLETE_SESSION);
    zeroSession.responses = [{ question_order: 1, question: "Q1", answer: "", audio_transcript: null }];
    zeroSession.speech_metrics = null;
    zeroSession.vision_metrics = null;
    zeroSession.score = null;
    zeroSession.evaluation = { overall_score: null, rating_label: "Not assessed", question_evaluations: [] };

    candidateApi.getInterview.mockResolvedValue({ data: zeroSession });
    renderReport();

    await screen.findByText(/Your interview was submitted without any answers/i);
    expect(screen.getByText("Not assessed")).toBeInTheDocument();
    expect(screen.getByText("no score")).toBeInTheDocument();
    expect(screen.queryByTestId("four-pillar-breakdown")).not.toBeInTheDocument();
  });

  it("hides unsupported eye-contact and expression metrics under degraded vision fallback", async () => {
    const degraded = structuredClone(COMPLETE_SESSION);
    degraded.vision_metrics = {
      status: "insufficient_observations",
      analysis_engine: "opencv_haar_fallback",
      total_frames: 4,
      valid_observation_frames: 0,
      face_detected_frames: 4,
      face_visibility_percentage: 100.0,
      poor_lighting_frames: 1,
      eye_contact_percentage: 99.0, // Should NOT be displayed if engine is haar fallback
      expression_counts: { smiling_engaged: 4 },
    };

    candidateApi.getInterview.mockResolvedValue({ data: degraded });
    renderReport();

    const visionPanel = await screen.findByTestId("vision-insights-panel");
    expect(visionPanel).toHaveTextContent("Basic camera framing checks were recorded");
    expect(visionPanel).not.toHaveTextContent("99%");
    expect(visionPanel).not.toHaveTextContent("Smiling / engaged");
  });

  it("treats spoken-only response (no typed answer) as answered rather than zero-answer", async () => {
    const spokenOnly = structuredClone(COMPLETE_SESSION);
    spokenOnly.responses[0].answer = "";
    spokenOnly.evaluation.question_evaluations[0].submitted_answer = "";
    candidateApi.getInterview.mockResolvedValue({ data: spokenOnly });

    renderReport();
    await screen.findByTestId("four-pillar-breakdown");
    expect(screen.queryByText(/submitted without any answers/i)).not.toBeInTheDocument();
    expect(screen.getByText("Um, we pair TTL expiration with event-driven cache busting.")).toBeInTheDocument();
  });

  it("supports printing and exports weighted pillars, coverage, and multimodal insights without UUIDs", async () => {
    candidateApi.getInterview.mockResolvedValue({ data: structuredClone(COMPLETE_SESSION) });

    let capturedBlobText = "";
    const origBlob = global.Blob;
    global.Blob = class MockBlob extends origBlob {
      constructor(parts, opts) {
        super(parts, opts);
        capturedBlobText = parts.join("");
      }
    };
    global.URL.createObjectURL = vi.fn(() => "blob:mock-report");
    global.URL.revokeObjectURL = vi.fn();
    const clickSpy = vi.fn();
    const origCreate = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag) => {
      const el = origCreate(tag);
      if (tag === "a") el.click = clickSpy;
      return el;
    });
    window.print = vi.fn();

    renderReport();
    await screen.findByTestId("four-pillar-breakdown");

    fireEvent.click(screen.getByRole("button", { name: /Print/i }));
    expect(window.print).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: /Export Summary/i }));
    await waitFor(() => expect(clickSpy).toHaveBeenCalledTimes(1));

    expect(capturedBlobText).toContain("FOUR-PILLAR SCORE BREAKDOWN:");
    expect(capturedBlobText).toContain("Communication (Nominal 30%");
    expect(capturedBlobText).toContain("Confidence (Nominal 25%");
    expect(capturedBlobText).toContain("Speaking Pace: 126 WPM");
    expect(capturedBlobText).toContain("Eye-Contact Alignment: 86%");
    expect(capturedBlobText).toContain("[Typed Response]:");
    expect(capturedBlobText).toContain("[Spoken Transcript]:");
    expect(capturedBlobText).not.toContain("969217f6");

    global.Blob = origBlob;
  });

  it("displays clarity, grammar, completeness metrics and distinguishes AI vs rule-based evaluation", async () => {
    const aiSession = structuredClone(COMPLETE_SESSION);
    candidateApi.getInterview.mockResolvedValue({ data: aiSession });
    const { unmount } = renderReport();

    const speechPanel = await screen.findByTestId("speech-insights-panel");
    expect(speechPanel).toHaveTextContent("85/100");
    expect(speechPanel).toHaveTextContent("88/100");
    expect(speechPanel).toHaveTextContent("82/100");
    expect(speechPanel).toHaveTextContent("Clean sentence mechanics with minor opening hesitation.");
    expect(screen.getByText("AI-assisted evaluation")).toBeInTheDocument();
    unmount();

    const fallbackSession = structuredClone(COMPLETE_SESSION);
    fallbackSession.evaluation.ai_provider = "rule_based_fallback";
    candidateApi.getInterview.mockResolvedValue({ data: fallbackSession });
    renderReport();

    await screen.findByTestId("four-pillar-breakdown");
    expect(screen.getByText("Rule-based baseline evaluation (automated backup)")).toBeInTheDocument();
  });

  it("downloads formatted A4 PDF report via backend endpoint", async () => {
    candidateApi.getInterview.mockResolvedValue({ data: structuredClone(COMPLETE_SESSION) });
    const fakePdfBlob = new Blob(["%PDF-1.4 mock"], { type: "application/pdf" });
    candidateApi.downloadInterviewReportPdf.mockResolvedValue({
      data: fakePdfBlob,
      headers: { "content-disposition": 'attachment; filename="smarthire-full-stack-developer-assessment-2026-12-14.pdf"' },
    });
    URL.createObjectURL = vi.fn(() => "blob:mock-pdf");
    URL.revokeObjectURL = vi.fn();
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    renderReport();
    await screen.findByTestId("four-pillar-breakdown");

    fireEvent.click(screen.getByRole("button", { name: /Download PDF/i }));
    await waitFor(() =>
      expect(candidateApi.downloadInterviewReportPdf).toHaveBeenCalledWith(COMPLETE_SESSION.id)
    );
    await waitFor(() => expect(clickSpy).toHaveBeenCalledTimes(1));
  });
});
