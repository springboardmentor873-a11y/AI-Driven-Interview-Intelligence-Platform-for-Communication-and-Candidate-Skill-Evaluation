import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Profile from "../Profile";
import { authApi } from "../../lib/api";

let mockUserState = null;
const mockLinkGoogleAccount = vi.fn();
const mockChangePassword = vi.fn();
const mockLogout = vi.fn();

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    user: mockUserState,
    logout: mockLogout,
    changePassword: mockChangePassword,
    linkGoogleAccount: mockLinkGoogleAccount,
  }),
}));

vi.mock("../../lib/api", () => ({
  authApi: {
    getPublicConfig: vi.fn(),
  },
}));

describe("Profile — Ownership-Verified Connect Google Account", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUserState = {
      id: "user-123",
      email: "admin.local@example.com",
      full_name: "Platform Admin",
      status: "active",
      email_verified: true,
      roles: ["admin"],
      auth_provider: "local",
      created_at: "2026-12-01T00:00:00Z",
    };
  });

  it("requires current password and links Google account cleanly without exposing sensitive IDs", async () => {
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
        google_client_id: "7968-profile.apps.googleusercontent.com",
      },
    });
    mockLinkGoogleAccount.mockImplementation(async () => {
      mockUserState = { ...mockUserState, auth_provider: "google+local" };
      return mockUserState;
    });

    const { rerender } = render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    const panel = await screen.findByTestId("connected-google-panel");
    expect(panel).toHaveTextContent("Not Connected");
    expect(screen.getByText("Admin")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Connect Google Account/i }));

    await waitFor(() => {
      expect(mockInit).toHaveBeenCalledWith(
        expect.objectContaining({ client_id: "7968-profile.apps.googleusercontent.com" })
      );
      expect(mockRender).toHaveBeenCalled();
    });

    // Attempting Google callback without entering current password is blocked client-side
    await act(async () => {
      await capturedCallback({ credential: "mock-google-jwt-credential" });
    });
    expect(mockLinkGoogleAccount).not.toHaveBeenCalled();
    expect(
      screen.getByText(/Please enter your current password before connecting your Google account/i)
    ).toBeInTheDocument();

    // Entering current password and completing Google callback links via POST /auth/google/link
    fireEvent.change(screen.getByLabelText("Current Password", { selector: "#connect-google-password" }), {
      target: { value: "AdminStrongPassword123!" },
    });

    await act(async () => {
      await capturedCallback({ credential: "mock-google-jwt-credential" });
    });

    expect(mockLinkGoogleAccount).toHaveBeenCalledWith(
      "mock-google-jwt-credential",
      "AdminStrongPassword123!"
    );

    rerender(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    await screen.findByText(/Google account connected\./i);
    expect(screen.getByTestId("connected-google-panel")).toHaveTextContent("Google Connected");
    expect(document.body.textContent).not.toContain("google-sub-");
    delete window.google;
  });

  it("displays clear conflict or wrong-password errors without losing verification state", async () => {
    let capturedCallback = null;
    window.google = {
      accounts: {
        id: {
          initialize: vi.fn(({ callback }) => {
            capturedCallback = callback;
          }),
          renderButton: vi.fn(),
        },
      },
    };

    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: true,
        google_client_id: "7968-profile.apps.googleusercontent.com",
      },
    });
    mockLinkGoogleAccount.mockRejectedValueOnce(new Error("The current password is incorrect."));

    render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    await screen.findByRole("button", { name: /Connect Google Account/i });
    fireEvent.click(screen.getByRole("button", { name: /Connect Google Account/i }));

    await waitFor(() => expect(capturedCallback).not.toBeNull());

    fireEvent.change(screen.getByLabelText("Current Password", { selector: "#connect-google-password" }), {
      target: { value: "WrongPass123!" },
    });

    await act(async () => {
      await capturedCallback({ credential: "mock-google-jwt-credential" });
    });

    await screen.findByText("The current password is incorrect.");
    expect(screen.getByTestId("connected-google-panel")).toHaveTextContent("Not Connected");
    delete window.google;
  });

  it("shows unavailable state when Google Sign-In is not configured on backend", async () => {
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: false,
        google_client_id: null,
      },
    });

    render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    await screen.findByText(/Google Sign-In is not configured on this server/i);
    expect(screen.queryByRole("button", { name: /Connect Google Account/i })).not.toBeInTheDocument();
  });

  it("shows Google Connected status for already-linked google and google+local accounts", async () => {
    mockUserState = {
      ...mockUserState,
      roles: ["candidate", "recruiter"],
      auth_provider: "google+local",
    };
    authApi.getPublicConfig.mockResolvedValue({
      data: {
        app_name: "SmartHire AI",
        google_auth_enabled: true,
        google_client_id: "7968-profile.apps.googleusercontent.com",
      },
    });

    render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    const panel = await screen.findByTestId("connected-google-panel");
    expect(panel).toHaveTextContent("Google Connected");
    expect(screen.getByText(/either Google Sign-In or your email and password/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Connect Google Account/i })).not.toBeInTheDocument();
    expect(screen.getByText("Recruiter")).toBeInTheDocument();
  });
});
