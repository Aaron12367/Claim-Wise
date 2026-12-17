"""LangGraph nodes for validation, ML, routing, RAG, and final decision.

The nodes call the existing ``ClaimAssessmentPipeline`` and ``RagPipeline``
through duck-typed interfaces. They do not reimplement either component.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Protocol

from orchestration.policy import WorkflowPolicy
from orchestration.state import (
    VALIDATION_INVALID,
    VALIDATION_VALID,
    ClaimWorkflowState,
)

_REQUIRED_CLAIM_FIELDS = ("claim_amount", "diagnosis_code", "policy_id")


class MLAssessor(Protocol):
    """Minimal ML interface used by the workflow (satisfied by ClaimAssessmentPipeline)."""

    def assess(self, claim: Mapping[str, Any]) -> Any: ...


class RAGChecker(Protocol):
    """Minimal RAG interface used by the workflow (satisfied by RagPipeline)."""

    def assess(self, payload: Mapping[str, Any]) -> Any: ...


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _non_empty_string(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _state_fields(result: Any) -> dict[str, Any]:
    """Convert an ML/RAG contract object into a workflow-state update."""
    if hasattr(result, "to_workflow_state_fields"):
        fields = result.to_workflow_state_fields()
    elif hasattr(result, "to_dict"):
        fields = result.to_dict()
    elif isinstance(result, Mapping):
        fields = result
    else:
        raise TypeError(
            "Component result must expose to_workflow_state_fields(), to_dict(), "
            "or be a mapping"
        )

    if not isinstance(fields, Mapping):
        raise TypeError("Component result fields must be a mapping")
    return dict(fields)


def _make_error(
    stage: str,
    code: str,
    message: str,
    existing: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {
        "stage": stage,
        "code": code,
        "message": message[:1000],
    }
    if isinstance(existing, Mapping):
        error["previous"] = dict(existing)
    return error


def _describe(exc: Exception) -> str:
    message = str(exc).strip()
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


class WorkflowNodes:
    """Node implementations bound to concrete ML/RAG components and policy."""

    def __init__(
        self,
        ml: MLAssessor,
        rag: RAGChecker,
        policy: WorkflowPolicy,
    ) -> None:
        self.ml = ml
        self.rag = rag
        self.policy = policy

    def validate_input(self, state: ClaimWorkflowState) -> dict[str, Any]:
        errors: list[str] = []
        claim_id = _non_empty_string(state.get("claim_id"))
        if claim_id is None:
            errors.append("claim_id is required")

        claim_input = state.get("claim_input")
        if not isinstance(claim_input, Mapping):
            errors.append("claim_input must be a mapping")
        else:
            amount = _number(claim_input.get("claim_amount"))
            if amount is None or amount <= 0:
                errors.append("claim_amount must be a positive number")
            for field in ("diagnosis_code", "policy_id"):
                if _non_empty_string(claim_input.get(field)) is None:
                    errors.append(f"{field} is required")

        if errors:
            return {
                "validation_status": VALIDATION_INVALID,
                "processing_error": _make_error(
                    "validation",
                    "INVALID_CLAIM_INPUT",
                    "; ".join(errors),
                ),
                "naive_bayes_result": None,
                "structured_model_result": None,
                "rag_required": False,
                "routing_reason": (
                    "Claim input failed validation; no model or compliance stage "
                    "can run."
                ),
            }

        return {
            "validation_status": VALIDATION_VALID,
            "processing_error": None,
        }

    def run_ml(self, state: ClaimWorkflowState) -> dict[str, Any]:
        if state.get("validation_status") != VALIDATION_VALID:
            return {}

        claim_input = state.get("claim_input")
        if not isinstance(claim_input, Mapping):
            return {
                "naive_bayes_result": None,
                "structured_model_result": None,
                "processing_error": _make_error(
                    "ml",
                    "INVALID_CLAIM_INPUT",
                    "claim_input must be a mapping before ML assessment",
                ),
            }

        try:
            result = self.ml.assess(claim_input)
            fields = _state_fields(result)
        except Exception as exc:  # noqa: BLE001 - node boundary records failures
            return {
                "naive_bayes_result": None,
                "structured_model_result": None,
                "processing_error": _make_error(
                    "ml",
                    "ML_ASSESSMENT_FAILED",
                    _describe(exc),
                ),
            }

        fields["processing_error"] = None
        fields["ml_dataset_kind"] = str(getattr(self.ml, "dataset_kind", "unknown"))
        return fields

    def route(self, state: ClaimWorkflowState) -> dict[str, Any]:
        claim_input = state.get("claim_input")
        decision = self.policy.evaluate_routing(
            validation_status=str(state.get("validation_status") or ""),
            processing_error=state.get("processing_error"),
            naive_bayes_result=state.get("naive_bayes_result"),
            structured_model_result=state.get("structured_model_result"),
            claim_input=claim_input if isinstance(claim_input, Mapping) else None,
        )
        return {
            "rag_required": decision.rag_required,
            "routing_reason": decision.reason,
        }

    def run_rag(self, state: ClaimWorkflowState) -> dict[str, Any]:
        if state.get("rag_required") is not True:
            return {}

        claim_input = state.get("claim_input")
        payload = {
            "claim_id": state.get("claim_id"),
            "claim_context": (
                dict(claim_input) if isinstance(claim_input, Mapping) else {}
            ),
        }
        routing_metadata = None
        if hasattr(self.policy, "retrieval_request"):
            query, strategy, context = self.policy.retrieval_request(payload["claim_context"])
            payload["compliance_query"] = query
            routing_metadata = {"strategy": strategy, "context": context}

        try:
            result = self.rag.assess(payload)
            fields = _state_fields(result)
            if routing_metadata and isinstance(fields.get("rag_result"), dict):
                fields["rag_result"]["routing_feedback"] = routing_metadata
            return fields
        except Exception as exc:  # noqa: BLE001 - node boundary records failures
            return {
                "rag_result": None,
                "processing_error": _make_error(
                    "rag",
                    "RAG_RETRIEVAL_FAILED",
                    _describe(exc),
                    existing=state.get("processing_error"),
                ),
            }

    def decide(self, state: ClaimWorkflowState) -> dict[str, Any]:
        decision = self.policy.decide(state)
        return {
            "final_verdict": decision.verdict,
            "final_reasoning": decision.reasoning,
        }


def route_after_validation(state: ClaimWorkflowState) -> str:
    """Conditional edge: valid input proceeds to ML, invalid input to decision."""
    if state.get("validation_status") == VALIDATION_VALID:
        return "ml"
    return "decision"


def route_after_models(state: ClaimWorkflowState) -> str:
    """Conditional edge: uncertain/flagged claims go to RAG, confident skip it."""
    if state.get("rag_required") is True:
        return "rag"
    return "decision"


__all__ = [
    "MLAssessor",
    "RAGChecker",
    "WorkflowNodes",
    "route_after_models",
    "route_after_validation",
]
