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

interface ClaimHistoryContextValue {
  claims: StoredClaim[];
  addClaim: (claim: StoredClaim) => void;
  updateClaim: (claimId: string, patch: Partial<StoredClaim>) => void;
  getClaim: (claimId: string) => StoredClaim | undefined;
}

const ClaimHistoryContext = createContext<ClaimHistoryContextValue | null>(null);

export function ClaimHistoryProvider({ children }: { children: ReactNode }) {
  const [claims, setClaims] = useState<StoredClaim[]>(() =>
    sortClaims(loadClaims()),
  );

  useEffect(() => {
    saveClaims(claims);
  }, [claims]);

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
    () => ({ claims, addClaim, updateClaim, getClaim }),
    [claims, addClaim, updateClaim, getClaim],
  );

  return (
    <ClaimHistoryContext.Provider value={value}>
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
