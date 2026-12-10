"""LangGraph orchestration for AI Claim Fighter (Phase 4).

The orchestration package connects the existing ML and RAG interfaces into the
workflow described in ``PROJECT_CONTEXT.md`` and ``CONTRACTS.md``:

    validate input -> ML assessment -> routing -> optional RAG -> decision

It does not train models, retrieve regulations itself, or modify the ML/RAG
implementations. Node failures are recorded in the workflow state and the final
decision agent escalates when evidence is missing or conflicting.
"""

from orchestration.contracts import ALLOWED_VERDICTS, ClaimDecision
from orchestration.policy import WorkflowPolicy
from orchestration.review import (
    ALLOWED_REVIEWER_ACTIONS,
    HumanReviewRecord,
    InMemoryHumanReviewStore,
    InvalidReviewError,
    JsonlHumanReviewStore,
    UnknownDecisionError,
)
from orchestration.service import ClaimWorkflowService
from orchestration.state import ClaimWorkflowState

__version__ = "0.1.0"

__all__ = [
    "ALLOWED_REVIEWER_ACTIONS",
    "ALLOWED_VERDICTS",
    "ClaimDecision",
    "ClaimWorkflowService",
    "ClaimWorkflowState",
    "HumanReviewRecord",
    "InMemoryHumanReviewStore",
    "InvalidReviewError",
    "JsonlHumanReviewStore",
    "UnknownDecisionError",
    "WorkflowPolicy",
]
