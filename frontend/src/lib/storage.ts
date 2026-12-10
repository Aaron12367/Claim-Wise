/**
 * Browser-local claim history.
 *
 * The current backend exposes claim intake, assessment, and review endpoints
 * but no claim list/detail endpoint. Until such an endpoint is agreed and
 * implemented, the dashboard and history pages read from this browser-local
 * snapshot store. Records only ever contain real API responses.
 */

import type {
  AssessmentFeatures,
  ClaimDecision,
  ClaimSubmission,
} from "./types";

export const STORAGE_KEY = "ai-claim-fighter.claims.v1";
const MAX_STORED_CLAIMS = 200;

export interface AssessmentError {
  code: string;
  message: string;
  status: number;
}

export interface StoredClaim {
  claimId: string;
  claim: ClaimSubmission;
  features: AssessmentFeatures;
  decision: ClaimDecision | null;
  assessmentError: AssessmentError | null;
  updatedAt: string;
}

function isStoredClaim(value: unknown): value is StoredClaim {
  if (!value || typeof value !== "object") {
    return false;
  }
  const record = value as Partial<StoredClaim>;
  return (
    typeof record.claimId === "string" &&
    typeof record.updatedAt === "string" &&
    !!record.claim &&
    typeof record.claim === "object" &&
    typeof record.claim.claim_id === "string"
  );
}

export function loadClaims(): StoredClaim[] {
  if (typeof localStorage === "undefined") {
    return [];
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return [];
    }
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed.filter(isStoredClaim).slice(0, MAX_STORED_CLAIMS);
  } catch {
    return [];
  }
}

export function saveClaims(claims: StoredClaim[]): void {
  if (typeof localStorage === "undefined") {
    return;
  }
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(claims.slice(0, MAX_STORED_CLAIMS)),
    );
  } catch {
    // Storage may be unavailable (private mode/quota). History is then
    // session-only; the app still works because API responses stay in state.
  }
}

export function sortClaims(claims: StoredClaim[]): StoredClaim[] {
  return [...claims].sort(
    (left, right) =>
      new Date(right.updatedAt).getTime() - new Date(left.updatedAt).getTime(),
  );
}

export function createStoredClaim(
  claim: ClaimSubmission,
  features: AssessmentFeatures,
): StoredClaim {
  return {
    claimId: claim.claim_id,
    claim,
    features,
    decision: null,
    assessmentError: null,
    updatedAt: new Date().toISOString(),
  };
}
