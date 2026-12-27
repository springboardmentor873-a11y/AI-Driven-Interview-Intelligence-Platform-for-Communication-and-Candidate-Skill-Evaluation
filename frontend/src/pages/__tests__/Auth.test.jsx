import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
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

describe("Auth — Registration Modes, Error Clearing & Clean Client-Facing UX", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("allows open registration without invitation code or demo banners when demo_mode is active", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: true,
        registration_mode: "open",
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
    expect(screen.queryByText(/Demo workspace/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Academic Demonstration/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Invitation Code")).not.toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("e.g. Jane Doe"), {
      target: { value: "Open User" },
    });
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "openuser@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Minimum 10 characters"), {
      target: { value: "OpenPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "Open User",
        "openuser@example.com",
        "OpenPassword123!",
        false,
        undefined
      );
    });
  });

  it("requires invitation code in invite_only mode", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: true,
        registration_mode: "invite_only",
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

    await screen.findByText(/Invitation code required/i);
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

  it("keeps registration closed in closed mode while preserving existing login", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: true,
        registration_mode: "closed",
        registration_restricted: true,
        invite_code_required: false,
        registration_open: false,
      },
    });
    mockLogin.mockResolvedValue({ roles: ["candidate"] });

    render(
      <MemoryRouter>
        <Auth mode="register" />
      </MemoryRouter>
    );

    await screen.findByText(/New account registration is currently closed/i);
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

  it("clears stale errors when switching modes and shows user-friendly registration validation", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
        demo_mode: false,
        registration_mode: "open",
        registration_restricted: false,
        invite_code_required: false,
        registration_open: true,
      },
    });
    mockLogin.mockRejectedValueOnce(new Error("Invalid email or password."));

    render(
      <MemoryRouter>
        <Auth mode="login" />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "nobody@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Enter your password"), {
      target: { value: "WrongPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await screen.findByText("Invalid email or password.");

    // Switching to register clears login error immediately
    fireEvent.click(screen.getByRole("button", { name: /Create one/i }));
    expect(screen.queryByText("Invalid email or password.")).not.toBeInTheDocument();

    // Short password on register produces friendly error without backend call
    fireEvent.change(screen.getByPlaceholderText("e.g. Jane Doe"), {
      target: { value: "New User" },
    });
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), {
      target: { value: "new@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Minimum 10 characters"), {
      target: { value: "short" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    await screen.findByText("Password must be at least 10 characters long.");
    expect(mockRegister).not.toHaveBeenCalled();

    // Switching back to login clears the registration error
    fireEvent.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(
      screen.queryByText("Password must be at least 10 characters long.")
    ).not.toBeInTheDocument();
  });

  it("initializes Google Identity Services from runtime config and surfaces Google-specific error messages", async () => {
    let capturedCallback = null;
    const mockInit = vi.fn(({ callback }) => {
      capturedCallback = callback;
    });
    const mockRender = vi.fn();
    window.google = {
      accounts: {
        id: {
          initialize: mockInit,
          renderButton: mockRender,
        },
      },
    };

    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: true,
        google_client_id: "7968-runtime.apps.googleusercontent.com",
        demo_mode: true,
        registration_mode: "open",
        registration_restricted: false,
        invite_code_required: false,
        registration_open: true,
      },
    });
    mockLoginWithGoogle.mockRejectedValueOnce(
      new Error("Google Sign-In could not be verified. Please try again or use your email and password.")
    );

    render(
      <MemoryRouter>
        <Auth mode="login" />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(mockInit).toHaveBeenCalledWith(
        expect.objectContaining({ client_id: "7968-runtime.apps.googleusercontent.com" })
      );
      expect(mockRender).toHaveBeenCalled();
    });

    await act(async () => {
      await capturedCallback({ credential: "fake-google-id-token" });
    });

    await screen.findByText(/Google Sign-In could not be verified/i);
    expect(mockLoginWithGoogle).toHaveBeenCalledWith("fake-google-id-token", "");
    delete window.google;
  });
});
