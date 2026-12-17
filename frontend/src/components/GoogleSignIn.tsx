import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getLoginNonce } from "../lib/api";

type GoogleIdentity = {
  initialize: (options: {
    client_id: string; nonce: string;
    callback: (response: { credential: string }) => void;
  }) => void;
  renderButton: (container: HTMLElement, options: Record<string, string | number>) => void;
  disableAutoSelect: () => void;
};

declare global {
  interface Window {
    google?: { accounts: { id: GoogleIdentity } };
  }
}

let scriptPromise: Promise<void> | null = null;
function loadGoogle() {
  if (window.google?.accounts.id) return Promise.resolve();
  if (!scriptPromise) {
    scriptPromise = new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => {
        script.remove();
        scriptPromise = null;
        reject(new Error("Google sign-in could not load. Check your connection or browser blocker."));
      };
      document.head.appendChild(script);
    });
  }
  return scriptPromise;
}

export function GoogleSignIn() {
  const { clientId, signIn } = useAuth();
  const container = useRef<HTMLDivElement>(null);
  const signInRef = useRef(signIn);
  signInRef.current = signIn;
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!clientId) return;
    let active = true;
    setError("");
    loadGoogle().then(async () => {
        if (!active) return;
        const { nonce } = await getLoginNonce();
        if (!active || !container.current) return;
        const identity = window.google?.accounts.id;
        if (!identity) throw new Error("Google sign-in could not load.");
        identity.initialize({
          client_id: clientId, nonce,
          callback: ({ credential }) => {
            if (!active) return;
            signInRef.current(credential).catch(() => {
              if (active) setError("Sign-in could not be completed. Please retry.");
            });
          },
        });
        identity.renderButton(container.current, {
          type: "standard", theme: "outline", size: "large", text: "signin_with", width: 260,
        });
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Sign-in is unavailable.");
      });
    return () => { active = false; container.current?.replaceChildren(); };
  }, [clientId, attempt]);

  if (!clientId) return <p className="muted">Google sign-in is not configured. Guest submission is still available.</p>;
  return (
    <div>
      <div ref={container} />
      {error ? (
        <div role="alert">
          <p>{error}</p>
          <button type="button" className="button button--secondary" onClick={() => setAttempt((n) => n + 1)}>Retry sign-in</button>
        </div>
      ) : null}
    </div>
  );
}
