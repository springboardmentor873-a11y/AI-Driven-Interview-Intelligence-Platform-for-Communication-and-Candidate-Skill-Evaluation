import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import NotificationBell from "../notifications/NotificationBell";
import Button from "../ui/Button";
import SidePanel from "./SidePanel";

function Logo() {
  return (
    <Link to="/" className="order-1 mr-auto flex items-center gap-2 whitespace-nowrap text-xl font-bold text-white">
      <span className="grid grid-cols-2 gap-0.5">
        {[0, 1, 2, 3].map((i) => (
          <i
            key={i}
            className={`h-2.5 w-2.5 rounded-sm ${i === 3 ? "bg-white" : "bg-brand-400"}`}
          />
        ))}
      </span>
      SmartHire AI
    </Link>
  );
}

// The page you are on is highlighted
const linkClass = ({ isActive }) =>
  `whitespace-nowrap rounded-full px-3 py-1.5 transition ${
    isActive ? "bg-white/10 font-semibold text-white" : "text-white/60 hover:text-white"
  }`;

const LINKS = {
  candidate: [
    { to: "/resumes", label: "Resumes" },
    { to: "/interview", label: "Interview" },
    { to: "/analytics", label: "Analytics" },
  ],
  recruiter: [
    { to: "/templates", label: "Templates" },
    { to: "/recruiter/analytics", label: "Analytics" },
  ],
  admin: [
    { to: "/admin/users", label: "Users" },
    { to: "/admin/analytics", label: "Analytics" },
  ],
};

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

    return (
    <>
    <header className="sticky top-0 z-40 border-b border-white/10 bg-ink/75 backdrop-blur-xl">
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:flex-nowrap sm:px-6 sm:py-3.5">
        <Logo />

        {user ? (
          <>
            {/* On a phone the links get their own scrollable row under the logo */}
            <div className="order-3 -mx-1 flex w-full items-center gap-1 overflow-x-auto px-1 text-sm sm:order-2 sm:mx-0 sm:w-auto sm:overflow-visible sm:px-0">
              <NavLink to="/dashboard" className={linkClass}>
                Dashboard
              </NavLink>
              {(LINKS[user.role] || []).map((l) => (
                <NavLink key={l.to} to={l.to} className={linkClass}>
                  {l.label}
                </NavLink>
              ))}
            </div>

            <div className="order-2 flex items-center gap-2 sm:order-3">
              <NotificationBell />
              <button
                type="button"
                aria-label="Open side panel"
                aria-expanded={open}
                onClick={() => setOpen(true)}
                className="grid h-9 w-9 place-items-center rounded-full bg-btn-brand text-sm font-bold"
              >
                ☰
              </button>
            </div>
          </>
        ) : (
          <div className="order-2 flex items-center gap-3">
            <Link to="/login" className="text-sm text-white/70 hover:text-white">
              Sign in
            </Link>
            <Link to="/register">
              <Button className="!px-5 !py-2 text-sm">Get Started</Button>
            </Link>
          </div>
        )}
      </nav>
    </header>
    {open && user && <SidePanel user={user} onClose={() => setOpen(false)} onLogout={handleLogout} />}
    </>
  );
}
