import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { AuthProvider, useAuth } from "../context/AuthContext";
import { ClaimHistoryProvider, useClaimHistory } from "../context/ClaimHistoryContext";
import { ProfilePage } from "../pages/ProfilePage";
import { seedClaims, makeStoredClaim } from "./testUtils";
import { STORAGE_KEY } from "../lib/storage";

const USER: api.AuthUser = {
  user_id: "test-user", name: "Test Google User", email: "person@example.test",
  profile_picture_url: "https://lh3.googleusercontent.com/test-avatar",
  created_at: "2026-12-17T00:00:00+00:00",
};

function profile() {
  return render(<AuthProvider><MemoryRouter><ProfilePage /></MemoryRouter></AuthProvider>);
}

beforeEach(() => {
  vi.restoreAllMocks();
  vi.spyOn(api, "getAuthConfig").mockResolvedValue({ google_client_id: "" });
  vi.spyOn(api, "getCurrentUser").mockResolvedValue(USER);
});

describe("Google profile", () => {
  it("fills verified profile automatically, restores on refresh, and signs out", async () => {
    const disableAutoSelect = vi.fn();
    vi.stubGlobal("google", { accounts: { id: { disableAutoSelect } } });
    const signOut = vi.spyOn(api, "logoutUser").mockResolvedValue({ logged_out: true });
    const first = profile();
    expect(await screen.findByText(USER.name)).toBeInTheDocument();
    expect(screen.getByText(USER.email)).toBeInTheDocument();
    expect(document.querySelector("img")).toHaveAttribute("src", USER.profile_picture_url);
    expect(localStorage.getItem("acf_profile")).toBeNull();
    first.unmount();
    profile();
    expect(await screen.findByText(USER.name)).toBeInTheDocument();
    // An unconfigured guest view after logout avoids attempting real Google requests.
    vi.mocked(api.getAuthConfig).mockResolvedValue({ google_client_id: "" });
    vi.spyOn(api, "getLoginNonce").mockRejectedValue(new Error("offline"));
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(signOut).toHaveBeenCalledOnce());
    expect(await screen.findByText("Sign in to ClaimWise")).toBeInTheDocument();
    expect(disableAutoSelect).toHaveBeenCalledOnce();
  });

  it("uses Google's standard button and sends its credential to the backend", async () => {
    vi.mocked(api.getAuthConfig).mockResolvedValue({ google_client_id: "test-client" });
    vi.mocked(api.getCurrentUser).mockResolvedValue(null);
    vi.spyOn(api, "getLoginNonce").mockResolvedValue({ nonce: "test-nonce" });
    const signIn = vi.spyOn(api, "loginWithGoogle").mockResolvedValue(USER);
    const initialize = vi.fn();
    const renderButton = vi.fn((container: HTMLElement) => {
      const button = document.createElement("button");
      button.textContent = "Test Google widget";
      button.onclick = () => initialize.mock.calls[0][0].callback({ credential: "test-token" });
      container.appendChild(button);
    });
    vi.stubGlobal("google", { accounts: { id: { initialize, renderButton } } });
    profile();
    fireEvent.click(await screen.findByRole("button", { name: "Test Google widget" }));
    await waitFor(() => expect(signIn).toHaveBeenCalledWith("test-token"));
    expect(initialize).toHaveBeenCalledWith(expect.objectContaining({
      client_id: "test-client", nonce: "test-nonce",
    }));
    expect(renderButton).toHaveBeenCalledWith(expect.anything(),
      expect.objectContaining({ type: "standard", text: "signin_with" }));
    expect(await screen.findByText(USER.name)).toBeInTheDocument();
  });

  it("handles auth being unconfigured without blocking guest navigation", async () => {
    vi.mocked(api.getAuthConfig).mockResolvedValue({ google_client_id: "" });
    vi.mocked(api.getCurrentUser).mockResolvedValue(null);
    profile();
    expect(await screen.findByText(/Google sign-in is not configured/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Submit a claim" })).toHaveAttribute("href", "/claims/new");
  });

  it("falls back to initials if the profile image fails", async () => {
    profile();
    await screen.findByText(USER.name);
    fireEvent.error(document.querySelector("img")!);
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("T")).toBeInTheDocument();
  });

  it("keeps a restored session even if the independent config request fails", async () => {
    vi.mocked(api.getAuthConfig).mockRejectedValue(new Error("temporarily offline"));
    profile();
    expect(await screen.findByText(USER.name)).toBeInTheDocument();
    expect(screen.getByText(USER.email)).toBeInTheDocument();
  });

  it("rechecks the session on focus and on sign-out in another tab", async () => {
    profile();
    await screen.findByText(USER.name);
    vi.mocked(api.getCurrentUser).mockResolvedValue(null);
    fireEvent(window, new StorageEvent("storage", { key: "claimwise.auth.changed" }));
    expect(await screen.findByText("Sign in to ClaimWise")).toBeInTheDocument();
    vi.mocked(api.getCurrentUser).mockResolvedValue(USER);
    fireEvent(window, new Event("focus"));
    expect(await screen.findByText(USER.name)).toBeInTheDocument();
  });
});

function HistorySummary() {
  const { claims } = useClaimHistory();
  return <div>{claims.map((claim) => <p key={claim.claimId}>{claim.claimId}</p>)}</div>;
}

it("loads signed-in history from the database, not another browser-local identity", async () => {
  const guest = makeStoredClaim({ claimId: "guest-claim" });
  seedClaims([guest]);
  const remote = makeStoredClaim({ claimId: "owned-claim" });
  vi.spyOn(api, "listMyClaims").mockResolvedValue([remote]);
  function HistoryWhenReady() {
    // Same keying as App: never reuse guest state for an authenticated identity.
    const { user, loading } = useAuth();
    return <ClaimHistoryProvider key={loading ? "loading" : user?.user_id ?? "guest"}><HistorySummary /></ClaimHistoryProvider>;
  }
  render(<AuthProvider><HistoryWhenReady /></AuthProvider>);
  expect(await screen.findByText("owned-claim")).toBeInTheDocument();
  expect(screen.queryByText("guest-claim")).not.toBeInTheDocument();
  expect(localStorage.getItem(STORAGE_KEY)).toContain("guest-claim");
  expect(localStorage.getItem(STORAGE_KEY)).not.toContain("owned-claim");
});
