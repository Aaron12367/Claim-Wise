"""Fixtures for orchestration tests.

The ML and RAG doubles implement the same ``assess`` methods as the real
Phase 2/3 components and return the real contract dataclasses. Thresholds in
``workflow_policy`` are TEST-ONLY values; they are not production approvals.
"""

from __future__ import annotations

from typing import Any

import pytest

from ml.contracts import ClaimAssessment, NaiveBayesPrediction, StructuredAssessment
from orchestration.policy import WorkflowPolicy
from orchestration.review import InMemoryHumanReviewStore
from orchestration.wiring import build_workflow_service
from rag.contracts import (
    ComplianceAssessment,
    ComplianceRequest,
    ComplianceResponse,
    RetrievalResult,
    RetrievedChunk,
)


def _profile(claim: dict[str, Any]) -> str:
    explicit = claim.get("force_profile")
    if explicit in {"confident", "flagged", "uncertain"}:
        return explicit

    history = claim.get("claim_history") or 0
    try:
        history_value = float(history)
    except (TypeError, ValueError):
        history_value = 0.0

    if claim.get("network_status") == "out_of_network" and history_value >= 3:
        return "flagged"
    if claim.get("network_status") == "in_network" and history_value == 0:
        return "confident"
    return "uncertain"


class FakeMLAssessor:
    """Deterministic stand-in for ``ml.inference.ClaimAssessmentPipeline``."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def assess(self, claim) -> ClaimAssessment:
        self.calls.append(dict(claim))
        if claim.get("__raise_ml__"):
            raise RuntimeError("simulated ML failure")

        profile = _profile(claim)
        if profile == "confident":
            naive_bayes = NaiveBayesPrediction(
                classification="LOW_RISK", confidence=0.95
            )
            structured = StructuredAssessment(
                risk_score=0.10, fraud_score=0.05, model="decision_tree"
            )
        elif profile == "flagged":
            naive_bayes = NaiveBayesPrediction(
                classification="HIGH_RISK", confidence=0.90
            )
            structured = StructuredAssessment(
                risk_score=0.85, fraud_score=0.80, model="xgboost"
            )
        else:
            naive_bayes = NaiveBayesPrediction(
                classification="LOW_RISK", confidence=0.55
            )
            structured = StructuredAssessment(
                risk_score=0.45, fraud_score=0.35, model="decision_tree"
            )
        return ClaimAssessment(naive_bayes=naive_bayes, structured=structured)


class FakeRAGChecker:
    """Deterministic stand-in for ``rag.pipeline.RagPipeline``."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def assess(self, payload) -> ComplianceResponse:
        self.calls.append(dict(payload))
        claim_context = dict(payload.get("claim_context") or {})
        if claim_context.get("__raise_rag__"):
            raise RuntimeError("simulated RAG failure")

        request = ComplianceRequest.from_mapping(payload)
        query = request.compliance_query or "synthetic compliance query"

        if claim_context.get("__no_evidence__"):
            retrieval = RetrievalResult(query=query, chunks=(), best_score=None)
            assessment = ComplianceAssessment(
                status="INSUFFICIENT_EVIDENCE",
                reasoning=(
                    "SYNTHETIC TEST FIXTURE: no sufficiently relevant material was "
                    "found. This is not a real regulatory assessment."
                ),
            )
        else:
            chunk = RetrievedChunk(
                text=(
                    "SYNTHETIC TEST FIXTURE - NOT A REGULATION. A fictional test "
                    "passage used only to verify orchestration citations."
                ),
                source="Synthetic Test Regulation",
                page_or_section="p. 1",
                document_title="Synthetic Test Regulation",
                doc_id="synthetic_test_regulation",
                page_number=1,
                section="Section 1",
                score=0.5,
                chunk_id="synthetic:1:0",
            )
            retrieval = RetrievalResult(
                query=query,
                chunks=(chunk,),
                best_score=0.5,
            )
            assessment = ComplianceAssessment(
                status="REQUIRES_REVIEW",
                reasoning=(
                    "SYNTHETIC TEST FIXTURE: one fictional passage was retrieved. "
                    "This is not a real regulatory assessment."
                ),
            )

        return ComplianceResponse(
            request=request,
            retrieval=retrieval,
            assessment=assessment,
        )


@pytest.fixture()
def workflow_policy() -> WorkflowPolicy:
    """TEST-ONLY thresholds; not approved production policy."""
    return WorkflowPolicy(
        approval_labels=frozenset({"LOW_RISK"}),
        rejection_labels=frozenset({"HIGH_RISK"}),
        min_classification_confidence=0.80,
        max_risk_score_for_approval=0.30,
        max_fraud_score_for_approval=0.30,
        min_rejection_confidence=0.80,
        min_risk_score_for_rejection=0.70,
        min_fraud_score_for_rejection=0.70,
    )


@pytest.fixture()
def ml_assessor() -> FakeMLAssessor:
    return FakeMLAssessor()


@pytest.fixture()
def rag_checker() -> FakeRAGChecker:
    return FakeRAGChecker()


@pytest.fixture()
def review_store() -> InMemoryHumanReviewStore:
    return InMemoryHumanReviewStore()


@pytest.fixture()
def workflow_service(
    workflow_policy: WorkflowPolicy,
    ml_assessor: FakeMLAssessor,
    rag_checker: FakeRAGChecker,
    review_store: InMemoryHumanReviewStore,
):
    return build_workflow_service(
        ml=ml_assessor,
        rag=rag_checker,
        policy=workflow_policy,
        review_store=review_store,
    )


@pytest.fixture()
def make_claim_input():
    def factory(profile: str = "confident", **overrides: Any) -> dict[str, Any]:
        claim = {
            "claim_amount": 25000.0,
            "diagnosis_code": "A01.1",
            "policy_id": "POLICY-EXAMPLE-001",
            "network_status": "in_network",
            "claim_history": 0,
            "policy_tenure": 60,
            "claim_text": "routine follow up stable condition",
            "force_profile": profile,
        }
        claim.update(overrides)
        return claim

    return factory
