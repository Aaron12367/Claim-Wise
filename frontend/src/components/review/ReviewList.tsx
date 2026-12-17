import { useEffect, useState } from "react";

import { describeApiError, listHumanReviews } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import type { HumanReview } from "../../lib/types";
import { Alert } from "../ui/Alert";
import { Badge } from "../ui/Badge";
import { LoadingBlock } from "../ui/Spinner";
import { VerdictBadge } from "../claims/VerdictBadge";

interface ReviewListProps {
  claimId: string;
  refreshKey: number;
}

export function ReviewList({ claimId, refreshKey }: ReviewListProps) {
  const [reviews, setReviews] = useState<HumanReview[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setReviews(null);
    setError(null);

    listHumanReviews(claimId, controller.signal)
      .then((records) => setReviews(records))
      .catch((caught: unknown) => {
        if (caught instanceof DOMException && caught.name === "AbortError") {
          return;
        }
        setError(describeApiError(caught).message);
      });

    return () => controller.abort();
  }, [claimId, refreshKey]);

  if (error) {
    return (
      <Alert tone="warning" title="Could not load review history">
        {error}
      </Alert>
    );
  }

  if (reviews === null) {
    return <LoadingBlock label="Loading review records…" />;
  }

  if (reviews.length === 0) {
    return (
      <p className="muted">
        No human-review feedback has been recorded for this claim yet.
      </p>
    );
  }

  return (
    <ul className="review-list">
      {reviews.map((review, index) => (
        <li key={`${review.recorded_at}-${index}`} className="review-item">
          <div className="review-item__head">
            <div className="badge-row">
              <Badge tone={review.reviewer_action === "OVERRIDE" ? "escalate" : "approve"}>
                {review.reviewer_action}
              </Badge>
              <VerdictBadge verdict={review.reviewer_verdict} />
              {review.overturned ? <Badge tone="reject">Overturned</Badge> : null}
            </div>
            <span className="muted">{formatDateTime(review.recorded_at)}</span>
          </div>
          <p className="review-item__meta">
            AI verdict: <strong>{review.system_verdict}</strong>
            {review.review_notes ? ` · ${review.review_notes}` : ""}
          </p>
          <p className="review-item__meta muted">
            reward_signal: {review.reward_signal === null ? "not recorded" : review.reward_signal}
          </p>
        </li>
      ))}
    </ul>
  );
}
