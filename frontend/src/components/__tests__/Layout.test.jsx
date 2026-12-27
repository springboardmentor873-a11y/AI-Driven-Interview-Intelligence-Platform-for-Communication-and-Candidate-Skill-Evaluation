import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Layout from "../Layout";

let mockAuthState = null;

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => mockAuthState,
}));

vi.mock("../NotificationBell", () => ({
  default: () => <div data-testid="mock-notification-bell" />,
}));

describe("Layout — Clean Client-Facing Shell Across Roles", () => {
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
    },
    {
      label: "Admin",
      path: "/admin",
      primaryRole: "admin",
      roles: ["admin"],
      isCandidate: false,
      isRecruiter: false,
      isAdmin: true,
      section: "Administrative Console",
    },
  ])("renders $label navigation without any persistent demo workspace banner", async (cfg) => {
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
          <Route path={cfg.path} element={<Layout />}>
            <Route index element={<div>Workspace Body</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText("Workspace Body")).toBeInTheDocument();
    expect(screen.getAllByText(cfg.section).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Demo environment/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Academic Demonstration/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Fictional, non-personal/i)).not.toBeInTheDocument();
  });
});
