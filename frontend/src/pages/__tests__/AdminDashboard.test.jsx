import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminDashboard from "../AdminDashboard";
import { adminApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  adminApi: {
    getStats: vi.fn(),
    getAnalytics: vi.fn(),
    getUsers: vi.fn(),
    grantRole: vi.fn(),
    revokeRole: vi.fn(),
    dismissRecruiterRequest: vi.fn(),
    updateStatus: vi.fn(),
    deleteUser: vi.fn(),
  },
}));

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "admin-1", email: "admin@smarthire.test", full_name: "Admin User", roles: ["admin"] },
  }),
}));

describe("AdminDashboard — System Governance, Pending Recruiter Queue & Activity", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.confirm = vi.fn(() => true);
  });

  it("renders platform analytics, activity trend chart, and genuine pending recruiter approval queue", async () => {
    adminApi.getStats.mockResolvedValue({
      data: { total_users: 12, active_users: 11, suspended_users: 1 },
    });
    adminApi.getAnalytics.mockResolvedValue({
      data: {
        user_metrics: {
          total_users: 12,
          active_users: 11,
          suspended_users: 1,
          candidates_count: 9,
          recruiters_count: 2,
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
          average_platform_score: 79.4,
        },
        resume_metrics: {
          total_resumes: 10,
          parsed_resumes: 9,
          failed_resumes: 1,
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
        category_distribution: [{ name: "Technical", total_sessions: 12 }],
        difficulty_distribution: [{ name: "Intermediate", total_sessions: 10 }],
      },
    });
    adminApi.getUsers.mockResolvedValue({
      data: {
        items: [
          {
            id: "u-pending-1",
            full_name: "Rohan Recruiter",
            email: "rohan@company.com",
            roles: ["candidate"],
            status: "active",
            recruiter_approval_requested: true,
            created_at: "2026-12-22T12:00:00Z",
          },
        ],
        total: 1,
      },
    });
    adminApi.grantRole.mockResolvedValue({ data: {} });
    adminApi.dismissRecruiterRequest.mockResolvedValue({ data: {} });

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    );

    await screen.findByText("79.4%");
    const queuePanel = screen.getByTestId("pending-recruiters-panel");
    expect(queuePanel).toHaveTextContent("Rohan Recruiter");
    expect(
      screen.getByRole("img", { name: /Daily platform signups and interview activity chart/i })
    ).toBeInTheDocument();

    // Approve pending recruiter triggers grantRole("u-pending-1", "recruiter")
    fireEvent.click(within(queuePanel).getByRole("button", { name: /Approve Recruiter/i }));
    await waitFor(() => {
      expect(adminApi.grantRole).toHaveBeenCalledWith("u-pending-1", "recruiter");
    });

    // Reject pending recruiter triggers dismissRecruiterRequest("u-pending-1")
    fireEvent.click(within(queuePanel).getByRole("button", { name: /Reject Request/i }));
    await waitFor(() => {
      expect(adminApi.dismissRecruiterRequest).toHaveBeenCalledWith("u-pending-1");
    });
  });

  it("queries /admin/analytics on activity window change and /admin/users with pending_recruiter=true filter", async () => {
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
    adminApi.getUsers.mockResolvedValue({ data: { items: [], total: 0 } });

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

    fireEvent.change(screen.getByLabelText("Filter by recruiter request status"), {
      target: { value: "pending" },
    });
    await waitFor(() => {
      expect(adminApi.getUsers).toHaveBeenLastCalledWith({
        limit: 15,
        offset: 0,
        pending_recruiter: true,
      });
    });
  });
});
