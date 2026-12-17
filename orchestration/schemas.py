"""Pydantic schemas for the FastAPI assessment and review endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

VerdictValue = Literal["APPROVE", "REJECT", "ESCALATE_FOR_APPEAL", "INSUFFICIENT_INFO"]
ReviewerActionValue = Literal["CONFIRM", "OVERRIDE"]


class ClaimAssessmentRequest(BaseModel):
    """Structured features required to run the existing ML models.

    The Phase 1 intake contract does not collect ``network_status``,
    ``claim_history``, or ``policy_tenure``. This additive assessment payload
    supplies them without changing the intake schema.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    network_status: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Network-status feature used by the structured model.",
    )
    claim_history: float | None = Field(
        default=None, ge=0,
        allow_inf_nan=False,
        description="Claim-history feature used by the structured model.",
    )
    policy_tenure: float | None = Field(
        default=None, ge=0,
        allow_inf_nan=False,
        description="Policy-tenure feature used by the structured model.",
    )
    claim_text: str | None = Field(
        default=None,
        max_length=10000,
        description="Optional claim text for the Naive Bayes first-pass classifier.",
    )
    rejection_reason: Literal[
        "NON_DISCLOSURE", "MISSING_DOCUMENTS", "NON_NETWORK",
        "NO_POLICY_REFERENCE", "OTHER",
    ] | None = None
    rejection_date: datetime | None = None
    continuous_coverage_months: int | None = Field(default=None, ge=0, le=1200)
    established_fraud: bool | None = None
    policy_reference_in_denial: bool | None = None


class ClaimAssessmentData(BaseModel):
    """Assessment values included with the final decision."""

    initial_classification: str | None = None
    risk_score: float | None = None
    fraud_score: float | None = None
    compliance: dict[str, Any] | None = None
    ml_dataset_kind: str | None = None


class ClaimDecisionData(BaseModel):
    """Final decision response (CONTRACTS.md Sections 5.4 and 9.2)."""

    claim_id: str
    verdict: VerdictValue
    reasoning: str
    assessment: ClaimAssessmentData


class HumanReviewRequest(BaseModel):
    """Reviewer confirmation or override of an AI decision."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reviewer_action: ReviewerActionValue
    reviewer_verdict: VerdictValue
    review_notes: str | None = Field(default=None, max_length=5000)


class HumanReviewData(BaseModel):
    """Stored human-review feedback."""

    claim_id: str
    system_verdict: VerdictValue
    reviewer_action: ReviewerActionValue
    reviewer_verdict: VerdictValue
    overturned: bool
    recorded_at: datetime
    review_notes: str | None = None
    reward_signal: float | None = None
    system_reasoning: str | None = None
    system_assessment: dict[str, Any] | None = None


__all__ = [
    "ClaimAssessmentData",
    "ClaimAssessmentRequest",
    "ClaimDecisionData",
    "HumanReviewData",
    "HumanReviewRequest",
    "ReviewerActionValue",
    "VerdictValue",
]
