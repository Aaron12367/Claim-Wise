import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ClaimSubNav } from "../components/claims/ClaimSubNav";
import { CompliancePanel } from "../components/claims/CompliancePanel";
import { NextStepsPanel } from "../components/claims/NextStepsPanel";

import { DocumentList } from "../components/claims/DocumentList";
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
  userFacingReasoning,
  verdictLabel,
  verdictTone,
} from "../lib/format";
import {
  ReviewIcon,
  ShieldIcon,
} from "../components/layout/icons";

export function ResultsPage() {
  const { claimId } = useParams();
  const navigate = useNavigate();
  const { claims, getClaim, updateClaim } = useClaimHistory();
  const claim = claimId ? getClaim(claimId) : claims[0];
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  if (!claim) {
    return (
      <div className="page page--narrow">
        <PageHeader
          title="Decision Report"
          description="Final verdict and retrieved IRDAI regulatory citations for a claim."
        />
        <Card>
          <EmptyState
            title={
              claimId
                ? "This claim is not in the browser history"
                : "No claim selected"
            }
            description={
              claimId
                ? "This claim is not available in this browser’s saved claim history. Open it from the history page on the same browser, or submit a new claim."
                : "Submit a claim or open one from your claim history to read its decision report and IRDAI regulatory citations."
            }
            action={
              <div className="button-row">
                <Link className="button button--primary" to="/claims/new">
                  Submit claim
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
        title="Decision Report"
        description={`Claim ${claim.claim.claim_id}`}
        actions={
          <div className="button-row">
            {claims.length > 1 ? (
              <label className="claim-switcher">
                <span className="sr-only">Select claim</span>
                <select
                  value={claim.claimId}
                  onChange={(e) =>
                    navigate(`/claims/${encodeURIComponent(e.target.value)}`)
                  }
                >
                  {claims.map((c) => (
                    <option key={c.claimId} value={c.claimId}>
                      {c.claim.policy_id} ({c.claimId.slice(0, 12)})
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            {decision ? (
              <Link
                className="button button--primary"
                to={`/claims/${claim.claimId}/review`}
              >
                <ReviewIcon />
                Review decision
              </Link>
            ) : null}
            <Link className="button button--secondary" to="/history">
              Claim history
            </Link>
          </div>
        }
      />

      <ClaimSubNav claimId={claim.claimId} />

      {decision ? (
        <>
          <section
            className={`verdict-banner verdict-banner--${verdictTone(decision.verdict)}`}
            aria-label="Final verdict"
          >
            <div className="verdict-banner__head">
              <div>
                <p className="verdict-banner__label">Final verdict</p>
                <p className="verdict-banner__title">{verdictLabel(decision.verdict)}</p>
                <code className="verdict-banner__code">{decision.verdict}</code>
              </div>
              <span className="verdict-banner__seal" aria-hidden="true">
                <ShieldIcon />
              </span>
            </div>
            <div className="verdict-banner__reasoning">
              <h3>Decision reasoning</h3>
              <p>{userFacingReasoning(decision.reasoning, decision.verdict)}</p>
            </div>
          </section>

          <NextStepsPanel
            verdict={decision.verdict}
            rejectionReason={claim.features.rejection_reason}
          />

          <CompliancePanel compliance={decision.assessment.compliance} />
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
                No verdict or score is shown because none was returned.
              </p>
            </Alert>
          ) : (
            <Alert tone="info">The assessment has not been run yet.</Alert>
          )}
          <div className="hero-actions">
            <Button onClick={retryAssessment} loading={retrying}>
              Retry assessment
            </Button>
            <Link className="button button--secondary" to="/claims/new">
              Submit another claim
            </Link>
          </div>
        </Card>
      )}

      <Card className="result-summary">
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
            <dt>claim_amount</dt>
            <dd className="mono">{formatAmount(claim.claim.claim_amount)}</dd>
          </div>
          <div>
            <dt>diagnosis_code</dt>
            <dd className="mono">{claim.claim.diagnosis_code}</dd>
          </div>
          <div>
            <dt>policy_id</dt>
            <dd className="mono">{claim.claim.policy_id}</dd>
          </div>
          <div>
            <dt>processing_status</dt>
            <dd className="mono">{claim.claim.processing_status}</dd>
          </div>
        </dl>



        <div className="subsection">
          <h3 className="subsection__title">supporting_documents</h3>
          <DocumentList documents={claim.claim.supporting_documents} />
        </div>
      </Card>
    </div>
  );
}
