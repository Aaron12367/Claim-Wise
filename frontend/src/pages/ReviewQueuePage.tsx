import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { VerdictBadge } from "../components/claims/VerdictBadge";
import { Alert } from "../components/ui/Alert";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { StatCard } from "../components/ui/StatCard";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { formatAmount, formatDateTime, reasoningPoints } from "../lib/format";
import type { Verdict } from "../lib/types";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  ClauseIcon,
  FileIcon,
  ReviewIcon,
  ScaleIcon,
  XCircleIcon,
} from "../components/layout/icons";

type QueueFilter =
  | "ESCALATE_FOR_APPEAL"
  | "ALL"
  | "APPROVE"
  | "REJECT"
  | "INSUFFICIENT_INFO";

const FILTERS: { value: QueueFilter; label: string }[] = [
  { value: "ESCALATE_FOR_APPEAL", label: "Escalated" },
  { value: "ALL", label: "All decisions" },
  { value: "APPROVE", label: "Approved" },
  { value: "REJECT", label: "Rejected" },
  { value: "INSUFFICIENT_INFO", label: "Insufficient info" },
];

function decisionCounts(claims: ReturnType<typeof useClaimHistory>["claims"]) {
  return claims.reduce(
    (accumulator, claim) => {
      const verdict = claim.decision?.verdict;
      if (!verdict) {
        accumulator.awaiting += 1;
      } else if (verdict === "APPROVE") {
        accumulator.approved += 1;
      } else if (verdict === "REJECT") {
        accumulator.rejected += 1;
      } else if (verdict === "ESCALATE_FOR_APPEAL") {
        accumulator.escalated += 1;
      } else if (verdict === "INSUFFICIENT_INFO") {
        accumulator.insufficient += 1;
      }
      return accumulator;
    },
    { approved: 0, rejected: 0, escalated: 0, insufficient: 0, awaiting: 0 },
  );
}

export function ReviewQueuePage() {
  const { claims } = useClaimHistory();
  const [filter, setFilter] = useState<QueueFilter>("ESCALATE_FOR_APPEAL");

  const counts = useMemo(() => decisionCounts(claims), [claims]);
  const decisions = useMemo(
    () => claims.filter((claim) => claim.decision !== null),
    [claims],
  );
  const filtered = useMemo(() => {
    if (filter === "ALL") {
      return decisions;
    }
    return decisions.filter((claim) => claim.decision?.verdict === filter);
  }, [decisions, filter]);

  return (
    <div className="page review-queue-page">
      <PageHeader
        title="Human review"
        description="Confirm or override AI decisions. The original system verdict and reasoning are preserved with every review record."
        actions={
          <Link className="button button--secondary" to="/history">
            View claim history
          </Link>
        }
      />

      <Alert tone="info" title="Reviewer guidance">
        Confirm or override AI-assisted decisions. Each review is recorded with the
        original verdict and your notes for audit clarity.
      </Alert>

      <section className="stats-strip" aria-label="Review summary">
        <StatCard
          compact
          label="Escalated"
          value={counts.escalated}
          hint="Available for review"
          icon={<AlertTriangleIcon />}
          tone="escalate"
        />
        <StatCard
          compact
          label="Approved"
          value={counts.approved}
          hint="Can be confirmed"
          icon={<CheckCircleIcon />}
          tone="approve"
        />
        <StatCard
          compact
          label="Rejected"
          value={counts.rejected}
          hint="Can be overridden"
          icon={<XCircleIcon />}
          tone="reject"
        />
        <StatCard
          compact
          label="Insufficient info"
          value={counts.insufficient}
          hint="More information needed"
          icon={<ClauseIcon />}
          tone="insufficient"
        />
        <StatCard
          compact
          label="Awaiting assessment"
          value={counts.awaiting}
          hint="Not in this queue"
          icon={<ClockIcon />}
          tone="info"
        />
      </section>

      <Card padded={false} className="queue-card">
        <div className="card__inner-header">
          <CardHeader
            title="Decisions"
            description="Select a claim to record reviewer feedback."
            actions={
              <span className="queue-count">
                <ScaleIcon />
                {filtered.length} in view
              </span>
            }
          />
        </div>

        <div className="filter-bar" role="group" aria-label="Review queue filter">
          <span className="filter-bar__label">Filter</span>
          <div className="filter-bar__options">
            {FILTERS.map((option) => {
              const count =
                option.value === "ALL"
                  ? decisions.length
                  : option.value === "ESCALATE_FOR_APPEAL"
                    ? counts.escalated
                    : option.value === "APPROVE"
                      ? counts.approved
                      : option.value === "INSUFFICIENT_INFO"
                        ? counts.insufficient
                        : counts.rejected;
              const active = filter === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={active}
                  className={`filter-bar__button ${active ? "is-active" : ""}`}
                  onClick={() => setFilter(option.value)}
                >
                  <span>{option.label}</span>
                  <span className="filter-bar__count">{count}</span>
                </button>
              );
            })}
          </div>
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            title={
              filter === "ESCALATE_FOR_APPEAL"
                ? "No escalated claims right now"
                : "No decisions in this view"
            }
            description={
              filter === "ESCALATE_FOR_APPEAL"
                ? "Claims that need human attention will appear here when they are escalated."
                : "Choose another filter or submit a new claim to generate a decision."
            }
            action={
              <Link className="button button--primary" to="/claims/new">
                Submit a claim
              </Link>
            }
          />
        ) : (
          <ul className="queue-list">
            {filtered.map((claim) => {
              const verdict = claim.decision?.verdict as Verdict;
              const points = claim.decision
                ? reasoningPoints(claim.decision.reasoning, claim.decision.verdict)
                : [];
              const citationPages = [
                ...new Set(
                  (claim.decision?.assessment.compliance?.retrieved_chunks ?? [])
                    .map((chunk) => chunk.page_number)
                    .filter((page): page is number => typeof page === "number"),
                ),
              ].slice(0, 3);
              return (
                <li key={claim.claimId} className="queue-item">
                  <div className="queue-item__top">
                    <div className="queue-item__identity">
                      <span className="queue-item__icon" aria-hidden="true">
                        <FileIcon />
                      </span>
                      <div>
                        <Link
                          className="queue-item__id"
                          to={`/claims/${claim.claimId}`}
                        >
                          {claim.claimId.slice(0, 16)}…
                        </Link>
                        <p className="queue-item__meta">
                          {claim.claim.policy_id} · {formatAmount(claim.claim.claim_amount)}
                        </p>
                      </div>
                    </div>
                    <div className="queue-item__badges">
                      <VerdictBadge verdict={verdict} />
                      <span className="queue-item__date">
                        {formatDateTime(claim.claim.submitted_at)}
                      </span>
                    </div>
                  </div>

                  <div className="queue-item__summary">
                    <p className="queue-item__summary-title">Basis</p>
                    <ul className="queue-item__points">
                      {points.map((point) => (
                        <li key={point}>{point}</li>
                      ))}
                    </ul>
                    {citationPages.length > 0 ? (
                      <p className="queue-item__citations">
                        IRDAI citations:{" "}
                        {citationPages.map((page) => `page ${page}`).join(", ")}
                      </p>
                    ) : null}
                  </div>

                  <div className="queue-item__actions">
                    <Link
                      className="button button--primary button--sm"
                      to={`/claims/${claim.claimId}/review`}
                    >
                      <ReviewIcon />
                      Review decision
                    </Link>
                    <Link
                      className="button button--ghost button--sm"
                      to={`/claims/${claim.claimId}`}
                    >View result</Link>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}
