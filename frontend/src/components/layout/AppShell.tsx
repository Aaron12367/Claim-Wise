import type { ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";

import { useTheme } from "../../context/ThemeContext";
import { useAuth } from "../../context/AuthContext";
import { ProfileAvatar } from "../ProfileAvatar";
import { IntroScreen } from "../intro/IntroScreen";
import {
  DashboardIcon,
  HistoryIcon,
  PlusIcon,
  ReviewIcon,
  ScaleIcon,
  ShieldIcon,
} from "./icons";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: <DashboardIcon />, match: (p: string) => p === "/" },
  {
    to: "/claims/new",
    label: "Submit a claim",
    icon: <PlusIcon />,
    match: (p: string) => p.startsWith("/claims/new"),
  },
  {
    to: "/decision",
    label: "Decision Report",
    icon: <ScaleIcon />,
    match: (p: string) =>
      p === "/decision" ||
      (p.startsWith("/claims/") &&
        !p.startsWith("/claims/new") &&
        !p.endsWith("/analysis") &&
        !p.endsWith("/review")),
  },
  {
    to: "/history",
    label: "Claim History",
    icon: <HistoryIcon />,
    match: (p: string) => p.startsWith("/history"),
  },
  {
    to: "/review",
    label: "Human Review",
    icon: <ReviewIcon />,
    match: (p: string) => p === "/review" || p.endsWith("/review"),
  },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { theme, toggleTheme } = useTheme();
  const { user, loading } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  return (
    <div className="shell">
      <IntroScreen />
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <header className="shell__bar">
        <div className="shell__bar-inner">
          <a className="shell__brand" href="/" aria-label="ClaimWise">
            <span className="shell__mark" aria-hidden="true">
              <ShieldIcon />
            </span>
            <div className="shell__brand-text">
              <strong className="shell__brand-title" aria-label="ClaimWise">
                <span className="brand-cw">C</span><span className="brand-rest">laim</span><span className="brand-cw">W</span><span className="brand-rest">ise</span>
              </strong>
              <span className="shell__brand-sub">IRDAI claim compliance docket</span>
            </div>
          </a>

          <div className="shell__controls">
            {user ? <span className="profile-nav-name">{user.name || user.email}</span> : (
              <NavLink className="profile-signin-link" to="/profile">{loading ? "Checking sign-in…" : "Sign in"}</NavLink>
            )}
            <button
              type="button"
              className="icon-button theme-toggle"
              onClick={toggleTheme}
              aria-label={theme === "light" ? "Switch to night mode" : "Switch to day mode"}
              aria-pressed={theme === "dark"}
              title={theme === "light" ? "Switch to night mode" : "Switch to day mode"}
            >
              <span aria-hidden="true" style={{ fontSize: "1.1rem", lineHeight: 1 }}>
                {theme === "light" ? "☾" : "☀"}
              </span>
            </button>

            <button
              type="button"
              className="icon-button profile-button"
              aria-label="Profile"
              title="Profile"
              onClick={() => navigate("/profile")}
            >
              {user ? <ProfileAvatar name={user.name} url={user.profile_picture_url} /> : <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <path d="M20 21a8 8 0 0 0-16 0" />
                <circle cx="12" cy="8" r="4" />
              </svg>}
            </button>
          </div>
        </div>

        <nav className="shell__nav" aria-label="Primary">
          <div className="shell__nav-inner">
            {NAV_ITEMS.map((item) => {
              const active = item.match(location.pathname);
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={`shell__nav-link ${active ? "is-active" : ""}`.trim()}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </div>
        </nav>
      </header>

      <main className="shell__main" id="main-content">
        {children}
      </main>

      <footer className="shell__footer">
        <div className="shell__footer-inner">
          <span>
            AI assessments are advisory. Regulatory references come from
            retrieved IRDAI material.
          </span>
        </div>
      </footer>
    </div>
  );
}
