"""Shared LangGraph state schema.

Field names and meanings follow the proposed ``ClaimWorkflowState`` in
``CONTRACTS.md`` Section 8.2. The TypedDict is ``total=False`` because each
node returns only the fields it owns.
"""

from __future__ import annotations

from typing import Any, TypedDict

VALIDATION_VALID = "valid"
VALIDATION_INVALID = "invalid"
VALIDATION_ERROR = "error"


class ClaimWorkflowState(TypedDict, total=False):
    """State passed between LangGraph nodes.

    ``processing_error`` is a small structured record. When more than one stage
    fails, the newer error is stored with the previous one under ``previous`` so
    the original failure is not lost.
    """

    claim_id: str
    claim_input: dict[str, Any]
    validation_status: str
    naive_bayes_result: dict[str, Any] | None
    structured_model_result: dict[str, Any] | None
    ml_dataset_kind: str | None
    routing_reason: str | None
    rag_required: bool | None
    rag_result: dict[str, Any] | None
    final_verdict: str | None
    final_reasoning: str | None
    processing_error: dict[str, Any] | None
