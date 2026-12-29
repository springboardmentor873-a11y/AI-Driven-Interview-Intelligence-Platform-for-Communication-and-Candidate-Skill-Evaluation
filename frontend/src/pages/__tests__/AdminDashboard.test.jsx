import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminDashboard from "../AdminDashboard";
import { adminApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  adminApi: {
    getStats: vi.fn(),
    getAnalytics: vi.fn(),
  },
}));

describe("AdminDashboard — Dedicated Platform Governance & Analytics View", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders distinct KPI stats, pending recruiter summary link, activity chart, and omits user CRUD table", async () => {
    adminApi.getStats.mockResolvedValue({
      data: { total_users: 12, active_users: 11, suspended_users: 1, admins_count: 2 },
    });
    adminApi.getAnalytics.mockResolvedValue({
      data: {
        user_metrics: {
          total_users: 12,
          active_users: 11,
          suspended_users: 1,
          candidates_count: 8,
          recruiters_count: 2,
          admins_count: 2,
          pending_recruiter_requests: 1,
          recent_signups_7d: 3,
        },
        interview_metrics: {
          total_interviews: 18,
          completed_interviews: 15,
          in_progress_interviews: 3,
          evaluated_interviews: 14,
          complete_assessments_count: 8,
          partial_assessments_count: 6,
          failed_evaluations: 1,
          average_platform_score: 79.4,
        },
        resume_metrics: {
          total_resumes: 10,
          parsed_resumes: 9,
          failed_or_ocr_resumes: 1,
        },
        pending_recruiters: [
          {
            id: "u-pending-1",
            full_name: "Rohan Recruiter",
            email: "rohan@company.com",
            recruiter_requested_at: "2026-12-22T12:00:00Z",
          },
        ],
        activity_trends: [
          { date: "2026-12-21", new_users: 1, interviews_started: 2, interviews_completed: 2 },
          { date: "2026-12-22", new_users: 2, interviews_started: 4, interviews_completed: 3 },
        ],
        category_distribution: [
          { name: "Technical", total_sessions: 12, completed_sessions: 10, average_score: 80 },
        ],
        difficulty_distribution: [{ name: "Intermediate", total_sessions: 10 }],
      },
    });

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    );

    await screen.findByText("79.4%");
    expect(screen.getByText("Administrators")).toBeInTheDocument();
    expect(screen.getByText("11 active • 1 suspended")).toBeInTheDocument();

    // Pending summary navigates cleanly to /admin/users approval controls
    const summaryPanel = screen.getByTestId("pending-recruiters-summary-panel");
    expect(summaryPanel).toHaveTextContent("Rohan Recruiter");
    const approvalsLink = screen.getByRole("link", { name: /Open Approval Controls/i });
    expect(approvalsLink).toHaveAttribute("href", "/admin/users?pending=pending");

    expect(
      screen.getByRole("img", { name: /Daily platform signups and interview activity chart/i })
    ).toBeInTheDocument();

    // User Management CRUD directory is NOT duplicated inside AdminDashboard
    expect(screen.queryByTestId("admin-users-table-panel")).not.toBeInTheDocument();
    expect(screen.queryByPlaceholderText(/Search user by name or email/i)).not.toBeInTheDocument();
  });

  it("queries /admin/analytics on activity window change", async () => {
    adminApi.getStats.mockResolvedValue({ data: {} });
    adminApi.getAnalytics.mockResolvedValue({
      data: {
        user_metrics: { pending_recruiter_requests: 0 },
        interview_metrics: {},
        resume_metrics: {},
        pending_recruiters: [],
        activity_trends: [],
        category_distribution: [],
        difficulty_distribution: [],
      },
    });

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    );

    await waitFor(() => expect(adminApi.getAnalytics).toHaveBeenCalledWith({ days: 14 }));

    fireEvent.change(screen.getByLabelText("Activity window days"), {
      target: { value: "30" },
    });
    await waitFor(() => expect(adminApi.getAnalytics).toHaveBeenCalledWith({ days: 30 }));
  });

  it("shows explicit error state without misleading zero KPIs when analytics API fails", async () => {
    adminApi.getStats.mockRejectedValueOnce(new Error("Platform analytics service unavailable."));
    adminApi.getAnalytics.mockRejectedValueOnce(new Error("Platform analytics service unavailable."));

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    );

    await screen.findByTestId("admin-dashboard-error");
    expect(screen.getByText(/Platform analytics service unavailable/i)).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(4);
    expect(screen.getByText(/Unable to load pending recruiter requests right now/i)).toBeInTheDocument();
  });
});
