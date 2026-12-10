"""Structural tests for the compiled LangGraph workflow."""

from __future__ import annotations

from orchestration.graph import build_workflow_graph
from orchestration.policy import WorkflowPolicy


def test_compiled_graph_contains_expected_nodes(ml_assessor, rag_checker):
    graph = build_workflow_graph(
        ml=ml_assessor, rag=rag_checker, policy=WorkflowPolicy()
    )
    compiled = graph.get_graph()

    expected = {
        "validate_input",
        "run_ml",
        "route_claim",
        "run_rag",
        "decide",
    }
    missing = expected - set(compiled.nodes)
    assert not missing, f"Missing workflow nodes: {sorted(missing)}"


def test_compiled_graph_has_conditional_routing_edges(ml_assessor, rag_checker):
    graph = build_workflow_graph(
        ml=ml_assessor, rag=rag_checker, policy=WorkflowPolicy()
    )
    edges = {
        (edge.source, edge.target, bool(edge.conditional))
        for edge in graph.get_graph().edges
    }

    # Valid input proceeds to ML; invalid input skips straight to the decision.
    assert ("validate_input", "run_ml", True) in edges
    assert ("validate_input", "decide", True) in edges
    # The routing node conditionally enters or skips the RAG stage.
    assert ("route_claim", "run_rag", True) in edges
    assert ("route_claim", "decide", True) in edges
    # The RAG stage always continues to the decision.
    assert ("run_rag", "decide", False) in edges
