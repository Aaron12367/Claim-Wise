import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import {
  getAuthConfig, getCurrentUser, loginWithGoogle, logoutUser, type AuthUser,
} from "../lib/api";

interface AuthState {
  user: AuthUser | null;
  loading: boolean;
  clientId: string;
  error: string;
  signIn: (credential: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState>({
  user: null, loading: false, clientId: "", error: "",
  signIn: async () => {}, signOut: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [clientId, setClientId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const revision = useRef(0);

  useEffect(() => {
    let active = true;
    const requestedRevision = revision.current;
    Promise.allSettled([getAuthConfig(), getCurrentUser()])
      .then(([config, current]) => {
        if (!active) return;
        if (config.status === "fulfilled") setClientId(config.value.google_client_id);
        if (current.status === "fulfilled" && revision.current === requestedRevision) setUser(current.value);
        if (config.status === "rejected" || current.status === "rejected") {
          setError("Sign-in could not be fully loaded. Refresh to retry; guest submission remains available.");
        }
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    function refreshSession() {
      const requestedRevision = ++revision.current;
      getCurrentUser().then((current) => {
        if (active && revision.current === requestedRevision) {
          setUser((previous) => JSON.stringify(previous) === JSON.stringify(current) ? previous : current);
        }
      }).catch(() => { /* A temporary network failure must not erase a valid UI session. */ });
    }
    function onStorage(event: StorageEvent) {
      if (event.key === "claimwise.auth.changed") refreshSession();
    }
    window.addEventListener("focus", refreshSession);
    window.addEventListener("storage", onStorage);
    return () => {
      active = false;
      window.removeEventListener("focus", refreshSession);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  function notifyTabs() {
    // A change notification only; no profile fields or credentials in browser storage.
    try { localStorage.setItem("claimwise.auth.changed", String(Date.now())); } catch { /* optional */ }
  }

  async function signIn(credential: string) {
    const current = await loginWithGoogle(credential);
    revision.current += 1;
    setUser(current);
    setError("");
    notifyTabs();
  }

  async function signOut() {
    await logoutUser();
    revision.current += 1;
    setUser(null);
    notifyTabs();
  }

  return (
    <AuthContext.Provider value={{ user, loading, clientId, error, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
