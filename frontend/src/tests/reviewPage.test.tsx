import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ReviewPage } from "../pages/ReviewPage";
import type { HumanReview } from "../lib/types";
import {
  makeStoredClaim,
  renderRoutes,
  seedClaims,
} from "./testUtils";

vi.mock("../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../lib/api")>();
  return {
    ...actual,
    listHumanReviews: vi.fn(),
    submitHumanReview: vi.fn(),
  };
});

import { ApiError, listHumanReviews, submitHumanReview } from "../lib/api";

const listMock = vi.mocked(listHumanReviews);
const submitMock = vi.mocked(submitHumanReview);

function recordedReview(overrides: Partial<HumanReview> = {}): HumanReview {
  return {
    claim_id: "claim-test-001",
    system_verdict: "APPROVE",
    reviewer_action: "CONFIRM",
    reviewer_verdict: "APPROVE",
    overturned: false,
    recorded_at: "2026-01-01T11:00:00+00:00",
    review_notes: null,
    reward_signal: 1,
    system_reasoning: "Original reasoning.",
    system_assessment: null,
    ...overrides,
  };
}

function renderReviewPage() {
  return renderRoutes("/claims/claim-test-001/review", [
    { path: "/claims/:claimId/review", element: <ReviewPage /> },
  ]);
}

describe("ReviewPage", () => {
  it("records a CONFIRM with the AI verdict preserved", async () => {
    const user = userEvent.setup();
    listMock.mockResolvedValue([]);
    submitMock.mockResolvedValue(recordedReview());
    seedClaims([makeStoredClaim()]);

    renderReviewPage();

    expect(
      await screen.findByText(/No human-review feedback has been recorded/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /record review/i }));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith("claim-test-001", {
        reviewer_action: "CONFIRM",
        reviewer_verdict: "APPROVE",
        review_notes: null,
      });
    });
    expect(await screen.findByText("Review recorded")).toBeInTheDocument();
  });

  it("switches to the alternate verdict when OVERRIDE is selected", async () => {
    const user = userEvent.setup();
    listMock.mockResolvedValue([]);
    submitMock.mockResolvedValue(
      recordedReview({
        reviewer_action: "OVERRIDE",
        reviewer_verdict: "ESCALATE_FOR_APPEAL",
        overturned: true,
      }),
    );
    seedClaims([makeStoredClaim()]);

    renderReviewPage();
    await screen.findByText(/No human-review feedback has been recorded/i);

    await user.selectOptions(
      screen.getByLabelText(/reviewer action/i),
      "OVERRIDE",
    );

    const verdictSelect = screen.getByLabelText(/reviewer verdict/i) as HTMLSelectElement;
    expect(verdictSelect.value).toBe("ESCALATE_FOR_APPEAL");
    expect(verdictSelect).not.toBeDisabled();

    await user.type(screen.getByLabelText(/review notes/i), "Second look required.");
    await user.click(screen.getByRole("button", { name: /record review/i }));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith("claim-test-001", {
        reviewer_action: "OVERRIDE",
        reviewer_verdict: "ESCALATE_FOR_APPEAL",
        review_notes: "Second look required.",
      });
    });
    expect(await screen.findByText(/AI decision overturned/)).toBeInTheDocument();
  });

  it("shows conflict guidance when no AI decision is available for the claim", async () => {
    const user = userEvent.setup();
    listMock.mockResolvedValue([]);
    submitMock.mockRejectedValue(
      new ApiError(
        409,
        "CONFLICT",
        "No AI decision is available for claim 'claim-test-001'.",
      ),
    );
    seedClaims([makeStoredClaim()]);

    renderReviewPage();
    await screen.findByText(/No human-review feedback has been recorded/i);

    await user.click(screen.getByRole("button", { name: /record review/i }));

    expect(
      await screen.findByText(/An AI decision is not available for this claim yet/i),
    ).toBeInTheDocument();
  });

  it("lists recorded reviews for the claim", async () => {
    listMock.mockResolvedValue([
      recordedReview({
        reviewer_action: "OVERRIDE",
        reviewer_verdict: "REJECT",
        overturned: true,
        reward_signal: -1,
        review_notes: "Escalation misapplied.",
      }),
    ]);
    seedClaims([makeStoredClaim()]);

    renderReviewPage();

    expect(await screen.findByText(/Escalation misapplied\./)).toBeInTheDocument();
    expect(screen.getByText("Overturned")).toBeInTheDocument();
    expect(screen.queryByText(/reward_signal/i)).not.toBeInTheDocument();
  });

  it("blocks review when the claim has no assessment result", () => {
    seedClaims([makeStoredClaim({ decision: null })]);

    renderReviewPage();

    expect(screen.getByText("No AI decision to review")).toBeInTheDocument();
  });
});
