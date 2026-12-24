import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Analytics from "../Analytics";
import { candidateApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  candidateApi: {
    getAnalytics: vi.fn(),
  },
}));

describe("Analytics — Candidate Performance & Readiness Intelligence", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders score progression, four-pillar metrics with Unavailable confidence, speech delivery, and recommendations", async () => {
    candidateApi.getAnalytics.mockResolvedValue({
      data: {
        summary: {
          total_interviews: 3,
          completed_interviews: 2,
          in_progress_interviews: 1,
          evaluated_interviews: 2,
          unevaluated_completed_interviews: 0,
          average_score: 82.5,
          best_score: 88,
          latest_score: 88,
          score_delta_from_previous: 11,
          total_practice_time_seconds: 600,
          average_session_duration_seconds: 200,
          total_questions_answered: 6,
          total_questions_presented: 6,
          complete_assessments_count: 1,
          partial_assessments_count: 1,
          parsed_resumes: 1,
        },
        performance_trends: [
          {
            session_id: "s1",
            date: "2026-12-20T10:00:00Z",
            job_role: "Backend Engineer",
            category: "Technical",
            difficulty: "Intermediate",
            overall_score: 77,
            available_weight_coverage: 0.75,
            is_complete_assessment: false,
            duration_seconds: 240,
          },
          {
            session_id: "s2",
            date: "2026-12-22T10:00:00Z",
            job_role: "Python Developer",
            category: "Technical",
            difficulty: "Advanced",
            overall_score: 88,
            available_weight_coverage: 1.0,
            is_complete_assessment: true,
            duration_seconds: 360,
          },
        ],
        competency_breakdown: [
          { key: "communication", label: "Communication", nominal_weight: 0.3, average_score: 84, best_score: 88, evaluated_count: 2 },
          { key: "confidence", label: "Confidence", nominal_weight: 0.25, average_score: null, best_score: null, evaluated_count: 0 },
          { key: "technical_relevance", label: "Technical Relevance", nominal_weight: 0.3, average_score: 82, best_score: 89, evaluated_count: 2 },
          { key: "professionalism", label: "Professionalism", nominal_weight: 0.15, average_score: 81, best_score: 85, evaluated_count: 2 },
        ],
        skill_performance: [
          { topic: "PostgreSQL Indexing", attempts: 2, average_score_10: 8.5, average_score_pct: 85 },
          { topic: "FastAPI Concurrency", attempts: 1, average_score_10: 6.0, average_score_pct: 60 },
        ],
        category_breakdown: [
          { name: "Technical", completed_sessions: 2, total_sessions: 2, average_score: 82.5 },
        ],
        difficulty_breakdown: [
          { name: "Advanced", completed_sessions: 1, total_sessions: 1, average_score: 88 },
        ],
        speech_trends: {
          sessions_with_speech_count: 1,
          average_wpm: 132.4,
          average_filler_rate_percent: 3.2,
          total_fillers: 4,
          pronunciation_status: "unavailable",
          timeline: [
            {
              session_id: "s2",
              date: "2026-12-22T10:00:00Z",
              job_role: "Python Developer",
              average_wpm: 132.4,
              filler_rate_percent: 3.2,
            },
          ],
        },
        recommendations: [
          {
            title: "Deepen FastAPI Concurrency examples",
            detail: "Practice explaining async task lifecycles and dependency isolation.",
            priority: "high",
            source_basis: "Based on topic average 6.0/10 across 1 prompt",
          },
        ],
      },
    });

    render(
      <MemoryRouter>
        <Analytics />
      </MemoryRouter>
    );

    await screen.findAllByText("82.5%");
    expect(screen.getByText("Communication (30%)")).toBeInTheDocument();
    expect(screen.getByText("84% avg")).toBeInTheDocument();
    expect(screen.getByText("Confidence (25%)")).toBeInTheDocument();
    expect(screen.getAllByText("Unavailable").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("img", { name: /Assessment score progression line chart/i })).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL Indexing")).toBeInTheDocument();
    expect(screen.getByText("132.4 WPM")).toBeInTheDocument();
    expect(screen.getByText("Deepen FastAPI Concurrency examples")).toBeInTheDocument();
    expect(screen.getAllByText(/View Report/i).length).toBeGreaterThanOrEqual(1);
  });

  it("passes selected date range, track, and difficulty filters to backend analytics API", async () => {
    candidateApi.getAnalytics.mockResolvedValue({
      data: {
        summary: { total_interviews: 0 },
        performance_trends: [],
        competency_breakdown: [],
        skill_performance: [],
        category_breakdown: [],
        difficulty_breakdown: [],
        speech_trends: {},
        recommendations: [],
      },
    });

    render(
      <MemoryRouter>
        <Analytics />
      </MemoryRouter>
    );

    await screen.findByText(/Performance analytics will appear here/i);
    expect(candidateApi.getAnalytics).toHaveBeenCalledWith({});

    fireEvent.change(screen.getByLabelText("Date range filter"), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("Track filter"), { target: { value: "Technical" } });
    fireEvent.change(screen.getByLabelText("Difficulty filter"), { target: { value: "Advanced" } });

    await waitFor(() => {
      expect(candidateApi.getAnalytics).toHaveBeenLastCalledWith({
        days: 30,
        category: "Technical",
        difficulty: "Advanced",
      });
    });
  });

  it("displays explicit error alert with Retry without fabricating trend data", async () => {
    candidateApi.getAnalytics
      .mockRejectedValueOnce(new Error("Analytics service temporarily unavailable."))
      .mockResolvedValueOnce({
        data: {
          summary: { total_interviews: 0 },
          performance_trends: [],
          competency_breakdown: [],
          skill_performance: [],
          category_breakdown: [],
          difficulty_breakdown: [],
          speech_trends: {},
          recommendations: [],
        },
      });

    render(
      <MemoryRouter>
        <Analytics />
      </MemoryRouter>
    );

    await screen.findByText(/Analytics service temporarily unavailable/i);
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await screen.findByText(/Performance analytics will appear here/i);
  });
});
