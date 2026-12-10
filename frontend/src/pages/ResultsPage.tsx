import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { CompliancePanel } from "../components/claims/CompliancePanel";
import { DocumentList } from "../components/claims/DocumentList";
import { ScoreCard } from "../components/claims/ScoreCard";
import { StatusBadge } from "../components/claims/StatusBadge";
import { VerdictBadge } from "../components/claims/VerdictBadge";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { assessClaim, describeApiError } from "../lib/api";
import {
  formatAmount,
  formatDateTime,
  formatScore,
  verdictLabel,
  verdictTone,
} from "../lib/format";

export function ResultsPage() {
  const { claimId = "" } = useParams();
  const { getClaim, updateClaim } = useClaimHistory();
  const claim = getClaim(claimId);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  if (!claim) {
    return (
      <div className="page page--narrow">
        <PageHeader eyebrow="Claim result" title="Claim not found" />
        <Card>
          <EmptyState
            title="This claim is not in the browser history"
            description={
              <>
                The current backend exposes no claim lookup endpoint, so results are
                read from the browser-local snapshot created when the claim was
                submitted. Clear browser storage, a different browser, or a different
                device will not have this record.
              </>
            }
            action={
              <div className="button-row">
                <Link className="button button--primary" to="/claims/new">
                  Submit a claim
                </Link>
                <Link className="button button--secondary" to="/history">
                  View claim history
                </Link>
              </div>
            }
          />
        </Card>
      </div>
    );
  }

  const decision = claim.decision;

  async function retryAssessment() {
    if (!claim || retrying) {
      return;
    }
    setRetrying(true);
    setRetryError(null);
    try {
      const result = await assessClaim(claim.claimId, claim.features);
      updateClaim(claim.claimId, { decision: result, assessmentError: null });
    } catch (caught) {
      const described = describeApiError(caught);
      setRetryError(described.message);
      updateClaim(claim.claimId, {
        decision: null,
        assessmentError: {
          code: described.code ?? "ASSESSMENT_FAILED",
          message: described.message,
          status: described.status ?? 0,
        },
      });
    } finally {
      setRetrying(false);
    }
  }

  return (
    <div className="page page--narrow">
      <PageHeader
        eyebrow="Claim result"
        title="Assessment result"
        description={`Claim ${claim.claimId}`}
        actions={
          <Link className="button button--secondary" to="/history">
            Back to history
          </Link>
        }
      />

      <Card>
        <div className="claim-meta-head">
          <div>
            <p className="muted">Submitted {formatDateTime(claim.claim.submitted_at)}</p>
            <h2 className="claim-id">{claim.claim.claim_id}</h2>
          </div>
          <div className="badge-row">
            <StatusBadge claim={claim} />
            <VerdictBadge verdict={decision?.verdict ?? null} />
          </div>
        </div>

        <dl className="meta-grid">
          <div>
            <dt>Claim amount</dt>
            <dd>{formatAmount(claim.claim.claim_amount)}</dd>
          </div>
          <div>
            <dt>Diagnosis code</dt>
            <dd>{claim.claim.diagnosis_code}</dd>
          </div>
          <div>
            <dt>Policy ID</dt>
            <dd>{claim.claim.policy_id}</dd>
          </div>
          <div>
            <dt>Intake status</dt>
            <dd>{claim.claim.processing_status}</dd>
          </div>
        </dl>

        <div className="subsection">
          <h3 className="subsection__title">Supporting documents</h3>
          <DocumentList documents={claim.claim.supporting_documents} />
        </div>
      </Card>

      {decision ? (
        <>
          <section
            className={`result-hero result-hero--${verdictTone(decision.verdict)}`}
            aria-label="Final verdict"
          >
            <p className="result-hero__eyebrow">Final verdict</p>
            <p className="result-hero__verdict">{verdictLabel(decision.verdict)}</p>
            <code className="result-hero__code">{decision.verdict}</code>
            <div className="result-hero__reasoning">
              <h3>Reasoning from the backend</h3>
              <p>{decision.reasoning}</p>
            </div>
          </section>

          <Card>
            <CardHeader
              title="Model assessment"
              description="Values returned by the backend workflow. Null means not calculated; the UI never substitutes a value."
            />
            <div className="score-grid">
              <ScoreCard
                label="First-pass classification"
                value={decision.assessment.initial_classification ?? "Not available"}
                help="Naive Bayes classification. Not a final verdict."
              />
              <ScoreCard
                label="Risk score"
                value={formatScore(decision.assessment.risk_score)}
                help="Structured model risk output. Scale is defined by the model configuration."
              />
              <ScoreCard
                label="Fraud score"
                value={formatScore(decision.assessment.fraud_score)}
                help="Fraud-related model output. Not proof of fraud."
              />
            </div>
          </Card>

          <CompliancePanel compliance={decision.assessment.compliance} />

          <Card>
            <CardHeader
              title="Human review"
              description="A reviewer can confirm or override the AI verdict. The original verdict is preserved."
            />
            <div className="hero-actions">
              <Link
                className="button button--primary"
                to={`/claims/${claim.claimId}/review`}
              >
                Review this decision
              </Link>
              <span className="muted">
                Feedback is recorded by the backend; no automatic policy update runs.
              </span>
            </div>
          </Card>
        </>
      ) : (
        <Card>
          <CardHeader
            title="Assessment not available"
            description="The claim was received, but the assessment stage did not return a decision."
          />
          {retryError ? (
            <Alert tone="error" title="Retry failed">
              {retryError}
            </Alert>
          ) : null}
          {claim.assessmentError ? (
            <Alert
              tone="warning"
              title={`Assessment error${claim.assessmentError.code ? ` (${claim.assessmentError.code})` : ""}`}
            >
              <p>{claim.assessmentError.message}</p>
              <p className="muted">
                HTTP status: {claim.assessmentError.status || "network error"}. No
                verdict or score is shown because none was returned.
              </p>
            </Alert>
          ) : (
            <Alert tone="info">The assessment has not been run yet.</Alert>
          )}
          <div className="hero-actions">
            <Button onClick={retryAssessment} loading={retrying}>
              Retry assessment
            </Button>
            <Link className="button button--ghost" to="/claims/new">
              Submit another claim
            </Link>
          </div>
        </Card>
      )}
    </div>
  );
}
