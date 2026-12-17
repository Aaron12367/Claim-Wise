"""Typed input/output contracts for the ML components.

The output dictionaries match the relevant sections of CONTRACTS.md. They are
deliberately limited to model outputs: no final verdict, routing decision, or
compliance conclusion is produced here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict


class ClaimFeatures(TypedDict, total=False):
    """Runtime feature mapping accepted by the inference pipeline.

    Production feature names are configurable. These keys are the defaults from
    the project contracts; extra text columns can also be supplied if the
    trained model was configured to use them.
    """

    claim_amount: float | None
    network_status: str | None
    claim_history: float | None
    policy_tenure: float | None
    claim_text: str | None
    diagnosis_code: str | None


@dataclass(frozen=True)
class NaiveBayesPrediction:
    """Naive Bayes fast-filter output (CONTRACTS.md Section 6.1)."""

    classification: str
    confidence: float | None
    model: str = "naive_bayes"

    def to_contract_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "classification": self.classification,
            "confidence": self.confidence,
        }

    # Short alias for callers that prefer dict-style access.
    to_dict = to_contract_dict


@dataclass(frozen=True)
class StructuredAssessment:
    """Structured risk/fraud output (CONTRACTS.md Section 6.2)."""

    risk_score: float
    fraud_score: float | None
    model: str

    def to_contract_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "risk_score": self.risk_score,
            "fraud_score": self.fraud_score,
        }

    to_dict = to_contract_dict


@dataclass(frozen=True)
class ClaimAssessment:
    """Combined ML assessment handed to the future LangGraph workflow."""

    naive_bayes: NaiveBayesPrediction
    structured: StructuredAssessment

    def to_dict(self) -> dict[str, Any]:
        return {
            "naive_bayes": self.naive_bayes.to_contract_dict(),
            "structured": self.structured.to_contract_dict(),
        }

    def to_workflow_state_fields(self) -> dict[str, dict[str, Any]]:
        """Map onto the proposed ClaimWorkflowState field names.

        The final verdict and reasoning are intentionally absent: they belong
        to the future LangGraph decision agent, not to the ML layer.
        """
        return {
            "naive_bayes_result": self.naive_bayes.to_contract_dict(),
            "structured_model_result": self.structured.to_contract_dict(),
        }
