import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  loadClaims,
  saveClaims,
  sortClaims,
  type StoredClaim,
} from "../lib/storage";
import { useAuth } from "./AuthContext";
import { listMyClaims } from "../lib/api";

interface ClaimHistoryContextValue {
  claims: StoredClaim[];
  loading: boolean;
  addClaim: (claim: StoredClaim) => void;
  updateClaim: (claimId: string, patch: Partial<StoredClaim>) => void;
  getClaim: (claimId: string) => StoredClaim | undefined;
}

const ClaimHistoryContext = createContext<ClaimHistoryContextValue | null>(null);

export function ClaimHistoryProvider({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const [claims, setClaims] = useState<StoredClaim[]>(() =>
    user || loading ? [] : sortClaims(loadClaims()),
  );
  const [historyError, setHistoryError] = useState(false);
  const [fetching, setFetching] = useState(!!user);

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    setFetching(true);
    setHistoryError(false);
    listMyClaims(controller.signal)
      .then((saved) => setClaims((current) => sortClaims([
        ...current,
        ...saved.filter((item) => !current.some((local) => local.claimId === item.claimId)),
      ])))
      .catch(() => { if (!controller.signal.aborted) setHistoryError(true); })
      .finally(() => { if (!controller.signal.aborted) setFetching(false); });
    return () => controller.abort();
  }, [user]);

  useEffect(() => {
    if (!user && !loading) saveClaims(claims);
  }, [claims, user, loading]);

  const addClaim = useCallback((claim: StoredClaim) => {
    setClaims((current) => {
      const withoutDuplicate = current.filter(
        (item) => item.claimId !== claim.claimId,
      );
      return sortClaims([claim, ...withoutDuplicate]).slice(0, 200);
    });
  }, []);

  const updateClaim = useCallback((claimId: string, patch: Partial<StoredClaim>) => {
    setClaims((current) =>
      sortClaims(
        current.map((item) =>
          item.claimId === claimId
            ? { ...item, ...patch, updatedAt: new Date().toISOString() }
            : item,
        ),
      ),
    );
  }, []);

  const getClaim = useCallback(
    (claimId: string) => claims.find((item) => item.claimId === claimId),
    [claims],
  );

  const value = useMemo(
    () => ({ claims, loading: loading || fetching, addClaim, updateClaim, getClaim }),
    [claims, loading, fetching, addClaim, updateClaim, getClaim],
  );

  return (
    <ClaimHistoryContext.Provider value={value}>
      {historyError ? <p role="alert">Saved history could not be loaded. Refresh to retry.</p> : null}
      {children}
    </ClaimHistoryContext.Provider>
  );
}

export function useClaimHistory(): ClaimHistoryContextValue {
  const context = useContext(ClaimHistoryContext);
  if (!context) {
    throw new Error("useClaimHistory must be used inside ClaimHistoryProvider");
  }
  return context;
}
