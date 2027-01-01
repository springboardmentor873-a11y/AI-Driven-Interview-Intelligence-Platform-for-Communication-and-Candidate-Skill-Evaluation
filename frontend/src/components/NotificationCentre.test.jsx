import { StrictMode } from "react";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  NotificationBell,
  NotificationHistoryView,
  useNotifications,
} from "./NotificationCentre";

function Harness({ accessToken = "test-token" }) {
  const state = useNotifications(accessToken);
  return (
    <div>
      <NotificationBell
        notifications={state.notifications}
        unreadCount={state.unreadCount}
        loading={state.loading}
        error={state.error}
        markingAll={state.markingAll}
        busyIds={state.busyIds}
        onOpenRefresh={state.refreshNotifications}
        onMarkRead={state.handleMarkRead}
        onMarkAllRead={state.handleMarkAllRead}
        onDismiss={state.handleDismiss}
        onViewAll={() => {}}
        activeNav="overview"
      />
      <NotificationHistoryView
        notifications={state.notifications}
        unreadCount={state.unreadCount}
        loading={state.loading}
        error={state.error}
        feedback={state.feedback}
        markingAll={state.markingAll}
        busyIds={state.busyIds}
        emailRemindersEnabled={state.emailRemindersEnabled}
        savingPreferences={state.savingPreferences}
        onToggleEmailReminders={state.handleToggleEmailReminders}
        onRefresh={state.refreshNotifications}
        onMarkRead={state.handleMarkRead}
        onMarkAllRead={state.handleMarkAllRead}
        onDismiss={state.handleDismiss}
        onBack={() => {}}
      />
    </div>
  );
}

