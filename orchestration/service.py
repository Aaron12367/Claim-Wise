"""Service wrapper around the compiled LangGraph workflow."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from orchestration.contracts import ALLOWED_VERDICTS, ClaimDecision, VERDICT_ESCALATE
from orchestration.policy import WorkflowPolicy
from orchestration.review import (
    ALLOWED_REVIEWER_ACTIONS,
    HumanReviewRecord,
    HumanReviewStore,
    InMemoryHumanReviewStore,
    InvalidReviewError,
    REVIEWER_CONFIRM,
    REVIEWER_OVERRIDE,
    UnknownDecisionError,
)
from orchestration.state import ClaimWorkflowState, VALIDATION_ERROR

_MAX_REVIEW_NOTES = 5000


class ClaimWorkflowService:
    """Run the workflow and record decisions and human reviews.

    Decisions are kept in a process-local store so a reviewer can refer to the
    original AI verdict. Durable decision history is a documented limitation;
    review feedback can be persisted with ``JsonlHumanReviewStore``.
    """

    def __init__(
        self,
        graph: Any,
        policy: WorkflowPolicy,
        review_store: HumanReviewStore | None = None,
        decision_store: Any | None = None,
    ) -> None:
        self._graph = graph
        self.policy = policy
        self._review_store: HumanReviewStore = (
            review_store if review_store is not None else InMemoryHumanReviewStore()
        )
        self._decisions: dict[str, ClaimDecision] = {}
        self._decision_store = decision_store
        self._lock = Lock()

    @property
    def review_store(self) -> HumanReviewStore:
        return self._review_store

    def assess(
        self,
        claim_id: str,
        claim_input: Mapping[str, Any],
    ) -> ClaimDecision:
        """Run the LangGraph workflow for one claim."""
        if not isinstance(claim_id, str) or not claim_id.strip():
            raise ValueError("claim_id must be a non-empty string")
        if not isinstance(claim_input, Mapping):
            raise ValueError("claim_input must be a mapping")

        initial_state: ClaimWorkflowState = {
            "claim_id": claim_id.strip(),
            "claim_input": dict(claim_input),
            "validation_status": "",
            "naive_bayes_result": None,
            "structured_model_result": None,
            "routing_reason": None,
            "rag_required": None,
            "rag_result": None,
            "final_verdict": None,
            "final_reasoning": None,
            "processing_error": None,
        }

        try:
            state = self._graph.invoke(initial_state)
        except Exception as exc:  # noqa: BLE001 - keep the API contract intact
            state = dict(initial_state)
            state.update(
                {
                    "validation_status": VALIDATION_ERROR,
                    "final_verdict": VERDICT_ESCALATE,
                    "final_reasoning": (
                        "ESCALATE_FOR_APPEAL: the workflow failed before producing "
                        f"a decision ({type(exc).__name__}: {exc}). The claim is "
                        "escalated for human review; no approve or reject decision "
                        "is asserted."
                    ),
                    "processing_error": {
                        "stage": "workflow",
                        "code": "WORKFLOW_EXECUTION_FAILED",
                        "message": f"{type(exc).__name__}: {exc}"[:1000],
                    },
                }
            )

        decision = ClaimDecision.from_state(state)
        if self._decision_store is not None:
            self._decision_store.add_decision(decision)
        with self._lock:
            self._decisions[decision.claim_id] = decision
        return decision

    def latest_decision(self, claim_id: str) -> ClaimDecision | None:
        if self._decision_store is not None:
            return self._decision_store.latest_decision(claim_id)
        with self._lock:
            return self._decisions.get(claim_id)

    def record_review(
        self,
        claim_id: str,
        reviewer_action: str,
        reviewer_verdict: str,
        review_notes: str | None = None,
    ) -> HumanReviewRecord:
        """Record a reviewer confirmation or override for a prior AI decision."""
        decision = self.latest_decision(claim_id)
        if decision is None:
            raise UnknownDecisionError(
                f"No AI decision is available for claim '{claim_id}'. Run the "
                "assessment before recording a review."
            )

        action = str(reviewer_action or "").strip().upper()
        verdict = str(reviewer_verdict or "").strip().upper()
        if action not in ALLOWED_REVIEWER_ACTIONS:
            raise InvalidReviewError(
                "reviewer_action must be CONFIRM or OVERRIDE"
            )
        if verdict not in ALLOWED_VERDICTS:
            raise InvalidReviewError(
                "reviewer_verdict must be APPROVE, REJECT, ESCALATE_FOR_APPEAL, "
                "or INSUFFICIENT_INFO"
            )

        notes = review_notes.strip() if isinstance(review_notes, str) else None
        if notes == "":
            notes = None
        if notes is not None and len(notes) > _MAX_REVIEW_NOTES:
            raise InvalidReviewError(
                f"review_notes must be at most {_MAX_REVIEW_NOTES} characters"
            )

        if action == REVIEWER_CONFIRM and verdict != decision.verdict:
            raise InvalidReviewError(
                "CONFIRM requires reviewer_verdict to match the original AI verdict"
            )
        if action == REVIEWER_OVERRIDE and verdict == decision.verdict:
            raise InvalidReviewError(
                "OVERRIDE requires a reviewer_verdict different from the original "
                "AI verdict"
            )

        reward_signal = 1.0 if action == REVIEWER_CONFIRM else -1.0
        record = HumanReviewRecord(
            claim_id=decision.claim_id,
            system_verdict=decision.verdict,
            reviewer_action=action,
            reviewer_verdict=verdict,
            overturned=action == REVIEWER_OVERRIDE,
            recorded_at=datetime.now(timezone.utc).isoformat(),
            review_notes=notes,
            reward_signal=reward_signal,
            system_reasoning=decision.reasoning,
            system_assessment=dict(decision.assessment),
        )
        self._review_store.add(record)
        self._update_routing_feedback(decision, reward_signal)
        return record

    def _update_routing_feedback(
        self, decision: ClaimDecision, reward_signal: float
    ) -> None:
        """Feed reviewer agreement to the retrieval bandit, when present.

        Only the retrieval strategy (focused vs expanded query) is learned.
        This never changes a verdict and never updates the ML models.
        """
        feedback = getattr(self.policy, "feedback", None)
        update = getattr(feedback, "update", None)
        if not callable(update):
            return
        compliance = decision.assessment.get("compliance")
        if not isinstance(compliance, Mapping):
            return
        routing = compliance.get("routing_feedback")
        if not isinstance(routing, Mapping):
            return
        strategy = routing.get("strategy")
        context = routing.get("context")
        if isinstance(strategy, str) and isinstance(context, str):
            update(decision.claim_id, context, strategy, reward_signal)

    def reviews_for(self, claim_id: str) -> list[HumanReviewRecord]:
        return self._review_store.for_claim(claim_id)

    def feedback_summary(self) -> dict[str, Any]:
        summary = dict(self._review_store.summary())
        feedback = getattr(self.policy, "feedback", None)
        snapshot = getattr(feedback, "snapshot", None)
        if callable(snapshot):
            summary["routing_feedback"] = snapshot()
        return summary


__all__ = ["ClaimWorkflowService"]
