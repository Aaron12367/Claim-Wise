"""Routing and decision policy for the claim workflow.

``CONTRACTS.md`` marks confidence thresholds, fraud thresholds, class labels,
and score scales as **Pending**. This module therefore ships with no numeric
thresholds and no assumed labels. With the default policy, every claim is
treated as uncertain and goes through RAG, and the decision agent escalates
because it has no approved rule for approval or rejection.

Deployments must provide an explicitly reviewed policy (see
``WorkflowPolicy.from_mapping`` / ``from_json``). Test-only policies in the test
suite do not define production thresholds.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from orchestration.contracts import (
    VERDICT_APPROVE,
    VERDICT_ESCALATE,
    VERDICT_REJECT,
)
from orchestration.state import VALIDATION_VALID

_APPROVAL_THRESHOLD_FIELDS = (
    "min_classification_confidence",
    "max_risk_score_for_approval",
    "max_fraud_score_for_approval",
)
_REJECTION_THRESHOLD_FIELDS = (
    "min_rejection_confidence",
    "min_risk_score_for_rejection",
    "min_fraud_score_for_rejection",
)
_STRUCTURED_FEATURES = ("network_status", "claim_history", "policy_tenure")


def _number(value: Any) -> float | None:
    """Return a finite float, or None when the value is unusable."""
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return result


def _non_empty_string(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _missing_structured_features(claim_input: Mapping[str, Any] | None) -> list[str]:
    if not isinstance(claim_input, Mapping):
        return list(_STRUCTURED_FEATURES)
    missing: list[str] = []
    for feature in _STRUCTURED_FEATURES:
        value = claim_input.get(feature)
        if value is None:
            missing.append(feature)
        elif isinstance(value, str) and not value.strip():
            missing.append(feature)
    return missing


def _error_summary(error: Mapping[str, Any] | None) -> str:
    if not isinstance(error, Mapping):
        return "no error recorded"
    stage = str(error.get("stage", "unknown"))
    code = str(error.get("code", "UNKNOWN"))
    message = str(error.get("message", "no message"))
    summary = f"{stage} ({code}): {message}"
    previous = error.get("previous")
    if isinstance(previous, Mapping):
        summary = f"{summary}; earlier error: {_error_summary(previous)}"
    return summary


def _format_citations(rag_result: Mapping[str, Any] | None) -> str:
    if not isinstance(rag_result, Mapping):
        return "none"
    chunks = rag_result.get("retrieved_chunks")
    if not isinstance(chunks, list) or not chunks:
        return "none"

    citations: list[str] = []
    for chunk in chunks[:3]:
        if not isinstance(chunk, Mapping):
            continue
        source = str(chunk.get("source") or "unknown source")
        location = str(chunk.get("page_or_section") or "section not stated")
        citation = f"{source} ({location})"
        if citation not in citations:
            citations.append(citation)
    return "; ".join(citations) if citations else "none"


@dataclass(frozen=True)
class RoutingDecision:
    """Result of the LangGraph routing node."""

    rag_required: bool
    reason: str


@dataclass(frozen=True)
class FinalDecision:
    """Result of the LangGraph decision agent."""

    verdict: str
    reasoning: str


@dataclass(frozen=True)
class WorkflowPolicy:
    """Configurable routing and decision rules.

    All thresholds default to ``None`` and all label sets default to empty.
    A claim is only treated as a confident approval when every approval
    condition is configured and satisfied. A claim is only rejected when every
    rejection condition is configured and satisfied.
    """

    approval_labels: frozenset[str] = frozenset()
    rejection_labels: frozenset[str] = frozenset()
    min_classification_confidence: float | None = None
    max_risk_score_for_approval: float | None = None
    max_fraud_score_for_approval: float | None = None
    min_rejection_confidence: float | None = None
    min_risk_score_for_rejection: float | None = None
    min_fraud_score_for_rejection: float | None = None

    def __post_init__(self) -> None:
        approval = frozenset(
            label.strip() for label in self.approval_labels if label.strip()
        )
        rejection = frozenset(
            label.strip() for label in self.rejection_labels if label.strip()
        )
        if len(approval) != len(self.approval_labels):
            raise ValueError("approval_labels cannot contain empty labels")
        if len(rejection) != len(self.rejection_labels):
            raise ValueError("rejection_labels cannot contain empty labels")
        if approval & rejection:
            raise ValueError("approval_labels and rejection_labels must be disjoint")

        object.__setattr__(self, "approval_labels", approval)
        object.__setattr__(self, "rejection_labels", rejection)

        for name in (
            "min_classification_confidence",
            "max_risk_score_for_approval",
            "max_fraud_score_for_approval",
            "min_rejection_confidence",
            "min_risk_score_for_rejection",
            "min_fraud_score_for_rejection",
        ):
            value = getattr(self, name)
            if value is None:
                continue
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite when provided")
            if name in {
                "min_classification_confidence",
                "min_rejection_confidence",
            } and not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")

    @property
    def is_approval_configured(self) -> bool:
        return bool(self.approval_labels) and all(
            getattr(self, name) is not None for name in _APPROVAL_THRESHOLD_FIELDS
        )

    @property
    def is_rejection_configured(self) -> bool:
        return bool(self.rejection_labels) and all(
            getattr(self, name) is not None for name in _REJECTION_THRESHOLD_FIELDS
        )

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "WorkflowPolicy":
        """Build a policy from a JSON-like mapping.

        Unknown keys are rejected so a typo cannot silently change routing.
        """
        if not isinstance(payload, Mapping):
            raise ValueError("Workflow policy must be a mapping")

        allowed = {
            "approval_labels",
            "rejection_labels",
            "min_classification_confidence",
            "max_risk_score_for_approval",
            "max_fraud_score_for_approval",
            "min_rejection_confidence",
            "min_risk_score_for_rejection",
            "min_fraud_score_for_rejection",
        }
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError(f"Unknown workflow policy field(s): {sorted(unknown)}")

        def labels(name: str) -> frozenset[str]:
            value = payload.get(name, ())
            if isinstance(value, str):
                value = [value]
            if value is None:
                return frozenset()
            if not isinstance(value, (list, tuple, set, frozenset)):
                raise ValueError(f"{name} must be a list of strings")
            result = []
            for item in value:
                if not isinstance(item, str) or not item.strip():
                    raise ValueError(f"{name} must contain non-empty strings")
                result.append(item.strip())
            return frozenset(result)

        def optional_number(name: str) -> float | None:
            value = payload.get(name)
            if value is None:
                return None
            number = _number(value)
            if number is None:
                raise ValueError(f"{name} must be a finite number or null")
            return number

        return cls(
            approval_labels=labels("approval_labels"),
            rejection_labels=labels("rejection_labels"),
            min_classification_confidence=optional_number(
                "min_classification_confidence"
            ),
            max_risk_score_for_approval=optional_number(
                "max_risk_score_for_approval"
            ),
            max_fraud_score_for_approval=optional_number(
                "max_fraud_score_for_approval"
            ),
            min_rejection_confidence=optional_number("min_rejection_confidence"),
            min_risk_score_for_rejection=optional_number(
                "min_risk_score_for_rejection"
            ),
            min_fraud_score_for_rejection=optional_number(
                "min_fraud_score_for_rejection"
            ),
        )

    @classmethod
    def from_json(cls, path: str | Path) -> "WorkflowPolicy":
        policy_path = Path(path)
        payload = json.loads(policy_path.read_text(encoding="utf-8"))
        return cls.from_mapping(payload)

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_labels": sorted(self.approval_labels),
            "rejection_labels": sorted(self.rejection_labels),
            "min_classification_confidence": self.min_classification_confidence,
            "max_risk_score_for_approval": self.max_risk_score_for_approval,
            "max_fraud_score_for_approval": self.max_fraud_score_for_approval,
            "min_rejection_confidence": self.min_rejection_confidence,
            "min_risk_score_for_rejection": self.min_risk_score_for_rejection,
            "min_fraud_score_for_rejection": self.min_fraud_score_for_rejection,
        }

    def evaluate_routing(
        self,
        *,
        validation_status: str,
        processing_error: Mapping[str, Any] | None,
        naive_bayes_result: Mapping[str, Any] | None,
        structured_model_result: Mapping[str, Any] | None,
        claim_input: Mapping[str, Any] | None,
    ) -> RoutingDecision:
        """Decide whether the claim needs the IRDAI compliance stage."""
        if validation_status != VALIDATION_VALID:
            return RoutingDecision(
                rag_required=False,
                reason=(
                    "Claim input did not pass validation; no model or compliance "
                    "stage can run."
                ),
            )

        if processing_error is not None or not isinstance(
            naive_bayes_result, Mapping
        ) or not isinstance(structured_model_result, Mapping):
            return RoutingDecision(
                rag_required=True,
                reason=(
                    "One or more model outputs are unavailable "
                    f"({_error_summary(processing_error)}); treating the claim as "
                    "uncertain and requiring a compliance check."
                ),
            )

        missing_features = _missing_structured_features(claim_input)
        if missing_features:
            return RoutingDecision(
                rag_required=True,
                reason=(
                    "Structured feature(s) not provided: "
                    f"{', '.join(missing_features)}; treating the claim as "
                    "uncertain and requiring a compliance check."
                ),
            )

        if not self.is_approval_configured:
            return RoutingDecision(
                rag_required=True,
                reason=(
                    "Confident-approval thresholds and labels are not configured; "
                    "treating the claim as uncertain and requiring a compliance check."
                ),
            )

        classification = _non_empty_string(naive_bayes_result.get("classification"))
        confidence = _number(naive_bayes_result.get("confidence"))
        risk_score = _number(structured_model_result.get("risk_score"))
        fraud_score = _number(structured_model_result.get("fraud_score"))

        if None in (classification, confidence, risk_score, fraud_score):
            return RoutingDecision(
                rag_required=True,
                reason=(
                    "Model output fields are missing or non-numeric; treating the "
                    "claim as uncertain and requiring a compliance check."
                ),
            )

        assert classification is not None
        assert confidence is not None
        assert risk_score is not None
        assert fraud_score is not None

        if classification not in self.approval_labels:
            return RoutingDecision(
                rag_required=True,
                reason=(
                    f"First-pass classification '{classification}' is not one of "
                    "the configured confident-approval labels; the claim is flagged."
                ),
            )

        if confidence < float(self.min_classification_confidence):
            return RoutingDecision(
                rag_required=True,
                reason=(
                    f"First-pass confidence {confidence:.4f} is below the configured "
                    f"minimum {float(self.min_classification_confidence):.4f}."
                ),
            )

        if risk_score > float(self.max_risk_score_for_approval):
            return RoutingDecision(
                rag_required=True,
                reason=(
                    f"Risk score {risk_score:.4f} exceeds the configured approval "
                    f"maximum {float(self.max_risk_score_for_approval):.4f}."
                ),
            )

        if fraud_score > float(self.max_fraud_score_for_approval):
            return RoutingDecision(
                rag_required=True,
                reason=(
                    f"Fraud score {fraud_score:.4f} exceeds the configured approval "
                    f"maximum {float(self.max_fraud_score_for_approval):.4f}."
                ),
            )

        return RoutingDecision(
            rag_required=False,
            reason=(
                "Confident approval: classification "
                f"'{classification}' with confidence {confidence:.4f}, risk "
                f"{risk_score:.4f}, and fraud {fraud_score:.4f} all satisfy the "
                "configured approval policy. The compliance stage is skipped."
            ),
        )

    def decide(self, state: Mapping[str, Any]) -> FinalDecision:
        """Combine model outputs and RAG evidence into a final verdict."""
        validation_status = str(state.get("validation_status") or "")
        processing_error = state.get("processing_error")
        naive_bayes = state.get("naive_bayes_result")
        structured = state.get("structured_model_result")
        routing_reason = str(state.get("routing_reason") or "no routing reason recorded")
        rag_required = state.get("rag_required")
        rag_result = state.get("rag_result")

        if validation_status != VALIDATION_VALID:
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: the claim input did not pass workflow "
                    f"validation ({_error_summary(processing_error)}). No model or "
                    "compliance assessment was performed, so no approve or reject "
                    "decision can be supported."
                ),
            )

        if processing_error is not None:
            retrieval_context = ""
            if isinstance(rag_result, Mapping):
                retrieval_context = (
                    " RAG retrieval_status="
                    f"{rag_result.get('retrieval_status', 'unknown')}."
                )
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: a workflow stage failed "
                    f"({_error_summary(processing_error)}).{retrieval_context} "
                    "The available evidence is insufficient for an approve or "
                    "reject decision, so the claim is escalated for review."
                ),
            )

        if not isinstance(naive_bayes, Mapping) or not isinstance(structured, Mapping):
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: one or more model outputs are unavailable. "
                    "No approve or reject decision can be supported without the "
                    "first-pass classification and structured scores."
                ),
            )

        classification = _non_empty_string(naive_bayes.get("classification"))
        confidence = _number(naive_bayes.get("confidence"))
        risk_score = _number(structured.get("risk_score"))
        fraud_score = _number(structured.get("fraud_score"))
        structured_model = _non_empty_string(structured.get("model")) or "structured_model"

        if None in (classification, confidence, risk_score, fraud_score):
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: model output fields are missing or "
                    "non-numeric. No approve or reject decision can be traced to "
                    "complete model outputs."
                ),
            )

        assert classification is not None
        assert confidence is not None
        assert risk_score is not None
        assert fraud_score is not None

        model_summary = (
            f"Naive Bayes classification={classification} "
            f"confidence={confidence:.4f}; {structured_model} "
            f"risk_score={risk_score:.4f} fraud_score={fraud_score:.4f}."
        )

        if rag_required is False:
            if not self._is_confident_approval(
                classification, confidence, risk_score, fraud_score
            ):
                return FinalDecision(
                    verdict=VERDICT_ESCALATE,
                    reasoning=(
                        "ESCALATE_FOR_APPEAL: the routing stage skipped RAG as a "
                        f"confident approval ({routing_reason}), but the model "
                        f"outputs no longer satisfy the configured approval policy. "
                        f"{model_summary}"
                    ),
                )

            return FinalDecision(
                verdict=VERDICT_APPROVE,
                reasoning=(
                    f"APPROVE: {model_summary} The routing stage considered the "
                    f"claim a confident approval ({routing_reason}). The IRDAI "
                    "compliance stage was skipped by the configured routing policy; "
                    "no compliance check was performed. These are model outputs, "
                    "not a regulatory finding or proof of fraud."
                ),
            )

        if rag_required is not True:
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: the routing stage did not record whether "
                    "RAG was required. The claim is escalated because its compliance "
                    f"status is unknown. {model_summary}"
                ),
            )

        if not isinstance(rag_result, Mapping):
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: a compliance check was required but no RAG "
                    f"result is available ({_error_summary(processing_error)}). "
                    f"{model_summary} No compliance evidence can be cited."
                ),
            )

        retrieval_status = str(rag_result.get("retrieval_status") or "unknown")
        compliance = rag_result.get("compliance_assessment")
        compliance_status = "unknown"
        if isinstance(compliance, Mapping):
            compliance_status = str(compliance.get("status") or "unknown")

        if retrieval_status != "completed" or compliance_status == "INSUFFICIENT_EVIDENCE":
            return FinalDecision(
                verdict=VERDICT_ESCALATE,
                reasoning=(
                    "ESCALATE_FOR_APPEAL: the IRDAI compliance stage did not find "
                    f"sufficient evidence (retrieval_status={retrieval_status}, "
                    f"compliance_status={compliance_status}). {model_summary} No "
                    "compliance conclusion or rejection can be supported from the "
                    "available evidence. The claim is escalated for human review."
                ),
            )

        citations = _format_citations(rag_result)

        if self._is_confident_rejection(
            classification, confidence, risk_score, fraud_score
        ):
            return FinalDecision(
                verdict=VERDICT_REJECT,
                reasoning=(
                    f"REJECT: {model_summary} The routing stage required a compliance "
                    f"check ({routing_reason}). Retrieved evidence: "
                    f"retrieval_status={retrieval_status}, "
                    f"compliance_status={compliance_status}, sources: {citations}. "
                    "The configured rejection policy was met by the model outputs. "
                    "The retrieved passages are regulatory context only; they are "
                    "not proof of fraud and are not an automatic basis for rejection. "
                    "Human review remains available."
                ),
            )

        return FinalDecision(
            verdict=VERDICT_ESCALATE,
            reasoning=(
                f"ESCALATE_FOR_APPEAL: {model_summary} The routing stage required a "
                f"compliance check ({routing_reason}). Retrieved evidence: "
                f"retrieval_status={retrieval_status}, "
                f"compliance_status={compliance_status}, sources: {citations}. The "
                "model outputs do not satisfy the configured rejection policy, and "
                "the retrieved material does not by itself establish compliance or "
                "non-compliance. The claim is escalated for human review."
            ),
        )

    def _is_confident_approval(
        self,
        classification: str,
        confidence: float,
        risk_score: float,
        fraud_score: float,
    ) -> bool:
        if not self.is_approval_configured:
            return False
        return (
            classification in self.approval_labels
            and confidence >= float(self.min_classification_confidence)
            and risk_score <= float(self.max_risk_score_for_approval)
            and fraud_score <= float(self.max_fraud_score_for_approval)
        )

    def _is_confident_rejection(
        self,
        classification: str,
        confidence: float,
        risk_score: float,
        fraud_score: float,
    ) -> bool:
        if not self.is_rejection_configured:
            return False
        return (
            classification in self.rejection_labels
            and confidence >= float(self.min_rejection_confidence)
            and risk_score >= float(self.min_risk_score_for_rejection)
            and fraud_score >= float(self.min_fraud_score_for_rejection)
        )


__all__ = [
    "FinalDecision",
    "RoutingDecision",
    "WorkflowPolicy",
]
