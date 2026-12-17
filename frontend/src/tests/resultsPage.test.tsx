import { describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ResultsPage } from "../pages/ResultsPage";
import { createStoredClaim } from "../lib/storage";
import {
  makeDecision,
  makeStoredClaim,
  makeSubmission,
  renderRoutes,
  SAMPLE_FEATURES,
  seedClaims,
} from "./testUtils";

vi.mock("../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../lib/api")>();
  return { ...actual, assessClaim: vi.fn() };
});

import { assessClaim } from "../lib/api";

const assessMock = vi.mocked(assessClaim);

function renderResults() {
  return renderRoutes("/claims/claim-test-001", [
    { path: "/claims/:claimId", element: <ResultsPage /> },
  ]);
}

describe("ResultsPage", () => {
  it("renders the verdict, reasoning, scores, and IRDAI references from the API", () => {
    const decision = makeDecision({
      verdict: "ESCALATE_FOR_APPEAL",
      reasoning:
        "ESCALATE_FOR_APPEAL: model outputs do not satisfy the configured rejection policy.",
      assessment: {
        initial_classification: "LOW_RISK",
        risk_score: 0.45,
        fraud_score: 0.35,
        compliance: {
          retrieval_status: "completed",
          retrieved_chunks: [
            {
              text: "Illustrative retrieved passage for integration testing.",
              source: "IRDAI Master Circular on Health Insurance Business",
              page_or_section: "p. 12",
              document_title: "IRDAI Master Circular",
              doc_id: "irdai_health_circular",
              page_number: 12,
              section: "Claims",
              score: 0.42,
              chunk_id: "irdai:12:0",
            },
          ],
          compliance_assessment: {
            status: "REQUIRES_REVIEW",
            reasoning: "Retrieved context requires human review.",
          },
        },
      },
    });
    seedClaims([
      makeStoredClaim({ decision, claim: makeSubmission(), features: SAMPLE_FEATURES }),
    ]);

    renderResults();

    expect(screen.getAllByText("Escalate for appeal").length).toBeGreaterThan(0);
    expect(screen.queryByText("ESCALATE_FOR_APPEAL")).not.toBeInTheDocument();
    expect(screen.getByText(/claim is escalated for human review/i)).toBeInTheDocument();
    expect(screen.queryByText(/model outputs do not satisfy/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Naive Bayes|risk_score/i)).not.toBeInTheDocument();
    expect(
      screen.getByText(/IRDAI Master Circular on Health Insurance Business/),
    ).toBeInTheDocument();
    expect(screen.getByText(/p\. 12/)).toBeInTheDocument();
    expect(screen.queryByText(/irdai:12:0/)).not.toBeInTheDocument();
    expect(screen.getByText(/Illustrative retrieved passage/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /view ai analysis/i })).not.toBeInTheDocument();
    expect(screen.queryByText("Workflow stages")).not.toBeInTheDocument();
    expect(screen.getByText("What to do next")).toBeInTheDocument();
    expect(screen.getByText(/Ask the insurer\/TPA in writing to reconsider/i)).toBeInTheDocument();
    expect(screen.getByText(/Escalate to the Insurance Ombudsman/i)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Council for Insurance Ombudsmen/i }),
    ).toHaveAttribute("href", "https://cioins.co.in/");
  });

  it("tells the user what is missing when information is insufficient", () => {
    seedClaims([
      makeStoredClaim({
        decision: makeDecision({
          verdict: "INSUFFICIENT_INFO",
          reasoning: "Provide continuous coverage in months.",
        }),
        features: { ...SAMPLE_FEATURES, rejection_reason: "NON_DISCLOSURE" },
      }),
    ]);

    renderResults();

    expect(screen.getAllByText("Insufficient information").length).toBeGreaterThan(0);
    expect(screen.getByText("What to do next")).toBeInTheDocument();
    expect(screen.getByText(/could not support an appeal conclusion yet/i)).toBeInTheDocument();
    expect(screen.getByText(/include continuous coverage in months and whether fraud/i)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /submit claim with details/i }),
    ).toHaveAttribute("href", "/claims/new");
  });

  it("shows a clear assessment-unavailable state without inventing a verdict", () => {
    const claim = makeStoredClaim({
      decision: null,
      assessmentError: {
        code: "SERVICE_UNAVAILABLE",
        message: "The claim assessment workflow is not available.",
        status: 503,
      },
    });
    seedClaims([claim]);

    renderResults();

    expect(screen.getByText("Assessment not available")).toBeInTheDocument();
    expect(
      screen.getByText("The claim assessment workflow is not available."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/HTTP status/i)).not.toBeInTheDocument();
    expect(screen.queryByText("Final verdict")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /retry assessment/i })).toBeInTheDocument();
  });

  it("retries the assessment and displays the returned verdict", async () => {
    const user = userEvent.setup();
    assessMock.mockResolvedValue(makeDecision());
    seedClaims([
      makeStoredClaim({
        decision: null,
        assessmentError: {
          code: "NETWORK_ERROR",
          message: "The service is temporarily unavailable. Please try again in a moment.",
          status: 0,
        },
      }),
    ]);

    renderResults();
    await user.click(screen.getByRole("button", { name: /retry assessment/i }));

    expect(await screen.findByText("Final verdict")).toBeInTheDocument();
    expect(screen.getAllByText("Approved").length).toBeGreaterThan(0);
    expect(screen.queryByText("APPROVE")).not.toBeInTheDocument();
    expect(assessMock).toHaveBeenCalledWith("claim-test-001", SAMPLE_FEATURES);
  });

  it("shows a clear message when the claim is unknown", () => {
    renderResults();

    expect(
      screen.getByText("This claim is not in the browser history"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/not available in this browser’s saved claim history/i),
    ).toBeInTheDocument();
  });

  it("keeps a decision-free claim visible after construction", () => {
    const stored = createStoredClaim(makeSubmission(), SAMPLE_FEATURES);
    expect(stored.decision).toBeNull();
    expect(stored.assessmentError).toBeNull();
  });
});
