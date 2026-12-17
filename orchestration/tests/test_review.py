"""Human-review feedback tests (no RL or retraining)."""

from __future__ import annotations

import pytest

from orchestration.review import (
    HumanReviewRecord,
    InvalidReviewError,
    JsonlHumanReviewStore,
    UnknownDecisionError,
)


def test_confirm_records_original_decision_and_is_not_overturned(
    workflow_service,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-review-confirm", make_claim_input("confident")
    )

    record = workflow_service.record_review(
        claim_id="claim-review-confirm",
        reviewer_action="CONFIRM",
        reviewer_verdict=decision.verdict,
        review_notes="Reviewed the model outputs and evidence.",
    )

    assert record.system_verdict == decision.verdict
    assert record.reviewer_verdict == decision.verdict
    assert record.reviewer_action == "CONFIRM"
    assert record.overturned is False
    assert record.review_notes == "Reviewed the model outputs and evidence."
    assert record.reward_signal == 1.0
    assert record.system_reasoning == decision.reasoning
    assert record.system_assessment == decision.assessment
    assert record.recorded_at


def test_override_records_overturned_decision(
    workflow_service,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-review-override", make_claim_input("confident")
    )

    record = workflow_service.record_review(
        claim_id="claim-review-override",
        reviewer_action="OVERRIDE",
        reviewer_verdict="ESCALATE_FOR_APPEAL",
        review_notes="A human reviewer wants further checks.",
    )

    assert record.system_verdict == "APPROVE"
    assert record.reviewer_verdict == "ESCALATE_FOR_APPEAL"
    assert record.overturned is True
    assert record.reward_signal == -1.0
    assert decision.verdict == "APPROVE"


def test_confirm_requires_matching_verdict(
    workflow_service,
    make_claim_input,
):
    workflow_service.assess("claim-review-invalid-confirm", make_claim_input("confident"))

    with pytest.raises(InvalidReviewError, match="CONFIRM requires"):
        workflow_service.record_review(
            claim_id="claim-review-invalid-confirm",
            reviewer_action="CONFIRM",
            reviewer_verdict="REJECT",
        )


def test_override_requires_different_verdict(
    workflow_service,
    make_claim_input,
):
    workflow_service.assess("claim-review-invalid-override", make_claim_input("confident"))

    with pytest.raises(InvalidReviewError, match="OVERRIDE requires"):
        workflow_service.record_review(
            claim_id="claim-review-invalid-override",
            reviewer_action="OVERRIDE",
            reviewer_verdict="APPROVE",
        )


def test_review_before_decision_is_rejected(workflow_service):
    with pytest.raises(UnknownDecisionError, match="No AI decision"):
        workflow_service.record_review(
            claim_id="claim-without-decision",
            reviewer_action="CONFIRM",
            reviewer_verdict="APPROVE",
        )


def test_invalid_review_values_are_rejected(
    workflow_service,
    make_claim_input,
):
    workflow_service.assess("claim-review-values", make_claim_input("confident"))

    with pytest.raises(InvalidReviewError, match="reviewer_action"):
        workflow_service.record_review(
            claim_id="claim-review-values",
            reviewer_action="MAYBE",
            reviewer_verdict="APPROVE",
        )

    with pytest.raises(InvalidReviewError, match="reviewer_verdict"):
        workflow_service.record_review(
            claim_id="claim-review-values",
            reviewer_action="CONFIRM",
            reviewer_verdict="MAYBE",
        )


def test_jsonl_review_store_round_trip(tmp_path):
    path = tmp_path / "reviews.jsonl"
    store = JsonlHumanReviewStore(path)
    record = HumanReviewRecord(
        claim_id="claim-jsonl",
        system_verdict="APPROVE",
        reviewer_action="OVERRIDE",
        reviewer_verdict="ESCALATE_FOR_APPEAL",
        overturned=True,
        recorded_at="2026-01-01T00:00:00+00:00",
        review_notes="Needs a second look.",
        reward_signal=-1.0,
        system_reasoning="Original reasoning.",
        system_assessment={"initial_classification": "LOW_RISK"},
    )

    store.add(record)
    loaded = JsonlHumanReviewStore(path).all()

    assert len(loaded) == 1
    assert loaded[0].to_dict() == record.to_dict()
    assert loaded[0].reward_signal == -1.0
    assert loaded[0].overturned is True


def test_feedback_summary_counts_confirmations_and_overrides(
    workflow_service,
    make_claim_input,
):
    decision = workflow_service.assess(
        "claim-feedback-summary", make_claim_input("confident")
    )
    workflow_service.record_review(
        "claim-feedback-summary", "CONFIRM", decision.verdict
    )
    workflow_service.record_review(
        "claim-feedback-summary", "OVERRIDE", "REJECT"
    )

    summary = workflow_service.feedback_summary()

    assert summary["total"] == 2
    assert summary["confirmed"] == 1
    assert summary["overturned"] == 1
    assert summary["by_system_verdict"] == {"APPROVE": 2}
    assert summary["by_reviewer_verdict"] == {
        "APPROVE": 1,
        "REJECT": 1,
    }
    assert summary["mean_reward_signal"] == 0.0
