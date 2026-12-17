import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ClaimSubNav } from "../components/claims/ClaimSubNav";
import { ScoreCard } from "../components/claims/ScoreCard";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { assessClaim, describeApiError } from "../lib/api";
import { formatAmount, formatScore } from "../lib/format";

export function AnalysisPage() {
  const { claimId } = useParams();
  const navigate = useNavigate();
  const { claims, getClaim, updateClaim } = useClaimHistory();
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  const claim = claimId ? getClaim(claimId) : claims[0];

  if (!claim) {
    return (
      <div className="page page--narrow">
        <PageHeader
          title="AI Analysis"
          description="Inspect machine-learning risk, fraud, and classification signals for a submitted claim."
        />
        <Card>
          <EmptyState
            title="No claim selected for analysis"
            description="Submit a claim first to view its Naive Bayes classification and structured risk/fraud scores."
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
  const assessment = decision?.assessment ?? claim.claim.assessment;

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
        title="AI Analysis"
        description={`Claim ${claim.claimId} · Policy ${claim.claim.policy_id}`}
        actions={
          claims.length > 1 ? (
            <label className="claim-switcher">
              <span className="sr-only">Select claim</span>
              <select
                value={claim.claimId}
                onChange={(e) =>
                  navigate(`/claims/${encodeURIComponent(e.target.value)}/analysis`)
                }
              >
                {claims.map((c) => (
                  <option key={c.claimId} value={c.claimId}>
                    {c.claim.policy_id} ({c.claimId.slice(0, 12)})
                  </option>
                ))}
              </select>
            </label>
          ) : undefined
        }
      />

      <ClaimSubNav claimId={claim.claimId} />

      {retryError ? (
        <Alert tone="error" title="Assessment retry failed">
          {retryError}
        </Alert>
      ) : null}

      {!decision && claim.assessmentError ? (
        <Card>
          <Alert tone="error" title={`Assessment error (${claim.assessmentError.code})`}>
            {claim.assessmentError.message}
          </Alert>
          <div className="button-row" style={{ marginTop: "1rem" }}>
            <Button onClick={retryAssessment} loading={retrying}>
              Run assessment again
            </Button>
          </div>
        </Card>
      ) : null}

      <section className="scores-grid" aria-label="Algorithmic model outputs">
        <ScoreCard
          label="initial_classification"
          model="Naive Bayes · first-pass filter"
          value={
            assessment?.initial_classification
              ? String(assessment.initial_classification)
              : "Not calculated"
          }
          isEmpty={!assessment?.initial_classification}
          note="Model output only. It does not decide the verdict."
        />
        <ScoreCard
          label="risk_score"
          model="Decision Tree / XGBoost"
          value={formatScore(assessment?.risk_score)}
          isEmpty={
            assessment?.risk_score === null || assessment?.risk_score === undefined
          }
          note="Structured risk estimate from the claim assessment model."
        />
        <ScoreCard
          label="fraud_score"
          model="Decision Tree / XGBoost"
          value={formatScore(assessment?.fraud_score)}
          isEmpty={
            assessment?.fraud_score === null || assessment?.fraud_score === undefined
          }
          note="Fraud-anomaly signal. Must not be treated as proof of fraud."
        />
      </section>

      <Card>
        <CardHeader
          title="Assessment inputs evaluated"
          description="Values supplied for this claim assessment."
        />
        <dl className="meta-grid">
          <div>
            <dt>claim_amount</dt>
            <dd className="mono">{formatAmount(claim.claim.claim_amount)}</dd>
          </div>
          <div>
            <dt>network_status</dt>
            <dd className="mono">{claim.features.network_status ?? "Not supplied"}</dd>
          </div>
          <div>
            <dt>claim_history</dt>
            <dd className="mono">{claim.features.claim_history ?? "Not supplied"}</dd>
          </div>
          <div>
            <dt>policy_tenure</dt>
            <dd className="mono">{claim.features.policy_tenure ?? "Not supplied"}</dd>
          </div>
          {claim.features.rejection_reason ? (
            <div>
              <dt>rejection_reason</dt>
              <dd className="mono">{claim.features.rejection_reason}</dd>
            </div>
          ) : null}
          {claim.features.rejection_date ? (
            <div>
              <dt>rejection_date</dt>
              <dd className="mono">{claim.features.rejection_date}</dd>
            </div>
          ) : null}
          {claim.features.continuous_coverage_months !== null &&
          claim.features.continuous_coverage_months !== undefined ? (
            <div>
              <dt>continuous_coverage_months</dt>
              <dd className="mono">{claim.features.continuous_coverage_months}</dd>
            </div>
          ) : null}
          {claim.features.established_fraud !== null &&
          claim.features.established_fraud !== undefined ? (
            <div>
              <dt>established_fraud</dt>
              <dd className="mono">{String(claim.features.established_fraud)}</dd>
            </div>
          ) : null}
          {claim.features.policy_reference_in_denial !== null &&
          claim.features.policy_reference_in_denial !== undefined ? (
            <div>
              <dt>policy_reference_in_denial</dt>
              <dd className="mono">
                {String(claim.features.policy_reference_in_denial)}
              </dd>
            </div>
          ) : null}
        </dl>
        {claim.features.claim_text ? (
          <div className="docket-subsection">
            <p className="meta-label">
              <code>claim_text</code>
            </p>
            <p className="docket-prose">{claim.features.claim_text}</p>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
