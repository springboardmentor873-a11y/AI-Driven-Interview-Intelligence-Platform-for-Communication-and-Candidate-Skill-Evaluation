import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import CandidateDirectory from "../CandidateDirectory";
import { recruiterApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  recruiterApi: {
    getCandidates: vi.fn(),
    getCandidate: vi.fn(),
  },
}));

describe("CandidateDirectory — Recruiter Weighted & Multimodal Candidate View", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("displays candidate weighted pillars, incomplete status, and aggregated speech/vision summaries without raw media", async () => {
    recruiterApi.getCandidates.mockResolvedValue({
      data: {
        items: [
          {
            id: "cand-1",
            full_name: "Alice Candidate",
            email: "alice@example.com",
            status: "active",
            resume_count: 1,
            interview_count: 1,
            average_score: 79,
            created_at: "2026-12-10T12:00:00Z",
          },
        ],
        total: 1,
      },
    });

    recruiterApi.getCandidate.mockResolvedValue({
      data: {
        id: "cand-1",
        full_name: "Alice Candidate",
        email: "alice@example.com",
        status: "active",
        created_at: "2026-12-10T12:00:00Z",
        roles: ["candidate"],
        resumes: [
          {
            id: "res-1",
            filename: "alice_cv.docx",
            file_size: 20480,
            created_at: "2026-12-11T10:00:00Z",
          },
        ],
        interviews: [
          {
            id: "iv-1",
            job_role: "Python Developer",
            category: "Technical",
            difficulty: "Mid-Level",
            question_count: 2,
            duration_seconds: 120,
            score: 79,
            responses: [
              {
                question: "Explain Python GIL.",
                answer: "Serializes bytecode execution per process.",
                audio_transcript: "Um, the GIL ensures one thread executes Python bytecode at a time.",
              },
            ],
            speech_metrics: {
              status: "completed",
              average_wpm: 135.0,
              total_fillers: 1,
              filler_rate_percent: 2.0,
            },
            vision_metrics: {
              status: "insufficient_observations",
              analysis_engine: "mediapipe_face_landmarker",
              total_frames: 2,
              valid_observation_frames: 2,
              eye_contact_percentage: null,
            },
            evaluation: {
              rating_label: "Good",
              pillar_scores: {
                communication: 82,
                confidence: null,
                technical_relevance: 78,
                professionalism: 80,
              },
              scoring_breakdown: {
                available_weight_coverage: 0.75,
                is_complete_assessment: false,
                calculation_method: "Renormalized across available pillars (75% weight coverage).",
              },
            },
          },
        ],
      },
    });

    render(
      <MemoryRouter>
        <CandidateDirectory />
      </MemoryRouter>
    );

    await screen.findByText("Alice Candidate");
    fireEvent.click(screen.getByRole("button", { name: /Inspect Profile/i }));

    const list = await screen.findByTestId("recruiter-interview-list");
    expect(list).toHaveTextContent("Python Developer · Technical Track");
    expect(list).toHaveTextContent("79% · Good");
    expect(list).toHaveTextContent("Incomplete (75% coverage)");
    expect(list).toHaveTextContent("Communication (30%)");
    expect(list).toHaveTextContent("82%");
    expect(list).toHaveTextContent("Confidence (25%)");
    expect(list).toHaveTextContent("Unavailable");
    expect(list).toHaveTextContent("Pace: 135 WPM");
    expect(list).toHaveTextContent("Eye contact: Unavailable · Frames: 2/2 valid");
    expect(list).toHaveTextContent(/not psychological state or honesty/i);
    expect(list).toHaveTextContent("Typed: Serializes bytecode execution per process.");
    expect(list).toHaveTextContent("Spoken: Um, the GIL ensures one thread executes Python bytecode at a time.");
    expect(screen.getByText("DOCX Document")).toBeInTheDocument();
  });

  it("renders clean empty state when recruiter candidate search returns empty", async () => {
    recruiterApi.getCandidates.mockResolvedValue({ data: { items: [], total: 0 } });
    render(
      <MemoryRouter>
        <CandidateDirectory />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/No candidates match your criteria/i)).toBeInTheDocument();
    });
  });

  it("displays explicit error alert with Retry when recruiter candidate directory fetch fails", async () => {
    recruiterApi.getCandidates
      .mockRejectedValueOnce(new Error("Could not load candidate directory."))
      .mockResolvedValueOnce({ data: { items: [], total: 0 } });

    render(
      <MemoryRouter>
        <CandidateDirectory />
      </MemoryRouter>
    );

    await screen.findByText(/Could not load candidate directory/i);
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => {
      expect(screen.getByText(/No candidates match your criteria/i)).toBeInTheDocument();
    });
  });
});
