import { describe, expect, it } from "vitest";

import { EMPTY_CLAIM_FORM } from "../lib/types";
import {
  validateClaimForm,
  validateDocuments,
} from "../lib/validation";

const validForm = {
  ...EMPTY_CLAIM_FORM,
  claimAmount: "25000.00",
  diagnosisCode: "A01.1",
  policyId: "POLICY-EXAMPLE-001",
  rejectionReason: "MISSING_DOCUMENTS" as const,
  rejectionDate: "2025-01-15",
};

describe("claim form validation", () => {
  it("accepts a complete valid form", () => {
    expect(validateClaimForm(validForm)).toEqual({});
  });

  it("requires the intake fields", () => {
    const errors = validateClaimForm(EMPTY_CLAIM_FORM);
    expect(errors.claimAmount).toMatch(/required/i);
    expect(errors.diagnosisCode).toMatch(/required/i);
    expect(errors.policyId).toMatch(/required/i);
    expect(errors.rejectionReason).toMatch(/required/i);
    expect(errors.rejectionDate).toMatch(/required/i);
  });

  it("rejects malformed amounts, diagnosis codes, and policy IDs", () => {
    const errors = validateClaimForm({
      ...validForm,
      claimAmount: "0",
      diagnosisCode: "A 01!",
      policyId: "bad policy id",
    });
    expect(errors.claimAmount).toMatch(/positive amount/i);
    expect(errors.diagnosisCode).toMatch(/letters, digits/i);
    expect(errors.policyId).toMatch(/letters, digits/i);
  });

  it("rejects incomplete moratorium facts for non-disclosure", () => {
    const errors = validateClaimForm({
      ...validForm,
      rejectionReason: "NON_DISCLOSURE",
      continuousCoverageMonths: "-1",
      establishedFraud: "",
    });
    expect(errors.continuousCoverageMonths).toMatch(/whole months/i);
    expect(errors.establishedFraud).toMatch(/State whether fraud/i);
  });

  it("requires the denial-letter fact for a missing policy reference", () => {
    const errors = validateClaimForm({
      ...validForm,
      rejectionReason: "NO_POLICY_REFERENCE",
      policyReferenceInDenial: "",
    });
    expect(errors.policyReferenceInDenial).toMatch(/Confirm whether/i);
  });
});

describe("document validation", () => {
  it("requires at least one document", () => {
    expect(validateDocuments([])).toMatch(/at least one/i);
  });

  it("accepts a PDF", () => {
    const file = new File(["%PDF"], "summary.pdf", { type: "application/pdf" });
    expect(validateDocuments([file])).toBeNull();
  });

  it("rejects unsupported extensions", () => {
    const file = new File(["hello"], "notes.txt", { type: "text/plain" });
    expect(validateDocuments([file])).toMatch(/not an accepted type/i);
  });

  it("rejects more than five documents", () => {
    const files = Array.from(
      { length: 6 },
      (_, index) =>
        new File(["%PDF"], `doc-${index}.pdf`, { type: "application/pdf" }),
    );
    expect(validateDocuments(files)).toMatch(/maximum of 5/i);
  });
});
