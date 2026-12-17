import { describe, expect, it } from "vitest";

import { userFacingReasoning } from "../lib/format";

describe("userFacingReasoning", () => {
  it("strips legacy algorithmic sentences and keeps the human conclusion", () => {
    const legacy =
      "ESCALATE_FOR_APPEAL: Naive Bayes classification=HIGH_RISK confidence=0.5094; " +
      "decision_tree risk_score=0.1727 fraud_score=0.0969. " +
      "The routing stage required a compliance check (First-pass classification 'HIGH_RISK' is not one of the configured confident-approval labels; the claim is flagged.). " +
      "Retrieved evidence: retrieval_status=completed, compliance_status=REQUIRES_REVIEW, sources: Master Circular on Health Insurance Business. " +
      "The model outputs do not satisfy the configured rejection policy, and the retrieved material does not by itself establish compliance or non-compliance. " +
      "The claim is escalated for human review.";

    expect(userFacingReasoning(legacy, "ESCALATE_FOR_APPEAL")).toBe(
      "The claim is escalated for human review.",
    );
  });

  it("keeps plain-language health policy reasoning unchanged", () => {
    const reasoning =
      "Provide continuous coverage in months, including portability credits, and whether fraud has been established. A model score is not established fraud.";

    expect(userFacingReasoning(reasoning, "INSUFFICIENT_INFO")).toBe(reasoning);
  });

  it("falls back to a plain conclusion when everything is technical", () => {
    expect(
      userFacingReasoning(
        "APPROVE: Naive Bayes classification=LOW_RISK confidence=0.9500; decision_tree risk_score=0.1000 fraud_score=0.0500.",
        "APPROVE",
      ),
    ).toBe("The claim was approved. See the citations and next steps below.");
  });
});
