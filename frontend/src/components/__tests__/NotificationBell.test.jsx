import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import NotificationBell from "../NotificationBell";
import { notificationApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  notificationApi: {
    list: vi.fn(),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
  },
}));

describe("NotificationBell — Persistent Alerts & Read State", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("displays unread count badge, unconfigured email notice, and marks single or all notifications read", async () => {
    notificationApi.list.mockResolvedValue({
      data: {
        items: [
          {
            id: "n1",
            kind: "assessment_completed",
            title: "Assessment Ready: Python Developer",
            message: "Your Technical assessment is finalized. Score: 86%.",
            link_url: "/app/report?id=s1",
            is_read: false,
            created_at: "2026-12-24T10:00:00Z",
          },
          {
            id: "n2",
            kind: "interview_reminder",
            title: "Practice Reminder: Backend Engineer",
            message: "Scheduled session due now.",
            link_url: "/app/interview",
            is_read: false,
            created_at: "2026-12-24T09:00:00Z",
          },
        ],
        total: 2,
        unread_count: 2,
        email_delivery_configured: false,
      },
    });
    notificationApi.markRead.mockResolvedValue({ data: { id: "n1", is_read: true } });
    notificationApi.markAllRead.mockResolvedValue({ data: { marked_count: 1 } });

    render(
      <MemoryRouter>
        <NotificationBell isCandidate />
      </MemoryRouter>
    );

    const badge = await screen.findByTestId("notification-unread-badge");
    expect(badge).toHaveTextContent("2");

    fireEvent.click(screen.getByRole("button", { name: /Notifications/i }));

    await screen.findByText("Assessment Ready: Python Developer");
    expect(
      screen.getByText(/External email delivery is currently disabled/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Manage Practice Reminders")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Mark Assessment Ready: Python Developer as read/i }));
    await waitFor(() => expect(notificationApi.markRead).toHaveBeenCalledWith("n1"));
    expect(screen.getByTestId("notification-unread-badge")).toHaveTextContent("1");

    fireEvent.click(screen.getByRole("button", { name: /Mark all read/i }));
    await waitFor(() => expect(notificationApi.markAllRead).toHaveBeenCalledTimes(1));
    expect(screen.queryByTestId("notification-unread-badge")).not.toBeInTheDocument();
  });
});
