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
  networkStatus: "in_network",
  claimHistory: "0",
  policyTenure: "60",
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
    expect(errors.networkStatus).toMatch(/required/i);
    expect(errors.claimHistory).toMatch(/required/i);
    expect(errors.policyTenure).toMatch(/required/i);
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

  it("rejects negative assessment numbers", () => {
    const errors = validateClaimForm({
      ...validForm,
      claimHistory: "-1",
      policyTenure: "-5",
    });
    expect(errors.claimHistory).toMatch(/non-negative/i);
    expect(errors.policyTenure).toMatch(/non-negative/i);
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
