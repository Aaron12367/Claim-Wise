import { describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { DashboardPage } from "../pages/DashboardPage";
import { HistoryPage } from "../pages/HistoryPage";
import {
  makeDecision,
  makeStoredClaim,
  makeSubmission,
  renderRoutes,
  seedClaims,
} from "./testUtils";

function claimWithVerdict(
  claimId: string,
  verdict: "APPROVE" | "REJECT" | "ESCALATE_FOR_APPEAL" | "INSUFFICIENT_INFO",
  policyId: string,
) {
  return makeStoredClaim({
    claim: makeSubmission({ claim_id: claimId, policy_id: policyId }),
    decision: makeDecision({ claim_id: claimId, verdict }),
  });
}

describe("HistoryPage", () => {
  it("renders stored claims and filters by verdict", async () => {
    const user = userEvent.setup();
    seedClaims([
      claimWithVerdict("claim-approved", "APPROVE", "POLICY-A"),
      claimWithVerdict("claim-rejected", "REJECT", "POLICY-B"),
    ]);

    renderRoutes("/history", [{ path: "/history", element: <HistoryPage /> }]);

    expect(screen.getAllByRole("row")).toHaveLength(3);
    expect(screen.getByText("POLICY-A")).toBeInTheDocument();
    expect(screen.getByText("POLICY-B")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Verdict"), "REJECT");

    expect(screen.getAllByRole("row")).toHaveLength(2);
    expect(screen.queryByText("POLICY-A")).not.toBeInTheDocument();
    expect(screen.getByText("POLICY-B")).toBeInTheDocument();
  });

  it("searches by policy ID and shows the empty state when nothing matches", async () => {
    const user = userEvent.setup();
    seedClaims([
      claimWithVerdict("claim-approved", "APPROVE", "POLICY-ALPHA"),
      claimWithVerdict("claim-rejected", "REJECT", "POLICY-BETA"),
    ]);

    renderRoutes("/history", [{ path: "/history", element: <HistoryPage /> }]);

    await user.type(screen.getByLabelText(/search claims/i), "BETA");

    expect(screen.getAllByRole("row")).toHaveLength(2);
    expect(screen.getByText("POLICY-BETA")).toBeInTheDocument();
    expect(screen.queryByText("POLICY-ALPHA")).not.toBeInTheDocument();

    await user.clear(screen.getByLabelText(/search claims/i));
    await user.type(screen.getByLabelText(/search claims/i), "does-not-exist");

    expect(screen.getByText("No matching claims")).toBeInTheDocument();
  });

  it("explains the history view when empty", () => {
    renderRoutes("/history", [{ path: "/history", element: <HistoryPage /> }]);

    expect(screen.getByText("No claims in this browser")).toBeInTheDocument();
    expect(screen.getByText(/Guest history shows claims submitted in this browser/i)).toBeInTheDocument();
  });
});

describe("DashboardPage", () => {
  it("aggregates verdict counts and links to claim history", () => {
    seedClaims([
      claimWithVerdict("claim-a", "APPROVE", "POLICY-A"),
      claimWithVerdict("claim-b", "REJECT", "POLICY-B"),
      claimWithVerdict("claim-c", "ESCALATE_FOR_APPEAL", "POLICY-C"),
      claimWithVerdict("claim-d", "INSUFFICIENT_INFO", "POLICY-D"),
    ]);

    renderRoutes("/", [{ path: "/", element: <DashboardPage /> }]);

    const totalCard = screen.getByText("Total claims").closest(".kpi");
    expect(totalCard).not.toBeNull();
    expect(within(totalCard as HTMLElement).getByText("4")).toBeInTheDocument();

    const summary = screen.getByLabelText("Claim summary");
    const insufficientCard = within(summary).getByText("Insufficient info").closest(".kpi");
    expect(insufficientCard).not.toBeNull();
    expect(within(insufficientCard as HTMLElement).getByText("1")).toBeInTheDocument();

    const approvedCard = within(summary).getByText("Approved").closest(".kpi");
    expect(approvedCard).not.toBeNull();
    expect(within(approvedCard as HTMLElement).getByText("1")).toBeInTheDocument();

    expect(screen.queryByText("Recent claims")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /browse claim history/i })).toHaveAttribute("href", "/history");
  });

  it("renders an empty state when there is no local history", () => {
    renderRoutes("/", [{ path: "/", element: <DashboardPage /> }]);

    expect(screen.getByText("Total claims")).toBeInTheDocument();
    expect(screen.queryByText(/backend/i)).not.toBeInTheDocument();
    const totalCard = screen.getByText("Total claims").closest(".kpi");
    expect(within(totalCard as HTMLElement).getByText("0")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /submit a claim/i })).toHaveAttribute("href", "/claims/new");
  });
});
