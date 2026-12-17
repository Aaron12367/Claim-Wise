import { Link } from "react-router-dom";
import type { ReactNode } from "react";

import { formatAmount, formatDateTime, verdictLabel } from "../../lib/format";
import type { StoredClaim } from "../../lib/storage";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
} from "../layout/icons";

interface ActivityItem {
  key: string;
  claimId: string;
  title: string;
  detail: string;
  time: string;
  tone: "approve" | "reject" | "escalate" | "neutral";
  icon: ReactNode;
}

function buildActivity(claims: StoredClaim[]): ActivityItem[] {
  return claims
    .map((claim) => {
      if (claim.decision) {
        const verdict = claim.decision.verdict;
        return {
          key: `${claim.claimId}-decision`,
          claimId: claim.claimId,
          title: "Assessment completed",
          detail: `${verdictLabel(verdict)} · ${claim.claim.policy_id}`,
          time: claim.updatedAt,
          tone:
            verdict === "APPROVE"
              ? ("approve" as const)
              : verdict === "REJECT"
                ? ("reject" as const)
                : ("escalate" as const),
          icon: <CheckCircleIcon />,
        };
      }

      if (claim.assessmentError) {
        return {
          key: `${claim.claimId}-error`,
          claimId: claim.claimId,
          title: "Assessment unavailable",
          detail: `${claim.assessmentError.code} · ${claim.claim.policy_id}`,
          time: claim.updatedAt,
          tone: "escalate" as const,
          icon: <AlertTriangleIcon />,
        };
      }

      return {
        key: `${claim.claimId}-intake`,
        claimId: claim.claimId,
        title: "Claim submitted",
        detail: `${formatAmount(claim.claim.claim_amount)} · ${claim.claim.policy_id}`,
        time: claim.claim.submitted_at,
        tone: "neutral" as const,
        icon: <ClockIcon />,
      };
    })
    .sort((a, b) => new Date(b.time).getTime() - new Date(a.time).getTime())
    .slice(0, 5);
}

export function ActivityFeed({ claims }: { claims: StoredClaim[] }) {
  const activity = buildActivity(claims);

  if (activity.length === 0) {
    return (
      <p className="muted">
        No activity yet. Submit a claim to see intake and assessment events here.
      </p>
    );
  }

  return (
    <ul className="activity-feed">
      {activity.map((item) => (
        <li key={item.key} className="activity-feed__item">
          <span
            className={`activity-feed__icon activity-feed__icon--${item.tone}`}
            aria-hidden="true"
          >
            {item.icon}
          </span>
          <div className="activity-feed__body">
            <div className="activity-feed__line">
              <Link
                className="activity-feed__title"
                to={`/claims/${item.claimId}`}
              >
                {item.title}
              </Link>
              <span className="activity-feed__time">
                {formatDateTime(item.time)}
              </span>
            </div>
            <p className="activity-feed__detail">{item.detail}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}
