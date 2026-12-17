"""Final decision contract (CONTRACTS.md Section 9)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

VERDICT_APPROVE = "APPROVE"
VERDICT_REJECT = "REJECT"
VERDICT_ESCALATE = "ESCALATE_FOR_APPEAL"
VERDICT_INSUFFICIENT = "INSUFFICIENT_INFO"

ALLOWED_VERDICTS = frozenset(
    {VERDICT_APPROVE, VERDICT_REJECT, VERDICT_ESCALATE, VERDICT_INSUFFICIENT}
)


def _number_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class ClaimDecision:
    """Final workflow result returned to FastAPI.

    ``to_contract_dict`` matches CONTRACTS.md Section 9.2 (plus ``claim_id``).
    The raw LangGraph ``state`` is retained for audit and is deliberately not
    part of the API response.
    """

    claim_id: str
    verdict: str
    reasoning: str
    assessment: dict[str, Any]
    decided_at: str
    state: dict[str, Any] = field(repr=False)

    @classmethod
    def from_state(cls, state: Mapping[str, Any]) -> "ClaimDecision":
        claim_id = str(state.get("claim_id") or "")
        verdict = str(state.get("final_verdict") or "")
        reasoning = str(state.get("final_reasoning") or "").strip()

        if verdict not in ALLOWED_VERDICTS:
            verdict = VERDICT_ESCALATE
            reasoning = (
                "ESCALATE_FOR_APPEAL: the workflow did not produce a valid final "
                "verdict. The claim is escalated for human review; no approve or "
                "reject decision is asserted."
            )
        elif not reasoning:
            reasoning = (
                "The workflow returned a verdict without reasoning. The result is "
                "reported as-is for review and must not be treated as a regulatory "
                "finding."
            )

        naive_bayes = state.get("naive_bayes_result")
        structured = state.get("structured_model_result")
        naive_bayes = naive_bayes if isinstance(naive_bayes, Mapping) else {}
        structured = structured if isinstance(structured, Mapping) else {}

        assessment = {
            "initial_classification": naive_bayes.get("classification"),
            "risk_score": _number_or_none(structured.get("risk_score")),
            "fraud_score": _number_or_none(structured.get("fraud_score")),
            "compliance": state.get("rag_result"),
            "ml_dataset_kind": state.get("ml_dataset_kind"),
        }

        return cls(
            claim_id=claim_id,
            verdict=verdict,
            reasoning=reasoning,
            assessment=assessment,
            decided_at=datetime.now(timezone.utc).isoformat(),
            state=dict(state),
        )

    def to_contract_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "verdict": self.verdict,
            "reasoning": self.reasoning,
            "assessment": {
                "initial_classification": self.assessment.get(
                    "initial_classification"
                ),
                "risk_score": self.assessment.get("risk_score"),
                "fraud_score": self.assessment.get("fraud_score"),
                "compliance": self.assessment.get("compliance"),
                "ml_dataset_kind": self.assessment.get("ml_dataset_kind"),
            },
        }


__all__ = [
    "ALLOWED_VERDICTS",
    "ClaimDecision",
    "VERDICT_APPROVE",
    "VERDICT_ESCALATE",
    "VERDICT_INSUFFICIENT",
    "VERDICT_REJECT",
]
