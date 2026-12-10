import { useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { API_BASE_URL } from "../../lib/api";
import {
  DashboardIcon,
  HistoryIcon,
  MenuIcon,
  PlusIcon,
  ShieldIcon,
} from "./icons";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: <DashboardIcon />, end: true },
  { to: "/claims/new", label: "New claim", icon: <PlusIcon />, end: false },
  { to: "/history", label: "Claim history", icon: <HistoryIcon />, end: false },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <div
        className={`shell__backdrop ${menuOpen ? "is-visible" : ""}`}
        onClick={() => setMenuOpen(false)}
        aria-hidden="true"
      />

      <aside className={`sidebar ${menuOpen ? "is-open" : ""}`} aria-label="Primary">
        <div className="sidebar__brand">
          <span className="sidebar__logo">
            <ShieldIcon />
          </span>
          <span>
            <strong>AI Claim Fighter</strong>
            <small>Decision support</small>
          </span>
        </div>

        <nav className="sidebar__nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `nav-link ${isActive ? "nav-link--active" : ""}`.trim()
              }
              onClick={() => setMenuOpen(false)}
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__footer">
          <p className="sidebar__footer-label">Backend</p>
          <code className="sidebar__endpoint">{API_BASE_URL}</code>
          <p className="sidebar__note">
            AI-assisted assessment. Model output is not a regulatory finding.
          </p>
        </div>
      </aside>

      <div className="shell__main">
        <header className="topbar">
          <button
            type="button"
            className="icon-button"
            onClick={() => setMenuOpen((open) => !open)}
            aria-expanded={menuOpen}
            aria-label="Toggle navigation"
          >
            <MenuIcon />
          </button>
          <span className="topbar__crumb">
            {location.pathname === "/"
              ? "Dashboard"
              : location.pathname.startsWith("/claims/new")
                ? "New claim"
                : location.pathname.startsWith("/history")
                  ? "Claim history"
                  : "Claim result"}
          </span>
          <span className="topbar__badge">Internal demo</span>
        </header>

        <main className="content" id="main-content">
          {children}
        </main>

        <footer className="footer">
          <span>AI Claim Fighter</span>
          <span>
            Verdicts and scores come from the backend API. Nothing on this page is
            generated locally.
          </span>
        </footer>
      </div>
    </div>
  );
}
