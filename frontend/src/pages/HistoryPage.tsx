import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ClaimTable } from "../components/claims/ClaimTable";
import { Alert } from "../components/ui/Alert";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { StatCard } from "../components/ui/StatCard";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { useAuth } from "../context/AuthContext";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  PlusIcon,
  SearchIcon,
  ShieldIcon,
  XCircleIcon,
} from "../components/layout/icons";

type Filter =
  | "ALL"
  | "APPROVE"
  | "REJECT"
  | "ESCALATE_FOR_APPEAL"
  | "INSUFFICIENT_INFO"
  | "AWAITING";

export function HistoryPage() {
  const { claims, loading } = useClaimHistory();
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");

  const counts = useMemo(
    () =>
      claims.reduce(
        (accumulator, claim) => {
          accumulator.total += 1;
          if (claim.decision?.verdict === "APPROVE") {
            accumulator.approved += 1;
          } else if (claim.decision?.verdict === "REJECT") {
            accumulator.rejected += 1;
          } else if (claim.decision?.verdict === "ESCALATE_FOR_APPEAL") {
            accumulator.escalated += 1;
          } else if (claim.decision?.verdict === "INSUFFICIENT_INFO") {
            accumulator.insufficient += 1;
          } else {
            accumulator.awaiting += 1;
          }
          return accumulator;
        },
        { total: 0, approved: 0, rejected: 0, escalated: 0, insufficient: 0, awaiting: 0 },
      ),
    [claims],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return claims.filter((claim) => {
      const verdict = claim.decision?.verdict;
      const matchesFilter =
        filter === "ALL"
          ? true
          : filter === "AWAITING"
            ? !verdict
            : verdict === filter;

      if (!matchesFilter) {
        return false;
      }
      if (!needle) {
        return true;
      }
      return (
        claim.claimId.toLowerCase().includes(needle) ||
        claim.claim.policy_id.toLowerCase().includes(needle) ||
        claim.claim.diagnosis_code.toLowerCase().includes(needle)
      );
    });
  }, [claims, filter, query]);

  return (
    <div className="page">
      <PageHeader
        title="Claim history"
        description="Review past claims, decisions, and outcomes in one place."
        actions={
          <Link className="button button--primary" to="/claims/new">
            <PlusIcon />
            Submit a claim
          </Link>
        }
      />

      <section className="stats-strip" aria-label="History summary">
        <StatCard
          compact
          label="Total"
          value={counts.total}
          hint="All claims"
          icon={<ShieldIcon />}
          tone="neutral"
        />
        <StatCard
          compact
          label="Approved"
          value={counts.approved}
          hint="Approved claims"
          icon={<CheckCircleIcon />}
          tone="approve"
        />
        <StatCard
          compact
          label="Rejected"
          value={counts.rejected}
          hint="Verdict REJECT"
          icon={<XCircleIcon />}
          tone="reject"
        />
        <StatCard
          compact
          label="Escalated"
          value={counts.escalated}
          hint="Needs review"
          icon={<AlertTriangleIcon />}
          tone="escalate"
        />
        <StatCard
          compact
          label="Insufficient info"
          value={counts.insufficient}
          hint="More information needed"
          icon={<AlertTriangleIcon />}
          tone="insufficient"
        />
        <StatCard
          compact
          label="Awaiting"
          value={counts.awaiting}
          hint="No decision yet"
          icon={<ClockIcon />}
          tone="info"
        />
      </section>

      <Alert tone="info" title="History view">
        {user ? "This view shows claims saved under your signed-in account." :
          "Guest history shows claims submitted in this browser. Sign in to save new claims under your account."}
      </Alert>

      <Card padded={false} className="history-card">
        <div className="toolbar">
          <div className="toolbar__search">
            <label className="sr-only" htmlFor="history-search">
              Search claims
            </label>
            <span className="toolbar__search-icon" aria-hidden="true">
              <SearchIcon />
            </span>
            <input
              id="history-search"
              type="search"
              placeholder="Search by claim ID, policy, or diagnosis…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <div className="toolbar__filter">
            <label htmlFor="history-filter">Verdict</label>
            <select
              id="history-filter"
              value={filter}
              onChange={(event) => setFilter(event.target.value as Filter)}
            >
              <option value="ALL">All claims</option>
              <option value="APPROVE">Approved</option>
              <option value="REJECT">Rejected</option>
              <option value="ESCALATE_FOR_APPEAL">Escalate for appeal</option>
              <option value="INSUFFICIENT_INFO">Insufficient information</option>
              <option value="AWAITING">Awaiting assessment</option>
            </select>
          </div>
        </div>

        {loading ? <p role="status">Loading your saved history…</p> : claims.length === 0 ? (
          <EmptyState
            title={user ? "No claims in your account" : "No claims in this browser"}
            description="Submit a claim to populate the history."
            action={
              <Link className="button button--primary" to="/claims/new">
                <PlusIcon />
                Submit a claim
              </Link>
            }
          />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No matching claims"
            description="Adjust the search text or verdict filter."
          />
        ) : (
          <>
            <div className="table-meta">
              <span>
                Showing <strong>{filtered.length}</strong> of{" "}
                <strong>{claims.length}</strong> claims
              </span>
              {query || filter !== "ALL" ? (
                <button
                  type="button"
                  className="text-button text-button--neutral"
                  onClick={() => {
                    setQuery("");
                    setFilter("ALL");
                  }}
                >
                  Clear filters
                </button>
              ) : null}
            </div>
            <div className="table-scroll" tabIndex={0} aria-label="Claims table">
              <ClaimTable claims={filtered} />
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
