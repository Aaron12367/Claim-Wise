import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ClaimTable } from "../components/claims/ClaimTable";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { Alert } from "../components/ui/Alert";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { checkHealth, describeApiError } from "../lib/api";

type HealthState =
  | { state: "loading" }
  | { state: "online"; service: string; environment: string }
  | { state: "offline"; message: string };

export function DashboardPage() {
  const { claims } = useClaimHistory();
  const [health, setHealth] = useState<HealthState>({ state: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    checkHealth(controller.signal)
      .then((data) =>
        setHealth({
          state: "online",
          service: data.service,
          environment: data.environment,
        }),
      )
      .catch((caught: unknown) => {
        if (caught instanceof DOMException && caught.name === "AbortError") {
          return;
        }
        setHealth({ state: "offline", message: describeApiError(caught).message });
      });
    return () => controller.abort();
  }, []);

  const counts = useMemo(() => {
    return claims.reduce(
      (accumulator, claim) => {
        accumulator.total += 1;
        if (claim.decision?.verdict === "APPROVE") {
          accumulator.approved += 1;
        } else if (claim.decision?.verdict === "REJECT") {
          accumulator.rejected += 1;
        } else if (claim.decision?.verdict === "ESCALATE_FOR_APPEAL") {
          accumulator.escalated += 1;
        } else {
          accumulator.awaiting += 1;
        }
        return accumulator;
      },
      { total: 0, approved: 0, rejected: 0, escalated: 0, awaiting: 0 },
    );
  }, [claims]);

  const recent = claims.slice(0, 5);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Overview"
        title="Claims dashboard"
        description="Track submissions, assessment outcomes, and review activity. All figures come from real backend responses saved in this browser."
        actions={
          <Link className="button button--primary" to="/claims/new">
            Submit a claim
          </Link>
        }
      />

      <div className="health-row">
        {health.state === "loading" ? (
          <Alert tone="info">Checking backend availability…</Alert>
        ) : health.state === "online" ? (
          <Alert tone="success" title="Backend connected">
            {health.service} · {health.environment}
          </Alert>
        ) : (
          <Alert tone="warning" title="Backend unavailable">
            {health.message}
          </Alert>
        )}
      </div>

      <section className="kpi-grid" aria-label="Claim summary">
        <Card className="kpi">
          <p className="kpi__label">Total claims</p>
          <p className="kpi__value">{counts.total}</p>
          <p className="kpi__help">Stored in this browser</p>
        </Card>
        <Card className="kpi kpi--approve">
          <p className="kpi__label">Approved</p>
          <p className="kpi__value">{counts.approved}</p>
          <p className="kpi__help">Verdict APPROVE</p>
        </Card>
        <Card className="kpi kpi--reject">
          <p className="kpi__label">Rejected</p>
          <p className="kpi__value">{counts.rejected}</p>
          <p className="kpi__help">Verdict REJECT</p>
        </Card>
        <Card className="kpi kpi--escalate">
          <p className="kpi__label">Escalated</p>
          <p className="kpi__value">{counts.escalated}</p>
          <p className="kpi__help">Verdict ESCALATE_FOR_APPEAL</p>
        </Card>
        <Card className="kpi">
          <p className="kpi__label">Awaiting assessment</p>
          <p className="kpi__value">{counts.awaiting}</p>
          <p className="kpi__help">No decision stored yet</p>
        </Card>
      </section>

      <Card padded={false}>
        <div className="card__inner-header">
          <CardHeader
            title="Recent claims"
            description="Latest submissions from this browser."
            actions={
              claims.length > 0 ? (
                <Link className="text-link" to="/history">
                  View all
                </Link>
              ) : null
            }
          />
        </div>
        {recent.length === 0 ? (
          <EmptyState
            title="No claims yet"
            description="Submit a claim to run the intake, assessment, and conditional IRDAI compliance workflow."
            action={
              <Link className="button button--primary" to="/claims/new">
                Submit your first claim
              </Link>
            }
          />
        ) : (
          <ClaimTable claims={recent} />
        )}
      </Card>

      <Card>
        <CardHeader
          title="How the workflow runs"
          description="The UI only displays what the backend returns."
        />
        <ol className="workflow-steps">
          <li>
            <strong>Intake</strong> — claim amount, diagnosis code, policy ID, and
            supporting documents are validated by FastAPI.
          </li>
          <li>
            <strong>ML assessment</strong> — the LangGraph workflow calls the Naive
            Bayes first-pass classifier and the structured risk/fraud model.
          </li>
          <li>
            <strong>Conditional compliance</strong> — flagged or uncertain claims go
            through IRDAI RAG retrieval; confident approvals can skip it.
          </li>
          <li>
            <strong>Decision</strong> — the workflow returns APPROVE, REJECT, or
            ESCALATE_FOR_APPEAL with reasoning.
          </li>
          <li>
            <strong>Human review</strong> — a reviewer can confirm or override the AI
            verdict; feedback is stored by the backend.
          </li>
        </ol>
        <div className="hero-actions">
          <Link className="button button--secondary" to="/claims/new">
            Start a new claim
          </Link>
        </div>
      </Card>
    </div>
  );
}
