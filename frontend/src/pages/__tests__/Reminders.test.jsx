import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Reminders from "../Reminders";
import { reminderApi } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  reminderApi: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    cancel: vi.fn(),
    remove: vi.fn(),
  },
}));

describe("Reminders — Scheduled Practice Reminders with Timezone Support", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads existing reminders and supports creating, editing, and cancelling reminders", async () => {
    const initialReminder = {
      id: "r1",
      job_role: "Python Developer",
      category: "Technical",
      difficulty: "Intermediate",
      scheduled_for: "2027-01-15T10:00:00Z",
      timezone_name: "Asia/Kolkata",
      notes: "Focus on SQL joins",
      status: "scheduled",
    };

    reminderApi.list.mockResolvedValue({ data: [initialReminder] });
    reminderApi.create.mockResolvedValue({ data: { ...initialReminder, id: "r2" } });
    reminderApi.update.mockResolvedValue({ data: { ...initialReminder, job_role: "Data Engineer" } });
    reminderApi.cancel.mockResolvedValue({ data: { ...initialReminder, status: "cancelled" } });

    render(
      <MemoryRouter>
        <Reminders />
      </MemoryRouter>
    );

    const listBox = await screen.findByTestId("reminders-list");
    expect(within(listBox).getByText("Python Developer")).toBeInTheDocument();
    expect(within(listBox).getByText(/Asia\/Kolkata/i)).toBeInTheDocument();

    // Schedule new reminder in future
    fireEvent.change(screen.getByLabelText("Target Role"), { target: { value: "Cloud Architect" } });
    fireEvent.change(screen.getByLabelText("Timezone"), { target: { value: "UTC" } });
    fireEvent.change(screen.getByLabelText("Date & Time"), {
      target: { value: "2030-05-01T14:30" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Schedule Reminder/i }));

    await waitFor(() => {
      expect(reminderApi.create).toHaveBeenCalledWith(
        expect.objectContaining({
          job_role: "Cloud Architect",
          category: "Technical",
          difficulty: "Intermediate",
          timezone_name: "UTC",
        })
      );
    });

    // Edit existing reminder
    fireEvent.click(screen.getByRole("button", { name: /Edit reminder for Python Developer/i }));
    fireEvent.change(screen.getByLabelText("Target Role"), { target: { value: "Data Engineer" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Changes/i }));

    await waitFor(() => {
      expect(reminderApi.update).toHaveBeenCalledWith(
        "r1",
        expect.objectContaining({ job_role: "Data Engineer" })
      );
    });

    // Cancel reminder
    fireEvent.click(screen.getByRole("button", { name: /Cancel reminder for Python Developer/i }));
    await waitFor(() => expect(reminderApi.cancel).toHaveBeenCalledWith("r1"));
  });

  it("blocks scheduling a reminder in the past with clear validation feedback", async () => {
    reminderApi.list.mockResolvedValue({ data: [] });

    render(
      <MemoryRouter>
        <Reminders />
      </MemoryRouter>
    );

    await screen.findByText(/No reminders scheduled/i);
    fireEvent.change(screen.getByLabelText("Date & Time"), {
      target: { value: "2020-01-01T10:00" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Schedule Reminder/i }));

    await screen.findByText(/Reminder date and time must be in the future/i);
    expect(reminderApi.create).not.toHaveBeenCalled();
  });
});
