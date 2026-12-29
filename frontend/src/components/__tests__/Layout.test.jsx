import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Layout from "../Layout";

let mockAuthState = null;

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => mockAuthState,
}));

vi.mock("../NotificationBell", () => ({
  default: () => <div data-testid="mock-notification-bell" />,
}));

describe("Layout — Workspace Switching, Navigation & Clean Client-Facing Shell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it.each([
    {
      label: "Candidate",
      path: "/app",
      primaryRole: "candidate",
      roles: ["candidate"],
      isCandidate: true,
      isRecruiter: false,
      isAdmin: false,
      section: "Candidate Workspace",
      expectedTitle: "Dashboard",
    },
    {
      label: "Recruiter",
      path: "/recruiter",
      primaryRole: "recruiter",
      roles: ["candidate", "recruiter"],
      isCandidate: true,
      isRecruiter: true,
      isAdmin: false,
      section: "Recruiter Workspace",
      expectedTitle: "Recruiter Overview",
    },
    {
      label: "Admin",
      path: "/admin/users",
      primaryRole: "admin",
      roles: ["admin"],
      isCandidate: false,
      isRecruiter: false,
      isAdmin: true,
      section: "Administrative Console",
      expectedTitle: "User Management",
    },
    {
      label: "Profile",
      path: "/profile",
      primaryRole: "admin",
      roles: ["admin"],
      isCandidate: false,
      isRecruiter: false,
      isAdmin: true,
      section: "Account Settings",
      expectedTitle: "Profile & Settings",
    },
  ])("renders $label navigation with accurate breadcrumbs and zero demo banners", async (cfg) => {
    mockAuthState = {
      user: {
        full_name: `${cfg.label} User`,
        email: `${cfg.label.toLowerCase()}@example.com`,
      },
      logout: vi.fn(),
      roles: cfg.roles,
      isCandidate: cfg.isCandidate,
      isRecruiter: cfg.isRecruiter,
      isAdmin: cfg.isAdmin,
      primaryRole: cfg.primaryRole,
    };

    render(
      <MemoryRouter initialEntries={[cfg.path]}>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route path="app" element={<div>Workspace Body</div>} />
            <Route path="recruiter" element={<div>Workspace Body</div>} />
            <Route path="admin/users" element={<div>Workspace Body</div>} />
            <Route path="profile" element={<div>Workspace Body</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText("Workspace Body")).toBeInTheDocument();
    expect(screen.getAllByText(cfg.section).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(cfg.expectedTitle).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Demo environment/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Academic Demonstration/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Fictional, non-personal/i)).not.toBeInTheDocument();
  });

  it("switches admin cleanly between Admin, Recruiter, and Candidate Practice views without modifying roles", async () => {
    mockAuthState = {
      user: { full_name: "Admin Lead", email: "admin@example.com" },
      logout: vi.fn(),
      roles: ["admin"],
      isCandidate: false,
      isRecruiter: false,
      isAdmin: true,
      primaryRole: "admin",
    };

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route path="admin" element={<div>Admin Home</div>} />
            <Route path="admin/users" element={<div>Admin Users Page</div>} />
            <Route path="recruiter" element={<div>Recruiter View Page</div>} />
            <Route path="app" element={<div>Candidate Practice Page</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    await screen.findByText("Admin Home");

    // Admin sidebar has distinct User Management link & Recruiter View switcher
    fireEvent.click(screen.getByRole("link", { name: /User Management/i }));
    await screen.findByText("Admin Users Page");

    fireEvent.click(screen.getByRole("link", { name: /Go to Recruiter View/i }));
    await screen.findByText("Recruiter View Page");

    fireEvent.click(screen.getByRole("link", { name: /Candidate Practice/i }));
    await screen.findByText("Candidate Practice Page");

    // Roles remain unchanged throughout navigation
    expect(mockAuthState.roles).toEqual(["admin"]);
  });

  it("does not present Candidate Practice to a recruiter-only user lacking candidate role", async () => {
    mockAuthState = {
      user: { full_name: "Strict Recruiter", email: "rec@example.com" },
      logout: vi.fn(),
      roles: ["recruiter"],
      isCandidate: false,
      isRecruiter: true,
      isAdmin: false,
      primaryRole: "recruiter",
    };

    render(
      <MemoryRouter initialEntries={["/recruiter"]}>
        <Routes>
          <Route path="/recruiter" element={<Layout />}>
            <Route index element={<div>Recruiter Only Home</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    await screen.findByText("Recruiter Only Home");
    expect(screen.queryByRole("link", { name: /Candidate Practice/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Go to Admin View/i })).not.toBeInTheDocument();
  });

  it("triggers logout cleanly across workspaces", async () => {
    const logoutMock = vi.fn().mockResolvedValue(undefined);
    mockAuthState = {
      user: { full_name: "Admin Lead", email: "admin@example.com" },
      logout: logoutMock,
      roles: ["admin"],
      isCandidate: false,
      isRecruiter: false,
      isAdmin: true,
      primaryRole: "admin",
    };

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route path="admin" element={<div>Admin View</div>} />
            <Route path="workspace" element={<div>Workspace Selector</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    fireEvent.click(await screen.findByTitle("Sign out"));
    await waitFor(() => expect(logoutMock).toHaveBeenCalledTimes(1));
  });
});
