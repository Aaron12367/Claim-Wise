import { describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";

import { AnalysisPage } from "../pages/AnalysisPage";
import {
  makeDecision,
  makeStoredClaim,
  makeSubmission,
  renderRoutes,
  SAMPLE_FEATURES,
  seedClaims,
} from "./testUtils";

function renderAnalysis() {
  return renderRoutes("/claims/claim-test-001/analysis", [
    { path: "/claims/:claimId/analysis", element: <AnalysisPage /> },
  ]);
}

describe("AnalysisPage", () => {
  it("renders ML scores and evaluated features", () => {
    const decision = makeDecision({
      verdict: "ESCALATE_FOR_APPEAL",
      reasoning: "Routed for regulatory review.",
      assessment: {
        initial_classification: "LOW_RISK",
        risk_score: 0.45,
        fraud_score: 0.35,
        compliance: null,
      },
    });
    seedClaims([
      makeStoredClaim({ decision, claim: makeSubmission(), features: SAMPLE_FEATURES }),
    ]);

    renderAnalysis();

    expect(screen.getByText("LOW_RISK")).toBeInTheDocument();
    expect(screen.getByText("0.4500")).toBeInTheDocument();
    expect(screen.getByText("0.3500")).toBeInTheDocument();
    expect(screen.getByText("Assessment inputs evaluated")).toBeInTheDocument();
    expect(screen.getByText("MISSING_DOCUMENTS")).toBeInTheDocument();
    expect(screen.queryByText(/algorithmic output only/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Algorithmic reasoning & routing context/i)).not.toBeInTheDocument();
  });
});
