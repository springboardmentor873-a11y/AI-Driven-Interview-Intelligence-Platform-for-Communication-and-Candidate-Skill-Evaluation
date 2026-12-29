import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import RecruiterDashboard from "../RecruiterDashboard";
import { recruiterApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  recruiterApi: {
    getStats: vi.fn(),
    getAnalytics: vi.fn(),
    getCandidates: vi.fn(),
  },
}));

describe("RecruiterDashboard — Candidate Pipeline & Talent Intelligence", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders pool metrics, competency benchmarks, comparable candidates, and privacy disclaimer", async () => {
    recruiterApi.getStats.mockResolvedValue({
      data: { total_candidates: 4, active_candidates: 4, evaluated_interviews: 3 },
    });
    recruiterApi.getAnalytics.mockResolvedValue({
      data: {
        summary: {
          total_candidates: 4,
          active_candidates: 4,
          candidates_with_resumes: 3,
          candidates_with_completed_interviews: 3,
          evaluated_interviews: 3,
          completed_interviews: 3,
          total_interviews: 4,
          average_candidate_score: 81.2,
          highest_candidate_score: 91,
        },
        competency_benchmarks: [
          { key: "communication", label: "Communication", nominal_weight: 0.3, average_score: 80, evaluated_sessions: 3 },
          { key: "confidence", label: "Confidence", nominal_weight: 0.25, average_score: null, evaluated_sessions: 0 },
          { key: "technical_relevance", label: "Technical Relevance", nominal_weight: 0.3, average_score: 84, evaluated_sessions: 3 },
          { key: "professionalism", label: "Professionalism", nominal_weight: 0.15, average_score: 79, evaluated_sessions: 3 },
        ],
        category_breakdown: [
          { name: "Technical", evaluated_sessions: 2, average_score: 86 },
        ],
        difficulty_breakdown: [
          { name: "Advanced", evaluated_sessions: 2, average_score: 86 },
        ],
        candidate_comparisons: [
          {
            candidate_id: "c1",
            full_name: "Priya Sharma",
            email: "priya@example.com",
            evaluated_sessions: 2,
            average_score: 89.5,
            best_score: 91,
            technical_relevance_avg: 92,
            communication_avg: 87,
            has_parsed_resume: true,
          },
        ],
        privacy_notice:
          "Candidate comparison metrics reflect technical relevance and communication only; optional camera cues never generate hiring or rejection decisions.",
      },
    });
    recruiterApi.getCandidates.mockResolvedValue({
      data: {
        items: [
          {
            id: "c1",
            full_name: "Priya Sharma",
            email: "priya@example.com",
            status: "active",
            resume_count: 1,
            interview_count: 2,
            average_score: 89.5,
            created_at: "2026-12-20T09:00:00Z",
          },
        ],
        total: 1,
      },
    });

    render(
      <MemoryRouter>
        <RecruiterDashboard />
      </MemoryRouter>
    );

    await screen.findByText("81.2%");
    expect(screen.getByText("Communication (30%)")).toBeInTheDocument();
    expect(screen.getByText("Confidence (25%)")).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
    expect(screen.getAllByText("Priya Sharma").length).toBeGreaterThanOrEqual(1);
    expect(
      screen.getByText(/optional camera cues never generate hiring or rejection decisions/i)
    ).toBeInTheDocument();
  });

  it("queries backend analytics with selected track, difficulty, and minimum score filters", async () => {
    recruiterApi.getStats.mockResolvedValue({ data: { total_candidates: 0 } });
    recruiterApi.getAnalytics.mockResolvedValue({
      data: {
        summary: { total_candidates: 0, evaluated_interviews: 0 },
        competency_benchmarks: [],
        category_breakdown: [],
        difficulty_breakdown: [],
        candidate_comparisons: [],
      },
    });
    recruiterApi.getCandidates.mockResolvedValue({ data: { items: [], total: 0 } });

    render(
      <MemoryRouter>
        <RecruiterDashboard />
      </MemoryRouter>
    );

    await waitFor(() => expect(recruiterApi.getAnalytics).toHaveBeenCalledWith({}));

    fireEvent.change(screen.getByLabelText("Filter analytics by track"), {
      target: { value: "Technical" },
    });
    fireEvent.change(screen.getByLabelText("Filter analytics by difficulty"), {
      target: { value: "Advanced" },
    });
    fireEvent.change(screen.getByLabelText("Minimum score threshold"), {
      target: { value: "75" },
    });

    await waitFor(() => {
      expect(recruiterApi.getAnalytics).toHaveBeenLastCalledWith({
        category: "Technical",
        difficulty: "Advanced",
        min_score: 75,
      });
    });
  });

  it("shows explicit error message with Retry when recruiter endpoints fail", async () => {
    recruiterApi.getStats.mockRejectedValueOnce(new Error("Recruiter analytics unavailable."));
    recruiterApi.getAnalytics.mockRejectedValueOnce(new Error("Recruiter analytics unavailable."));
    recruiterApi.getCandidates.mockRejectedValueOnce(new Error("Recruiter analytics unavailable."));

    render(
      <MemoryRouter>
        <RecruiterDashboard />
      </MemoryRouter>
    );

    await screen.findByText(/Recruiter analytics unavailable/i);
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(4);
    expect(screen.queryByText(/No candidates registered yet/i)).not.toBeInTheDocument();
  });
});
