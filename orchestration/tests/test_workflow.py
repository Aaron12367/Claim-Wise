"""Workflow routing, verdict, and failure-handling tests."""

from __future__ import annotations

import pytest

from orchestration.policy import WorkflowPolicy
from orchestration.review import InMemoryHumanReviewStore
from orchestration.service import ClaimWorkflowService
from orchestration.wiring import build_workflow_service


def test_confident_claim_skips_rag_and_approves(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-confident", make_claim_input("confident")
    )

    assert decision.verdict == "APPROVE"
    assert decision.state["rag_required"] is False
    assert decision.state["rag_result"] is None
    assert rag_checker.calls == []
    assert decision.assessment["compliance"] is None
    assert decision.assessment["initial_classification"] == "LOW_RISK"

    reasoning = decision.reasoning
    assert "APPROVE" in reasoning
    assert "Naive Bayes" in reasoning
    assert "LOW_RISK" in reasoning
    assert "confidence=0.9500" in reasoning
    assert "risk_score=0.1000" in reasoning
    assert "fraud_score=0.0500" in reasoning
    assert "skipped" in reasoning.lower()
    assert "no compliance check was performed" in reasoning.lower()


def test_flagged_claim_routes_to_rag_and_rejects(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-flagged", make_claim_input("flagged")
    )

    assert decision.verdict == "REJECT"
    assert decision.state["rag_required"] is True
    assert len(rag_checker.calls) == 1
    assert rag_checker.calls[0]["claim_id"] == "claim-flagged"

    compliance = decision.assessment["compliance"]
    assert compliance["retrieval_status"] == "completed"
    assert compliance["compliance_assessment"]["status"] == "REQUIRES_REVIEW"

    reasoning = decision.reasoning
    assert "REJECT" in reasoning
    assert "HIGH_RISK" in reasoning
    assert "Synthetic Test Regulation" in reasoning
    assert "p. 1" in reasoning
    assert "not proof of fraud" in reasoning.lower()
    assert "not an automatic basis" in reasoning.lower()


def test_uncertain_claim_routes_to_rag_and_escalates(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-uncertain", make_claim_input("uncertain")
    )

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["rag_required"] is True
    assert len(rag_checker.calls) == 1
    assert "REQUIRES_REVIEW" in decision.reasoning
    assert "escalated for human review" in decision.reasoning.lower()


def test_no_relevant_information_escalates(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-no-evidence",
        make_claim_input("uncertain", __no_evidence__=True),
    )

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert len(rag_checker.calls) == 1
    reasoning = decision.reasoning
    assert "no_relevant_information" in reasoning
    assert "INSUFFICIENT_EVIDENCE" in reasoning
    assert "escalated" in reasoning.lower()


def test_ml_failure_is_recorded_and_escalates(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-ml-failure",
        make_claim_input("confident", __raise_ml__=True),
    )

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["naive_bayes_result"] is None
    assert decision.state["structured_model_result"] is None
    error = decision.state["processing_error"]
    assert error["stage"] == "ml"
    assert error["code"] == "ML_ASSESSMENT_FAILED"
    assert "simulated ML failure" in error["message"]

    # A failed ML stage is uncertain, so the RAG stage still runs for context.
    assert decision.state["rag_required"] is True
    assert len(rag_checker.calls) == 1
    assert "ML_ASSESSMENT_FAILED" in decision.reasoning
    assert "escalated" in decision.reasoning.lower()


def test_rag_failure_is_recorded_and_escalates(
    workflow_service,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-rag-failure",
        make_claim_input("uncertain", __raise_rag__=True),
    )

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.assessment["compliance"] is None
    error = decision.state["processing_error"]
    assert error["stage"] == "rag"
    assert error["code"] == "RAG_RETRIEVAL_FAILED"
    assert "simulated RAG failure" in error["message"]
    assert "RAG_RETRIEVAL_FAILED" in decision.reasoning
    assert "escalated" in decision.reasoning.lower()


def test_invalid_input_skips_ml_and_rag_and_escalates(
    workflow_service,
    ml_assessor,
    rag_checker,
    make_claim_input,
):
    claim = make_claim_input("confident")
    claim.pop("policy_id")

    decision = workflow_service.assess("claim-invalid", claim)

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["validation_status"] == "invalid"
    assert decision.state["rag_required"] is False
    assert ml_assessor.calls == []
    assert rag_checker.calls == []
    error = decision.state["processing_error"]
    assert error["stage"] == "validation"
    assert error["code"] == "INVALID_CLAIM_INPUT"
    assert "validation" in decision.reasoning.lower()


def test_missing_structured_features_routes_to_rag(
    workflow_service,
    rag_checker,
    make_claim_input,
):
    claim = make_claim_input("confident")
    claim.pop("network_status")

    decision = workflow_service.assess("claim-missing-feature", claim)

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["rag_required"] is True
    assert len(rag_checker.calls) == 1
    assert "network_status" in decision.state["routing_reason"]
    assert "not provided" in decision.state["routing_reason"]
    assert "escalated" in decision.reasoning.lower()


def test_default_policy_does_not_invent_thresholds(
    ml_assessor,
    rag_checker,
    make_claim_input,
):
    service = build_workflow_service(
        ml=ml_assessor,
        rag=rag_checker,
        policy=WorkflowPolicy(),
        review_store=InMemoryHumanReviewStore(),
    )

    decision = service.assess("claim-default-policy", make_claim_input("confident"))

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["rag_required"] is True
    assert len(rag_checker.calls) == 1
    assert "not configured" in decision.state["routing_reason"]
    assert "escalated" in decision.reasoning.lower()


def test_workflow_execution_failure_escalates(
    make_claim_input,
):
    class ExplodingGraph:
        def invoke(self, state):
            raise RuntimeError("simulated graph failure")

    service = ClaimWorkflowService(
        graph=ExplodingGraph(),
        policy=WorkflowPolicy(),
        review_store=InMemoryHumanReviewStore(),
    )

    decision = service.assess(
        "claim-graph-failure", make_claim_input("confident")
    )

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert decision.state["processing_error"]["stage"] == "workflow"
    assert "simulated graph failure" in decision.state["processing_error"]["message"]
    assert "escalated" in decision.reasoning.lower()


def test_require_non_empty_claim_id(workflow_service, make_claim_input):
    with pytest.raises(ValueError, match="claim_id"):
        workflow_service.assess("   ", make_claim_input("confident"))
