"""LangGraph workflow assembly.

The graph preserves the order in CONTRACTS.md Section 8.1:

    validate input -> ML assessment -> routing -> conditional RAG -> decision
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from orchestration.nodes import (
    MLAssessor,
    RAGChecker,
    WorkflowNodes,
    route_after_models,
    route_after_validation,
)
from orchestration.policy import WorkflowPolicy
from orchestration.state import ClaimWorkflowState


def build_workflow_graph(
    ml: MLAssessor,
    rag: RAGChecker,
    policy: WorkflowPolicy,
) -> Any:
    """Compile the claim workflow graph.

    ``ml`` is normally an ``ml.inference.ClaimAssessmentPipeline`` and ``rag``
    is normally a ``rag.pipeline.RagPipeline``. Tests may pass fakes that expose
    the same ``assess`` method.
    """
    nodes = WorkflowNodes(ml=ml, rag=rag, policy=policy)

    workflow = StateGraph(ClaimWorkflowState)
    workflow.add_node("validate_input", nodes.validate_input)
    workflow.add_node("run_ml", nodes.run_ml)
    workflow.add_node("route_claim", nodes.route)
    workflow.add_node("run_rag", nodes.run_rag)
    workflow.add_node("decide", nodes.decide)

    workflow.add_edge(START, "validate_input")
    workflow.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {"ml": "run_ml", "decision": "decide"},
    )
    workflow.add_edge("run_ml", "route_claim")
    workflow.add_conditional_edges(
        "route_claim",
        route_after_models,
        {"rag": "run_rag", "decision": "decide"},
    )
    workflow.add_edge("run_rag", "decide")
    workflow.add_edge("decide", END)

    return workflow.compile()


__all__ = ["build_workflow_graph"]
