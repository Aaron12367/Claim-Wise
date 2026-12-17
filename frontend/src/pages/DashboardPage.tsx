import { useMemo } from "react";
import { Link } from "react-router-dom";

import { VerdictDonut } from "../components/dashboard/VerdictDonut";
import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { StatCard } from "../components/ui/StatCard";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { PlusIcon, ShieldIcon, ScaleIcon, GavelIcon, ClauseIcon } from "../components/layout/icons";

export function DashboardPage() {
  const { claims } = useClaimHistory();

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
        } else if (claim.decision?.verdict === "INSUFFICIENT_INFO") {
          accumulator.insufficient += 1;
        } else {
          accumulator.awaiting += 1;
        }
        return accumulator;
      },
      { total: 0, approved: 0, rejected: 0, escalated: 0, insufficient: 0, awaiting: 0 },
    );
  }, [claims]);

  const assessed = counts.total - counts.awaiting;

  return (
    <div className="page dashboard-page">
      <section className="kpi-grid" aria-label="Claim summary">
        <StatCard label="Total claims" value={counts.total} icon={<ShieldIcon />} tone="neutral" />
        <StatCard label="Approved" value={counts.approved} icon={<GavelIcon />} tone="approve" />
        <StatCard label="Rejected" value={counts.rejected} icon={<GavelIcon />} tone="reject" />
        <StatCard label="Escalated" value={counts.escalated} icon={<ScaleIcon />} tone="escalate" />
        <StatCard label="Insufficient info" value={counts.insufficient} icon={<ClauseIcon />} tone="insufficient" />
        <StatCard label="Awaiting" value={counts.awaiting} icon={<ClauseIcon />} tone="info" />
      </section>

      <div className="dash-grid dash-grid--split">
        <Card padded={false} className="dash-panel">
          <CardHeader
            title="Verdict distribution"
            description="Breakdown of claim outcomes across the docket."
            actions={
              <div className="badge-row">
                <Badge tone="info">{assessed} assessed</Badge>
              </div>
            }
          />
          <VerdictDonut
            counts={{
              approve: counts.approved,
              reject: counts.rejected,
              escalate: counts.escalated,
              insufficient: counts.insufficient,
              awaiting: counts.awaiting,
            }}
          />
        </Card>

        <Card padded={false} className="dash-panel action-center">
          <CardHeader
            title="Next steps"
            description="File a new claim, inspect regulatory citations, or record a reviewer decision."
          />
          <div className="action-list">
            <Link className="action-item" to="/claims/new">
              <span className="action-item__icon action-item__icon--info" aria-hidden="true">
                <PlusIcon />
              </span>
              <span className="action-item__body">
                <span className="action-item__title">Submit a claim</span>
                <span className="action-item__hint">
                  Enter policy details, diagnosis code, and supporting documents for an IRDAI check
                </span>
              </span>
            </Link>
            <Link className="action-item" to="/review">
              <span className="action-item__icon action-item__icon--escalate" aria-hidden="true">
                <ScaleIcon />
              </span>
              <span className="action-item__body">
                <span className="action-item__title">Human review queue</span>
                <span className="action-item__hint">
                  {counts.escalated > 0
                    ? `${counts.escalated} escalated claim${
                        counts.escalated === 1 ? "" : "s"
                      } ready for reviewer sign-off`
                    : "All escalated claims have been reviewed"}
                </span>
              </span>
            </Link>
            <Link className="action-item" to="/history">
              <span className="action-item__icon action-item__icon--neutral" aria-hidden="true">
                <ShieldIcon />
              </span>
              <span className="action-item__body">
                <span className="action-item__title">Browse claim history</span>
                <span className="action-item__hint">
                  Filter past filings by verdict or search by policy ID
                </span>
              </span>
            </Link>
          </div>
        </Card>
      </div>


    </div>
  );
}
