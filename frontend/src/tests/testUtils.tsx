import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { render } from "@testing-library/react";

import { ClaimHistoryProvider } from "../context/ClaimHistoryContext";
import { saveClaims, type StoredClaim } from "../lib/storage";
import type {
  AssessmentFeatures,
  ClaimDecision,
  ClaimSubmission,
} from "../lib/types";

export const SAMPLE_FEATURES: AssessmentFeatures = {
  network_status: null,
  claim_history: null,
  policy_tenure: null,
  claim_text: "routine follow up stable condition",
  rejection_reason: "MISSING_DOCUMENTS",
  rejection_date: "2025-01-15",
  continuous_coverage_months: null,
  established_fraud: null,
  policy_reference_in_denial: null,
};

export function makeSubmission(
  overrides: Partial<ClaimSubmission> = {},
): ClaimSubmission {
  return {
    claim_id: "claim-test-001",
    processing_status: "RECEIVED",
    claim_amount: 25000,
    diagnosis_code: "A01.1",
    policy_id: "POLICY-EXAMPLE-001",
    supporting_documents: [
      {
        filename: "discharge_summary.pdf",
        content_type: "application/pdf",
        size_bytes: 128,
      },
    ],
    submitted_at: "2026-01-01T10:00:00+00:00",
    verdict: null,
    reasoning: null,
    assessment: null,
    ...overrides,
  };
}

export function makeDecision(overrides: Partial<ClaimDecision> = {}): ClaimDecision {
  return {
    claim_id: "claim-test-001",
    verdict: "APPROVE",
    reasoning:
      "APPROVE: Naive Bayes classification=LOW_RISK confidence=0.9500; decision_tree risk_score=0.1000 fraud_score=0.0500.",
    assessment: {
      initial_classification: "LOW_RISK",
      risk_score: 0.1,
      fraud_score: 0.05,
      compliance: null,
    },
    ...overrides,
  };
}

export function makeStoredClaim(
  overrides: Partial<StoredClaim> = {},
): StoredClaim {
  const claim = overrides.claim ?? makeSubmission();
  return {
    claimId: claim.claim_id,
    claim,
    features: SAMPLE_FEATURES,
    decision: makeDecision({ claim_id: claim.claim_id }),
    assessmentError: null,
    updatedAt: "2026-01-01T10:05:00+00:00",
    ...overrides,
  };
}

export function seedClaims(claims: StoredClaim[]) {
  saveClaims(claims);
}

export function renderRoutes(
  initialEntry: string,
  routes: { path: string; element: ReactElement }[],
) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <ClaimHistoryProvider>
        <Routes>
          {routes.map((route) => (
            <Route key={route.path} path={route.path} element={route.element} />
          ))}
        </Routes>
      </ClaimHistoryProvider>
    </MemoryRouter>,
  );
}
