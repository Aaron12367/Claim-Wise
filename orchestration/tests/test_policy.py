"""Policy validation and routing-condition tests."""

from __future__ import annotations

import pytest

from orchestration.policy import WorkflowPolicy


def _nb(classification: str = "LOW_RISK", confidence: float = 0.95) -> dict:
    return {
        "model": "naive_bayes",
        "classification": classification,
        "confidence": confidence,
    }


def _structured(risk: float = 0.10, fraud: float = 0.05) -> dict:
    return {
        "model": "decision_tree",
        "risk_score": risk,
        "fraud_score": fraud,
    }


def _route(policy: WorkflowPolicy, *, nb=None, structured=None, claim_input=None):
    return policy.evaluate_routing(
        validation_status="valid",
        processing_error=None,
        naive_bayes_result=_nb() if nb is None else nb,
        structured_model_result=_structured() if structured is None else structured,
        claim_input=(
            {
                "network_status": "in_network",
                "claim_history": 0,
                "policy_tenure": 60,
            }
            if claim_input is None
            else claim_input
        ),
    )


def test_default_policy_has_no_thresholds():
    policy = WorkflowPolicy()

    assert policy.approval_labels == frozenset()
    assert policy.rejection_labels == frozenset()
    assert policy.min_classification_confidence is None
    assert policy.max_risk_score_for_approval is None
    assert policy.max_fraud_score_for_approval is None
    assert policy.is_approval_configured is False
    assert policy.is_rejection_configured is False


def test_policy_from_mapping_round_trip(workflow_policy):
    payload = workflow_policy.to_dict()

    rebuilt = WorkflowPolicy.from_mapping(payload)

    assert rebuilt == workflow_policy


def test_policy_rejects_overlapping_labels():
    with pytest.raises(ValueError, match="disjoint"):
        WorkflowPolicy(
            approval_labels=frozenset({"LOW_RISK"}),
            rejection_labels=frozenset({"LOW_RISK"}),
        )


def test_policy_rejects_unknown_keys():
    with pytest.raises(ValueError, match="Unknown workflow policy"):
        WorkflowPolicy.from_mapping({"approval_labels": ["LOW_RISK"], "typo": 1})


def test_policy_rejects_confidence_outside_probability_range():
    with pytest.raises(ValueError, match="between 0 and 1"):
        WorkflowPolicy(min_classification_confidence=1.5)


def test_confident_claim_skips_rag(workflow_policy):
    decision = _route(workflow_policy)

    assert decision.rag_required is False
    assert "Confident approval" in decision.reason


@pytest.mark.parametrize(
    ("nb", "structured", "expected_fragment"),
    [
        (
            _nb("HIGH_RISK", 0.95),
            _structured(0.10, 0.05),
            "not one of the configured confident-approval labels",
        ),
        (
            _nb("LOW_RISK", 0.50),
            _structured(0.10, 0.05),
            "below the configured minimum",
        ),
        (
            _nb("LOW_RISK", 0.95),
            _structured(0.50, 0.05),
            "Risk score",
        ),
        (
            _nb("LOW_RISK", 0.95),
            _structured(0.10, 0.50),
            "Fraud score",
        ),
    ],
)
def test_flagged_conditions_require_rag(
    workflow_policy,
    nb,
    structured,
    expected_fragment,
):
    decision = _route(workflow_policy, nb=nb, structured=structured)

    assert decision.rag_required is True
    assert expected_fragment in decision.reason


def test_missing_structured_features_require_rag(workflow_policy):
    decision = _route(
        workflow_policy,
        claim_input={"network_status": None, "claim_history": 0},
    )

    assert decision.rag_required is True
    assert "network_status" in decision.reason
    assert "policy_tenure" in decision.reason
