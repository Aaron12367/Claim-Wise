import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, CardHeader } from "../components/ui/Card";
import { PageHeader } from "../components/ui/PageHeader";
import { GoogleSignIn } from "../components/GoogleSignIn";
import { ProfileAvatar } from "../components/ProfileAvatar";
import { useAuth } from "../context/AuthContext";

export function ProfilePage() {
  const { user, loading, error, signOut } = useAuth();
  const [logoutError, setLogoutError] = useState("");
  const [busy, setBusy] = useState(false);

  async function logout() {
    setBusy(true);
    setLogoutError("");
    try {
      await signOut();
      window.google?.accounts.id.disableAutoSelect();
    } catch {
      setLogoutError("Could not sign out. Please retry.");
    } finally { setBusy(false); }
  }

  return (
    <div className="page profile-page">
      <PageHeader title="Profile" description="Your ClaimWise identity." />
      <Card className="profile-card">
        <CardHeader title={user ? "Google profile" : "Sign in to ClaimWise"}
          description={user ? "Verified by Google and saved in the database." : "Save claims under your identity, or continue as a guest."} />
        {loading ? <p role="status">Checking sign-in…</p> : user ? (
          <div className="profile-details">
            <ProfileAvatar name={user.name} url={user.profile_picture_url} />
            <dl>
              <dt>Name</dt><dd>{user.name || "Not provided by Google"}</dd>
              <dt>Email</dt><dd>{user.email}</dd>
            </dl>
            <p className="muted">Your name, email and picture update automatically when you sign in. Policy and medical details must be provided separately.</p>
            <button type="button" className="button button--secondary" disabled={busy} onClick={logout}>
              {busy ? "Signing out…" : "Sign out"}
            </button>
            {logoutError ? <p role="alert">{logoutError}</p> : null}
          </div>
        ) : (
          <div className="profile-signin">
            {error ? <p role="alert">{error}</p> : null}
            <GoogleSignIn />
            <p className="muted profile-privacy">Google supplies your name, email and profile picture. We never store your Google password or Google tokens.</p>
          </div>
        )}
        <div className="button-row profile-actions">
          <Link className="button button--secondary" to="/">Dashboard</Link>
          <Link className="button button--secondary" to="/claims/new">Submit a claim</Link>
        </div>
      </Card>
    </div>
  );
}
