import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ClaimSubNav } from "../components/claims/ClaimSubNav";
import { VerdictBadge } from "../components/claims/VerdictBadge";
import { ReviewForm } from "../components/review/ReviewForm";
import { ReviewList } from "../components/review/ReviewList";
import { Alert } from "../components/ui/Alert";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { userFacingReasoning } from "../lib/format";
import type { HumanReview } from "../lib/types";
import { ScaleIcon } from "../components/layout/icons";

export function ReviewPage() {
  const { claimId = "" } = useParams();
  const { getClaim } = useClaimHistory();
  const claim = getClaim(claimId);
  const [refreshKey, setRefreshKey] = useState(0);
  const [lastRecorded, setLastRecorded] = useState<HumanReview | null>(null);

  if (!claim) {
    return (
      <div className="page page--narrow">
        <PageHeader title="Claim not found" />
        <Card>
          <EmptyState
            title="This claim is not in the browser history"
            description="Open the claim from the history page before reviewing it."
            action={
              <Link className="button button--primary" to="/history">
                View claim history
              </Link>
            }
          />
        </Card>
      </div>
    );
  }

  if (!claim.decision) {
    return (
      <div className="page page--narrow">
        <PageHeader title="Review unavailable" />
        <Card>
          <Alert tone="warning" title="No AI decision to review">
            The claim has no assessment result in this browser. Run or retry the
            assessment first.
          </Alert>
          <div className="hero-actions">
            <Link className="button button--primary" to={`/claims/${claim.claimId}`}>
              Open claim result
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  function handleRecorded(review: HumanReview) {
    setLastRecorded(review);
    setRefreshKey((value) => value + 1);
  }

  return (
    <div className="page">
      <PageHeader
        title="Human review"
        description={`Claim ${claim.claim.claim_id}`}
        actions={
          <div className="button-row">
            <Link className="button button--secondary" to="/review">
              Review queue
            </Link>
            <Link
              className="button button--secondary"
              to={`/claims/${claim.claim.claim_id}`}
            >
              Back to result
            </Link>
          </div>
        }
      />

      <ClaimSubNav claimId={claim.claim.claim_id} />

      <Card className="review-headline">
        <div className="review-headline__main">
          <span className="review-headline__icon" aria-hidden="true">
            <ScaleIcon />
          </span>
          <div>
            <p className="review-headline__label">System verdict under review</p>
            <div className="review-system">
              <VerdictBadge verdict={claim.decision.verdict} size="large" />
              <code className="review-system__code">{claim.decision.verdict}</code>
            </div>
            <p className="review-system__reasoning">
              {userFacingReasoning(claim.decision.reasoning, claim.decision.verdict)}
            </p>
          </div>
        </div>
        <Link className="text-link" to={`/claims/${claim.claim.claim_id}`}>
          Open full result
        </Link>
      </Card>

      {lastRecorded ? (
        <Alert tone="success" title="Review recorded">
          {lastRecorded.reviewer_action} · reviewer verdict{" "}
          {lastRecorded.reviewer_verdict}
          {lastRecorded.overturned ? " · AI decision overturned" : " · AI decision confirmed"}
          .
        </Alert>
      ) : null}

      <div className="review-layout">
        <Card className="review-layout__main">
          <CardHeader
            title="Submit reviewer feedback"
            description="Your decision is recorded for audit tracking. Agreement gives a bounded reward to the retrieval strategy only; it does not retrain models or change verdicts."
          />
          <ReviewForm
            claimId={claim.claim.claim_id}
            systemVerdict={claim.decision.verdict}
            onRecorded={handleRecorded}
          />
        </Card>

        <Card className="review-layout__aside">
          <CardHeader
            title="Recorded reviews"
            description="Review history recorded for this claim."
          />
          <ReviewList claimId={claim.claim.claim_id} refreshKey={refreshKey} />
        </Card>
      </div>
    </div>
  );
}
