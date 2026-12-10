import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { VerdictBadge } from "../components/claims/VerdictBadge";
import { ReviewForm } from "../components/review/ReviewForm";
import { ReviewList } from "../components/review/ReviewList";
import { Alert } from "../components/ui/Alert";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import type { HumanReview } from "../lib/types";

export function ReviewPage() {
  const { claimId = "" } = useParams();
  const { getClaim } = useClaimHistory();
  const claim = getClaim(claimId);
  const [refreshKey, setRefreshKey] = useState(0);
  const [lastRecorded, setLastRecorded] = useState<HumanReview | null>(null);

  if (!claim) {
    return (
      <div className="page page--narrow">
        <PageHeader eyebrow="Human review" title="Claim not found" />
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
        <PageHeader eyebrow="Human review" title="Review unavailable" />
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
    <div className="page page--narrow">
      <PageHeader
        eyebrow="Human review"
        title="Review decision"
        description={`Claim ${claim.claim.claim_id}`}
        actions={
          <Link className="button button--secondary" to={`/claims/${claim.claim.claim_id}`}>
            Back to result
          </Link>
        }
      />

      <Card>
        <CardHeader
          title="AI decision under review"
          description="The original verdict and reasoning are preserved with the review record."
        />
        <div className="review-system">
          <VerdictBadge verdict={claim.decision.verdict} />
          <code className="review-system__code">{claim.decision.verdict}</code>
        </div>
        <p className="review-system__reasoning">{claim.decision.reasoning}</p>
      </Card>

      {lastRecorded ? (
        <Alert tone="success" title="Review recorded">
          {lastRecorded.reviewer_action} · reviewer verdict{" "}
          {lastRecorded.reviewer_verdict}
          {lastRecorded.overturned ? " · AI decision overturned" : " · AI decision confirmed"}
          .
        </Alert>
      ) : null}

      <Card>
        <CardHeader
          title="Submit reviewer feedback"
          description="Recorded append-only by the backend. reward_signal remains null; no RL or automatic retraining runs."
        />
        <ReviewForm
          claimId={claim.claim.claim_id}
          systemVerdict={claim.decision.verdict}
          onRecorded={handleRecorded}
        />
      </Card>

      <Card>
        <CardHeader
          title="Recorded reviews"
          description="Loaded from the backend for this claim."
        />
        <ReviewList claimId={claim.claim.claim_id} refreshKey={refreshKey} />
      </Card>
    </div>
  );
}
