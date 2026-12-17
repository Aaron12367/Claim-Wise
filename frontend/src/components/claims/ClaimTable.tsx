import { Link } from "react-router-dom";

import { formatAmount, formatDateTime } from "../../lib/format";
import type { StoredClaim } from "../../lib/storage";
import { FileIcon } from "../layout/icons";
import { StatusBadge } from "./StatusBadge";
import { VerdictBadge } from "./VerdictBadge";

export function ClaimTable({ claims }: { claims: StoredClaim[] }) {
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th scope="col">Claim</th>
            <th scope="col">Submitted</th>
            <th scope="col">Amount</th>
            <th scope="col">Policy</th>
            <th scope="col">Status</th>
            <th scope="col">Verdict</th>
            <th scope="col">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {claims.map((claim) => (
            <tr key={claim.claimId}>
              <td>
                <div className="claim-cell">
                  <span className="claim-cell__icon" aria-hidden="true">
                    <FileIcon />
                  </span>
                  <span>
                    <Link className="table-link" to={`/claims/${claim.claimId}`}>
                      {claim.claimId.slice(0, 12)}…
                    </Link>
                    <span className="table-subtext">{claim.claim.diagnosis_code}</span>
                  </span>
                </div>
              </td>
              <td className="table-date">{formatDateTime(claim.claim.submitted_at)}</td>
              <td className="numeric">{formatAmount(claim.claim.claim_amount)}</td>
              <td>
                <span className="policy-chip">{claim.claim.policy_id}</span>
              </td>
              <td>
                <StatusBadge claim={claim} />
              </td>
              <td>
                <VerdictBadge verdict={claim.decision?.verdict ?? null} />
              </td>
              <td className="table-actions">
                <Link
                  className="table-action"
                  to={`/claims/${claim.claimId}`}
                  aria-label={`View claim ${claim.claimId}`}
                >
                  View
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
