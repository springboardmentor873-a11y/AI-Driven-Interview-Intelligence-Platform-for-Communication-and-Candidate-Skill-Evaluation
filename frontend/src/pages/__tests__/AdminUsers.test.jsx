import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminUsers from "../AdminUsers";
import { adminApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  adminApi: {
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
    user: { id: "admin-1", email: "admin@smarthire.test", full_name: "Primary Admin", roles: ["admin"] },
  }),
}));

describe("AdminUsers — Dedicated Registered User Management & Role Governance", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders user directory, supports search, filters, sorting, and confirmation dialogs for sensitive actions", async () => {
    adminApi.getAnalytics.mockResolvedValue({
      data: {
        pending_recruiters: [
          {
            id: "u-cand-1",
            full_name: "Rohan Recruiter",
            email: "rohan@company.com",
            recruiter_requested_at: "2026-12-22T12:00:00Z",
          },
        ],
      },
    });
    adminApi.getUsers.mockResolvedValue({
      data: {
        items: [
          {
            id: "admin-1",
            full_name: "Primary Admin",
            email: "admin@smarthire.test",
            roles: ["admin"],
            auth_provider: "local",
            status: "active",
            created_at: "2026-12-01T00:00:00Z",
          },
          {
            id: "u-cand-1",
            full_name: "Rohan Recruiter",
            email: "rohan@company.com",
            roles: ["candidate"],
            auth_provider: "google",
            status: "active",
            recruiter_approval_requested: true,
            created_at: "2026-12-22T12:00:00Z",
          },
        ],
        total: 2,
      },
    });
    adminApi.grantRole.mockResolvedValue({ data: {} });
    adminApi.dismissRecruiterRequest.mockResolvedValue({ data: {} });
    adminApi.updateStatus.mockResolvedValue({ data: {} });

    render(
      <MemoryRouter initialEntries={["/admin/users"]}>
        <AdminUsers />
      </MemoryRouter>
    );

    const queuePanel = await screen.findByTestId("pending-recruiters-panel");
    expect(queuePanel).toHaveTextContent("Rohan Recruiter");

    // Current active/last admin has protected session row (no self-suspend/delete buttons)
    const tablePanel = screen.getByTestId("admin-users-table-panel");
    expect(tablePanel).toHaveTextContent("Protected active session");
    expect(within(tablePanel).queryByTitle("Revoke admin role")).not.toBeInTheDocument();

    // Approve recruiter request directly
    fireEvent.click(within(queuePanel).getByRole("button", { name: /Approve Recruiter/i }));
    await waitFor(() => {
      expect(adminApi.grantRole).toHaveBeenCalledWith("u-cand-1", "recruiter");
    });

    // Reject recruiter request opens confirmation dialog first
    fireEvent.click(within(queuePanel).getByRole("button", { name: /Reject Request/i }));
    await screen.findByText(/Decline recruiter access request from rohan@company\.com/i);
    fireEvent.click(screen.getByRole("button", { name: /Confirm Dismiss/i }));
    await waitFor(() => {
      expect(adminApi.dismissRecruiterRequest).toHaveBeenCalledWith("u-cand-1");
    });

    // Suspend user requires confirmation dialog
    fireEvent.click(within(tablePanel).getByRole("button", { name: /^Suspend$/i }));
    await screen.findByText(/Suspend rohan@company\.com\?/i);
    fireEvent.click(screen.getByRole("button", { name: /Confirm Suspend/i }));
    await waitFor(() => {
      expect(adminApi.updateStatus).toHaveBeenCalledWith("u-cand-1", "suspended");
    });

    // Search & sort query backend correctly
    fireEvent.change(screen.getByLabelText(/Search users by name or email/i), {
      target: { value: "Rohan" },
    });
    fireEvent.submit(screen.getByLabelText(/Search users by name or email/i).closest("form"));
    await waitFor(() => {
      expect(adminApi.getUsers).toHaveBeenLastCalledWith({
        limit: 15,
        offset: 0,
        sort_by: "recent",
        q: "Rohan",
      });
    });

    fireEvent.change(screen.getByLabelText("Sort users"), { target: { value: "name_asc" } });
    await waitFor(() => {
      expect(adminApi.getUsers).toHaveBeenLastCalledWith(
        expect.objectContaining({ sort_by: "name_asc" })
      );
    });
  });

  it("shows distinct API failure state instead of empty state when user fetch fails", async () => {
    adminApi.getAnalytics.mockResolvedValue({ data: { pending_recruiters: [] } });
    adminApi.getUsers
      .mockRejectedValueOnce(new Error("Could not retrieve user directory."))
      .mockResolvedValueOnce({ data: { items: [], total: 0 } });

    render(
      <MemoryRouter initialEntries={["/admin/users"]}>
        <AdminUsers />
      </MemoryRouter>
    );

    const errBox = await screen.findByTestId("admin-users-error");
    expect(errBox).toHaveTextContent(/Could not retrieve user directory/i);
    expect(screen.queryByText(/No users found/i)).not.toBeInTheDocument();

    fireEvent.click(within(errBox).getByRole("button", { name: /Retry/i }));
    await screen.findByText(/No users found/i);
  });
});
