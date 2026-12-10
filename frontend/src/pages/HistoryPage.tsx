import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ClaimTable } from "../components/claims/ClaimTable";
import { Alert } from "../components/ui/Alert";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";

type Filter = "ALL" | "APPROVE" | "REJECT" | "ESCALATE_FOR_APPEAL" | "AWAITING";

export function HistoryPage() {
  const { claims } = useClaimHistory();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");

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
        eyebrow="History"
        title="Claim history"
        description="Previously submitted claims and the decisions returned by the backend, stored in this browser."
        actions={
          <Link className="button button--primary" to="/claims/new">
            Submit a claim
          </Link>
        }
      />

      <Alert tone="info" title="Where this history comes from">
        The backend currently provides intake, assessment, and review endpoints but
        no claim list endpoint. This page therefore reads browser-local snapshots of
        real API responses. Server restarts or clearing browser storage will not
        remove these rows, but another browser or device will not show them.
      </Alert>

      <Card padded={false}>
        <div className="toolbar">
          <div className="toolbar__search">
            <label className="sr-only" htmlFor="history-search">
              Search claims
            </label>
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
              <option value="AWAITING">Awaiting assessment</option>
            </select>
          </div>
        </div>

        {claims.length === 0 ? (
          <EmptyState
            title="No claims in this browser"
            description="Submit a claim to populate the history."
            action={
              <Link className="button button--primary" to="/claims/new">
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
          <ClaimTable claims={filtered} />
        )}
      </Card>
    </div>
  );
}
