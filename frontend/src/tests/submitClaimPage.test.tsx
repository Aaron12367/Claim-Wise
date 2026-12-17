import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { SubmitClaimPage } from "../pages/SubmitClaimPage";
import { loadClaims } from "../lib/storage";
import {
  makeDecision,
  makeSubmission,
  renderRoutes,
} from "./testUtils";

vi.mock("../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../lib/api")>();
  return {
    ...actual,
    submitClaim: vi.fn(),
    assessClaim: vi.fn(),
  };
});

import { ApiError, assessClaim, submitClaim } from "../lib/api";

const submitMock = vi.mocked(submitClaim);
const assessMock = vi.mocked(assessClaim);

function renderSubmitPage() {
  return renderRoutes("/claims/new", [
    { path: "/claims/new", element: <SubmitClaimPage /> },
    { path: "/claims/:claimId", element: <div>RESULT PAGE</div> },
  ]);
}

async function fillRequiredFields(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText(/claim amount/i), "25000.00");
  await user.type(screen.getByLabelText(/diagnosis code/i), "A01.1");
  await user.type(screen.getByLabelText(/policy id/i), "POLICY-EXAMPLE-001");
  await user.selectOptions(
    screen.getByLabelText(/rejection reason/i),
    "MISSING_DOCUMENTS",
  );
  fireEvent.change(screen.getByLabelText(/rejection date/i), {
    target: { value: "2025-01-15" },
  });
}

function pdfFile() {
  return new File(["%PDF-1.4"], "summary.pdf", { type: "application/pdf" });
}

describe("SubmitClaimPage", () => {
  it("blocks submission and shows validation errors for an empty form", async () => {
    const user = userEvent.setup();
    renderSubmitPage();

    await user.click(screen.getByRole("button", { name: /submit claim/i }));

    expect(await screen.findByText("Claim amount is required.")).toBeInTheDocument();
    expect(screen.getByText("Diagnosis code is required.")).toBeInTheDocument();
    expect(submitMock).not.toHaveBeenCalled();
  });

  it("rejects an unsupported document type", async () => {
    renderSubmitPage();

    fireEvent.change(screen.getByLabelText(/upload documents/i), {
      target: {
        files: [new File(["hello"], "notes.txt", { type: "text/plain" })],
      },
    });

    expect(await screen.findByText(/not an accepted type/i)).toBeInTheDocument();
  });

  it("submits intake, assesses the claim, and stores the real decision", async () => {
    const user = userEvent.setup();
    submitMock.mockResolvedValue(makeSubmission());
    assessMock.mockResolvedValue(makeDecision());
    renderSubmitPage();

    await fillRequiredFields(user);
    await user.upload(screen.getByLabelText(/upload documents/i), pdfFile());
    await user.click(screen.getByRole("button", { name: /submit claim/i }));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledTimes(1);
    });
    const submitted = submitMock.mock.calls[0][0];
    expect(submitted.amount).toBe("25000.00");
    expect(submitted.diagnosisCode).toBe("A01.1");
    expect(submitted.policyId).toBe("POLICY-EXAMPLE-001");
    expect(submitted.documents).toHaveLength(1);

    await waitFor(() => {
      expect(assessMock).toHaveBeenCalledWith("claim-test-001", {
        network_status: null,
        claim_history: null,
        policy_tenure: null,
        claim_text: null,
        rejection_reason: "MISSING_DOCUMENTS",
        rejection_date: "2025-01-15",
        continuous_coverage_months: null,
        established_fraud: null,
        policy_reference_in_denial: null,
      });
    });

    expect(await screen.findByText("RESULT PAGE")).toBeInTheDocument();

    const stored = loadClaims();
    expect(stored).toHaveLength(1);
    expect(stored[0].decision?.verdict).toBe("APPROVE");
    expect(stored[0].assessmentError).toBeNull();
  });

  it("keeps the claim when assessment returns 503 and records the error", async () => {
    const user = userEvent.setup();
    submitMock.mockResolvedValue(makeSubmission());
    assessMock.mockRejectedValue(
      new ApiError(
        503,
        "SERVICE_UNAVAILABLE",
        "The claim assessment workflow is not available.",
      ),
    );
    renderSubmitPage();

    await fillRequiredFields(user);
    await user.upload(screen.getByLabelText(/upload documents/i), pdfFile());
    await user.click(screen.getByRole("button", { name: /submit claim/i }));

    expect(await screen.findByText("RESULT PAGE")).toBeInTheDocument();

    const stored = loadClaims();
    expect(stored[0].decision).toBeNull();
    expect(stored[0].assessmentError?.code).toBe("SERVICE_UNAVAILABLE");
    expect(stored[0].assessmentError?.status).toBe(503);
  });

  it("shows validation details mapped onto the form", async () => {
    const user = userEvent.setup();
    submitMock.mockRejectedValue(
      new ApiError(422, "VALIDATION_ERROR", "Claim request validation failed.", {
        claim_amount: "Amount is invalid on the server.",
      }),
    );
    assessMock.mockResolvedValue(makeDecision());
    renderSubmitPage();

    await fillRequiredFields(user);
    await user.upload(screen.getByLabelText(/upload documents/i), pdfFile());
    await user.click(screen.getByRole("button", { name: /submit claim/i }));

    expect(
      await screen.findByText("Amount is invalid on the server."),
    ).toBeInTheDocument();
    expect(screen.queryByText("RESULT PAGE")).not.toBeInTheDocument();
  });
});
