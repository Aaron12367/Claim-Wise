"""Construction helpers for the workflow service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from orchestration.graph import build_workflow_graph
from orchestration.policy import WorkflowPolicy
from orchestration.review import (
    HumanReviewStore,
    InMemoryHumanReviewStore,
    JsonlHumanReviewStore,
)
from orchestration.service import ClaimWorkflowService


def build_workflow_service(
    ml: Any,
    rag: Any,
    policy: WorkflowPolicy | None = None,
    review_store: HumanReviewStore | None = None,
) -> ClaimWorkflowService:
    """Build a service from existing ML/RAG components or test doubles."""
    resolved_policy = policy or WorkflowPolicy()
    graph = build_workflow_graph(ml=ml, rag=rag, policy=resolved_policy)
    return ClaimWorkflowService(
        graph=graph,
        policy=resolved_policy,
        review_store=review_store,
    )


def build_default_workflow(
    ml_model_dir: str | Path,
    rag_index_dir: str | Path,
    policy: WorkflowPolicy | None = None,
    policy_path: str | Path | None = None,
    review_store_path: str | Path | None = None,
    review_store: HumanReviewStore | None = None,
) -> ClaimWorkflowService:
    """Load the Phase 2 models and Phase 3 index, then build the workflow.

    Imports are local so importing the orchestration package does not require
    the ML/RAG runtime dependencies until a workflow is actually constructed.
    """
    resolved_policy = policy
    if resolved_policy is None and policy_path is not None:
        resolved_policy = WorkflowPolicy.from_json(policy_path)
    if resolved_policy is None:
        resolved_policy = WorkflowPolicy()

    from ml.inference import ClaimAssessmentPipeline
    from rag.pipeline import RagPipeline

    ml = ClaimAssessmentPipeline.load(ml_model_dir)
    rag = RagPipeline.load(rag_index_dir)

    if review_store is None:
        review_store = (
            JsonlHumanReviewStore(review_store_path)
            if review_store_path is not None
            else InMemoryHumanReviewStore()
        )

    return build_workflow_service(
        ml=ml,
        rag=rag,
        policy=resolved_policy,
        review_store=review_store,
    )


__all__ = ["build_default_workflow", "build_workflow_service"]