function jsonRes(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("NotificationCentre", () => {
  const prevFetch = globalThis.fetch;

  afterEach(() => {
    cleanup();
    globalThis.fetch = prevFetch;
  });

  it("renders bell badge, opens/closes dropdown, marks individual/all read, and dismisses", async () => {
    const user = userEvent.setup();
    let items = [
      {
        id: 11,
        title: "Assessment results ready: Backend Engineer",
        message: "Overall score: 85.0 (Good).",
        category: "ASSESSMENT",
        is_read: false,
        interview: 5,
        created_at: new Date().toISOString(),
      },
      {
        id: 10,
        title: "Interview completed: Backend Engineer",
        message: "Processing started.",
        category: "INTERVIEW",
        is_read: true,
        interview: 5,
        created_at: new Date(Date.now() - 3600_000).toISOString(),
      },
    ];
    const apiCalls = [];

    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      const method = (options.method || "GET").toUpperCase();
      apiCalls.push({ target, method, body: options.body || null });

      if (target.endsWith("/interviews/notifications/") && method === "GET") {
        return Promise.resolve(jsonRes(items));
      }
      if (target.endsWith("/interviews/notifications/unread-count/") && method === "GET") {
        return Promise.resolve(
          jsonRes({ unread_count: items.filter((n) => !n.is_read).length }),
        );
      }
      if (target.endsWith("/interviews/notifications/read/") && method === "POST") {
        const parsed = options.body ? JSON.parse(options.body) : {};
        if (parsed.notification_id) {
          items = items.map((n) =>
            n.id === parsed.notification_id ? { ...n, is_read: true } : n,
          );
          return Promise.resolve(jsonRes({ marked_read: 1 }));
        }
        items = items.map((n) => ({ ...n, is_read: true }));
        return Promise.resolve(jsonRes({ marked_read: 1 }));
      }
      if (target.endsWith("/interviews/notifications/11/") && method === "DELETE") {
        items = items.filter((n) => n.id !== 11);
        return Promise.resolve(jsonRes({ deleted: true, id: 11 }));
      }
      return Promise.resolve(jsonRes({ detail: "Not found" }, 404));
    });

    render(<Harness />);

    // Bell shows 1 unread badge
    const bellBtn = await screen.findByRole("button", {
      name: "Notifications (1 unread)",
    });
    expect(screen.getByLabelText("1 unread")).toHaveTextContent("1");

    // Open dropdown and close with Escape
    await user.click(bellBtn);
    const dialog = await screen.findByRole("dialog", { name: "Recent notifications" });
    expect(within(dialog).getByText("Assessment results ready: Backend Engineer")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Recent notifications" })).not.toBeInTheDocument();

    // Re-open and close on outside click
    await user.click(bellBtn);
    expect(await screen.findByRole("dialog", { name: "Recent notifications" })).toBeInTheDocument();
    await user.click(document.body);
    expect(screen.queryByRole("dialog", { name: "Recent notifications" })).not.toBeInTheDocument();

    // Mark individual notification as read in history view
    const history = screen.getByRole("region", { name: "Notification history" });
    const markReadBtn = within(history).getByRole("button", { name: "Mark read" });
    await user.click(markReadBtn);

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Notifications" })).toBeInTheDocument(),
    );
    expect(screen.queryByLabelText(/unread/i)).not.toBeInTheDocument();
    expect(screen.getByText("Notification marked as read.")).toBeInTheDocument();

    // Dismiss notification 11
    const dismissButtons = within(history).getAllByRole("button", { name: "Dismiss" });
    await user.click(dismissButtons[0]);
    expect(await screen.findByText("Notification dismissed.")).toBeInTheDocument();
    expect(
      within(history).queryByText("Assessment results ready: Backend Engineer"),
    ).not.toBeInTheDocument();
    expect(apiCalls.some((c) => c.target.endsWith("/interviews/notifications/11/") && c.method === "DELETE")).toBe(true);
  });

  it("handles empty state and API error states gracefully", async () => {
    const user = userEvent.setup();
    let shouldFail = true;

    globalThis.fetch = vi.fn((url) => {
      const target = String(url);
      if (target.endsWith("/interviews/notifications/")) {
        if (shouldFail) {
          return Promise.resolve(jsonRes({ detail: "Server error" }, 500));
        }
        return Promise.resolve(jsonRes([]));
      }
      if (target.endsWith("/interviews/notifications/unread-count/")) {
        return Promise.resolve(jsonRes({ unread_count: 0 }));
      }
      return Promise.resolve(jsonRes({}));
    });

    render(<Harness />);
    expect(await screen.findByText("Server error")).toBeInTheDocument();

    shouldFail = false;
    await user.click(screen.getByRole("button", { name: "Refresh" }));
    expect(
      await screen.findByText(/No notifications yet\./i),
    ).toBeInTheDocument();
  });

  it("supports Mark all read across multiple unread notifications", async () => {
    const user = userEvent.setup();
    const items = [
      { id: 1, title: "Alert 1", message: "Msg 1", category: "ALERT", is_read: false, created_at: new Date().toISOString() },
      { id: 2, title: "Alert 2", message: "Msg 2", category: "ASSESSMENT", is_read: false, created_at: new Date().toISOString() },
    ];
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      if (target.endsWith("/interviews/notifications/")) return Promise.resolve(jsonRes(items));
      if (target.endsWith("/interviews/notifications/unread-count/")) return Promise.resolve(jsonRes({ unread_count: 2 }));
      if (target.endsWith("/interviews/notifications/read/") && options.method === "POST") {
        return Promise.resolve(jsonRes({ marked_read: 2 }));
      }
      return Promise.resolve(jsonRes({}));
    });

    render(<Harness />);
    expect(await screen.findByLabelText("2 unread")).toHaveTextContent("2");

    const history = screen.getByRole("region", { name: "Notification history" });
    await user.click(within(history).getByRole("button", { name: "Mark all read" }));
    expect(await screen.findByText("All notifications marked as read.")).toBeInTheDocument();
    expect(screen.queryByLabelText(/unread/i)).not.toBeInTheDocument();
  });

  it("decrements unreadCount exactly once on unread dismiss and leaves it unchanged on read dismiss under StrictMode", async () => {
    const user = userEvent.setup();
    let items = [
      { id: 21, title: "Unread 1", message: "M1", category: "INTERVIEW", is_read: false, created_at: new Date().toISOString() },
      { id: 22, title: "Unread 2", message: "M2", category: "ASSESSMENT", is_read: false, created_at: new Date().toISOString() },
      { id: 23, title: "Already Read", message: "M3", category: "ALERT", is_read: true, created_at: new Date().toISOString() },
    ];
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      const method = (options.method || "GET").toUpperCase();
      if (target.endsWith("/interviews/notifications/") && method === "GET") {
        return Promise.resolve(jsonRes(items));
      }
      if (target.endsWith("/interviews/notifications/unread-count/") && method === "GET") {
        return Promise.resolve(jsonRes({ unread_count: items.filter((n) => !n.is_read).length }));
      }
      if (target.endsWith("/interviews/notifications/21/") && method === "DELETE") {
        items = items.filter((n) => n.id !== 21);
        return Promise.resolve(jsonRes({ deleted: true, id: 21 }));
      }
      if (target.endsWith("/interviews/notifications/23/") && method === "DELETE") {
        items = items.filter((n) => n.id !== 23);
        return Promise.resolve(jsonRes({ deleted: true, id: 23 }));
      }
      return Promise.resolve(jsonRes({}));
    });

    render(
      <StrictMode>
        <Harness />
      </StrictMode>,
    );

    expect(await screen.findByLabelText("2 unread")).toHaveTextContent("2");
    const history = screen.getByRole("region", { name: "Notification history" });

    // Dismiss unread item 21 -> unreadCount drops from 2 to 1 (not 0)
    const dismissBtns1 = within(history).getAllByRole("button", { name: "Dismiss" });
    await user.click(dismissBtns1[0]);
    expect(await screen.findByText("Notification dismissed.")).toBeInTheDocument();
    expect(screen.getByLabelText("1 unread")).toHaveTextContent("1");

    // Dismiss already-read item 23 -> unreadCount stays at 1
    const dismissBtns2 = within(history).getAllByRole("button", { name: "Dismiss" });
    await user.click(dismissBtns2[1]);
    await waitFor(() =>
      expect(within(history).queryByText("Already Read")).not.toBeInTheDocument(),
    );
    expect(screen.getByLabelText("1 unread")).toHaveTextContent("1");
  });

  it("toggles email reminder preferences", async () => {
    const user = userEvent.setup();
    let enabled = true;
    globalThis.fetch = vi.fn((url, options = {}) => {
      const target = String(url);
      const method = (options.method || "GET").toUpperCase();
      if (target.endsWith("/interviews/notifications/")) return Promise.resolve(jsonRes([]));
      if (target.endsWith("/interviews/notifications/unread-count/")) return Promise.resolve(jsonRes({ unread_count: 0 }));
      if (target.endsWith("/interviews/notifications/preferences/") && method === "GET") {
        return Promise.resolve(jsonRes({ email_reminders_enabled: enabled }));
      }
      if (target.endsWith("/interviews/notifications/preferences/") && method === "PATCH") {
        enabled = JSON.parse(options.body).email_reminders_enabled;
        return Promise.resolve(jsonRes({ email_reminders_enabled: enabled }));
      }
      return Promise.resolve(jsonRes({}));
    });

    render(<Harness />);
    const checkbox = await screen.findByLabelText(/Receive optional reminder emails/i);
    expect(checkbox).toBeChecked();
    await user.click(checkbox);
    expect(await screen.findByText(/Reminder emails disabled/i)).toBeInTheDocument();
    expect(checkbox).not.toBeChecked();
  });
});
