import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Auth from "../Auth";
import { authApi } from "../../lib/api";

const mockLogin = vi.fn();
const mockRegister = vi.fn();
const mockLoginWithGoogle = vi.fn();

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    user: null,
    login: mockLogin,
    register: mockRegister,
    loginWithGoogle: mockLoginWithGoogle,
    requestPasswordReset: vi.fn(),
    defaultDashboardPath: "/app",
  }),
}));

vi.mock("../../lib/api", () => ({
  authApi: {
    getPublicConfig: vi.fn(),
  },
}));

describe("Auth — Production Demo Invite Code & Fictional Data Guardrails", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requires invitation code during registration and shows fictional-data notice when demo_mode is active", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: true,
        registration_restricted: true,
        invite_code_required: true,
        registration_open: true,
      },
    });
    mockRegister.mockResolvedValue({ roles: ["candidate"] });

    render(
      <MemoryRouter>
        <Auth mode="register" />
      </MemoryRouter>
    );

    await screen.findByText(/Only fictional, non-personal input data may be used/i);
    const inviteInput = screen.getByLabelText("Invitation Code");
    expect(inviteInput).toBeRequired();

    fireEvent.change(screen.getByPlaceholderText("e.g. Jane Doe"), {
      target: { value: "Alex Sample" },
    });
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "alex@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Minimum 10 characters"), {
      target: { value: "FictionalPass123!" },
    });
    fireEvent.change(inviteInput, { target: { value: "INVITE-123" } });

    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "Alex Sample",
        "alex@example.com",
        "FictionalPass123!",
        false,
        "INVITE-123"
      );
    });
  });

  it("keeps registration closed when DEMO_INVITE_CODE is not configured while preserving login", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: true,
        registration_restricted: true,
        invite_code_required: true,
        registration_open: false,
      },
    });
    mockLogin.mockResolvedValue({ roles: ["candidate"] });

    render(
      <MemoryRouter>
        <Auth mode="register" />
      </MemoryRouter>
    );

    await screen.findByText(/Only fictional, non-personal input data may be used/i);
    expect(screen.getByRole("button", { name: /Registration Closed/i })).toBeDisabled();
    expect(screen.queryByLabelText("Invitation Code")).not.toBeInTheDocument();

    // Switch to existing-account sign in
    fireEvent.click(screen.getByRole("button", { name: /Sign in/i }));
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "existing@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Enter your password"), {
      target: { value: "ExistingPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("existing@example.com", "ExistingPassword123!");
    });
  });

  it("preserves normal registration without invitation code in local development mode", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: false,
        registration_restricted: false,
        invite_code_required: false,
        registration_open: true,
      },
    });
    mockRegister.mockResolvedValue({ roles: ["candidate"] });

    render(
      <MemoryRouter>
        <Auth mode="register" />
      </MemoryRouter>
    );

    await screen.findByRole("button", { name: /Create Account/i });
    expect(screen.queryByLabelText("Invitation Code")).not.toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("e.g. Jane Doe"), {
      target: { value: "Local Dev" },
    });
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "dev@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Minimum 10 characters"), {
      target: { value: "LocalPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "Local Dev",
        "dev@example.com",
        "LocalPassword123!",
        false,
        undefined
      );
    });
  });
});
