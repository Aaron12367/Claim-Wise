import { describe, expect, it, vi } from "vitest";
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

vi.mock("../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../lib/api")>();
  return { ...actual, checkHealth: vi.fn() };
});

import { checkHealth } from "../lib/api";

const healthMock = vi.mocked(checkHealth);

function claimWithVerdict(
  claimId: string,
  verdict: "APPROVE" | "REJECT" | "ESCALATE_FOR_APPEAL",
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

  it("explains the browser-local history limitation when empty", () => {
    renderRoutes("/history", [{ path: "/history", element: <HistoryPage /> }]);

    expect(screen.getByText("No claims in this browser")).toBeInTheDocument();
    expect(screen.getByText(/browser-local snapshots/i)).toBeInTheDocument();
  });
});

describe("DashboardPage", () => {
  it("shows backend status and aggregates verdict counts", async () => {
    healthMock.mockResolvedValue({
      service: "AI Claim Fighter API",
      version: "0.1.0",
      environment: "test",
      timestamp: "2026-01-01T00:00:00Z",
    });
    seedClaims([
      claimWithVerdict("claim-a", "APPROVE", "POLICY-A"),
      claimWithVerdict("claim-b", "REJECT", "POLICY-B"),
      claimWithVerdict("claim-c", "ESCALATE_FOR_APPEAL", "POLICY-C"),
    ]);

    renderRoutes("/", [{ path: "/", element: <DashboardPage /> }]);

    expect(await screen.findByText("Backend connected")).toBeInTheDocument();
    expect(screen.getByText(/AI Claim Fighter API/)).toBeInTheDocument();

    const totalCard = screen.getByText("Total claims").closest(".kpi");
    expect(totalCard).not.toBeNull();
    expect(within(totalCard as HTMLElement).getByText("3")).toBeInTheDocument();

    const summary = screen.getByLabelText("Claim summary");
    const approvedCard = within(summary).getByText("Approved").closest(".kpi");
    expect(approvedCard).not.toBeNull();
    expect(within(approvedCard as HTMLElement).getByText("1")).toBeInTheDocument();

    expect(screen.getByText("Recent claims")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /view all/i })).toBeInTheDocument();
  });

  it("reports an unavailable backend", async () => {
    healthMock.mockRejectedValue(
      new Error("Cannot reach the backend. Check that the FastAPI server is running."),
    );

    renderRoutes("/", [{ path: "/", element: <DashboardPage /> }]);

    expect(await screen.findByText("Backend unavailable")).toBeInTheDocument();
    expect(screen.getByText(/Cannot reach the backend/)).toBeInTheDocument();
  });
});
