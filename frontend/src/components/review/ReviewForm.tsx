import { useState, type FormEvent } from "react";

import { describeApiError, submitHumanReview } from "../../lib/api";
import type {
  HumanReview,
  ReviewerAction,
  Verdict,
} from "../../lib/types";
import { VERDICT_OPTIONS } from "../../lib/types";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Field } from "../ui/Field";

interface ReviewFormProps {
  claimId: string;
  systemVerdict: Verdict;
  onRecorded: (review: HumanReview) => void;
}

function alternateVerdict(verdict: Verdict): Verdict {
  return verdict === "ESCALATE_FOR_APPEAL" ? "APPROVE" : "ESCALATE_FOR_APPEAL";
}

export function ReviewForm({ claimId, systemVerdict, onRecorded }: ReviewFormProps) {
  const [action, setAction] = useState<ReviewerAction>("CONFIRM");
  const [verdict, setVerdict] = useState<Verdict>(systemVerdict);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleActionChange(nextAction: ReviewerAction) {
    setAction(nextAction);
    setVerdict(nextAction === "CONFIRM" ? systemVerdict : alternateVerdict(systemVerdict));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (action === "CONFIRM" && verdict !== systemVerdict) {
      setError("CONFIRM requires the reviewer verdict to match the AI verdict.");
      return;
    }
    if (action === "OVERRIDE" && verdict === systemVerdict) {
      setError("OVERRIDE requires a reviewer verdict different from the AI verdict.");
      return;
    }
    if (notes.length > 5000) {
      setError("Review notes must be at most 5,000 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const review = await submitHumanReview(claimId, {
        reviewer_action: action,
        reviewer_verdict: verdict,
        review_notes: notes.trim() ? notes.trim() : null,
      });
      onRecorded(review);
      setNotes("");
    } catch (caught) {
      const described = describeApiError(caught);
      if (described.code === "CONFLICT") {
        setError(
          "An AI decision is not available for this claim yet. Run the assessment first, then submit the review.",
        );
      } else {
        setError(described.message);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      {error ? (
        <Alert tone="error" title="Review not recorded">
          {error}
        </Alert>
      ) : null}

      <div className="form-grid">
        <Field
          label="Reviewer action"
          htmlFor="review-action"
          required
          hint="CONFIRM keeps the AI verdict; OVERRIDE replaces it with your verdict."
        >
          <select
            id="review-action"
            value={action}
            onChange={(event) => handleActionChange(event.target.value as ReviewerAction)}
          >
            <option value="CONFIRM">CONFIRM — agree with the AI verdict</option>
            <option value="OVERRIDE">OVERRIDE — replace the AI verdict</option>
          </select>
        </Field>

        <Field
          label="Reviewer verdict"
          htmlFor="review-verdict"
          required
          hint={
            action === "CONFIRM"
              ? "Locked to the AI verdict because this is a confirmation."
              : "Must differ from the AI verdict."
          }
        >
          <select
            id="review-verdict"
            value={verdict}
            disabled={action === "CONFIRM"}
            onChange={(event) => setVerdict(event.target.value as Verdict)}
          >
            {VERDICT_OPTIONS.map((option) => (
              <option
                key={option.value}
                value={option.value}
                disabled={action === "OVERRIDE" && option.value === systemVerdict}
              >
                {option.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <Field
        label="Review notes"
        htmlFor="review-notes"
        hint="Optional. Stored with the review record as audit context (max 5,000 characters)."
      >
        <textarea
          id="review-notes"
          rows={4}
          maxLength={5000}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Explain the basis for confirming or overriding the AI decision."
        />
      </Field>

      <div className="form-actions">
        <Button type="submit" loading={submitting}>
          Record review
        </Button>
        <span className="muted">
          Agreement is stored as a +1/−1 reward for the retrieval strategy only; it does not change this verdict.
        </span>
      </div>
    </form>
  );
}
