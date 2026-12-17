"""Human-review feedback storage.

Review records preserve the original AI verdict, the reviewer's verdict, whether
the decision was overturned, optional notes, and a bounded reviewer-agreement
reward (+1 for CONFIRM, -1 for OVERRIDE). The reward is consumed only by the
narrow retrieval-strategy bandit in ``orchestration.routing_feedback``; it does
not retrain the ML models or learn verdicts.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock
from typing import Any, Protocol

from orchestration.contracts import ALLOWED_VERDICTS

REVIEWER_CONFIRM = "CONFIRM"
REVIEWER_OVERRIDE = "OVERRIDE"
ALLOWED_REVIEWER_ACTIONS = frozenset({REVIEWER_CONFIRM, REVIEWER_OVERRIDE})


class ReviewError(ValueError):
    """Base class for review errors."""


class InvalidReviewError(ReviewError):
    """The review payload is internally inconsistent or uses invalid values."""


class UnknownDecisionError(LookupError):
    """No AI decision exists for the claim being reviewed."""


class ReviewStoreError(ValueError):
    """A persisted review record could not be read or written."""


@dataclass(frozen=True)
class HumanReviewRecord:
    """Audit record for one human review.

    ``system_verdict`` and ``overturned`` are the original AI decision and the
    computed review outcome. ``reward_signal`` is reviewer agreement with the
    system verdict. Legacy records without a reward remain ``None``.
    """

    claim_id: str
    system_verdict: str
    reviewer_action: str
    reviewer_verdict: str
    overturned: bool
    recorded_at: str
    review_notes: str | None = None
    reward_signal: float | None = None
    system_reasoning: str | None = None
    system_assessment: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "HumanReviewRecord":
        if not isinstance(payload, Mapping):
            raise ReviewStoreError("Review record must be a mapping")

        required = (
            "claim_id",
            "system_verdict",
            "reviewer_action",
            "reviewer_verdict",
            "overturned",
            "recorded_at",
        )
        missing = [field for field in required if field not in payload]
        if missing:
            raise ReviewStoreError(
                f"Review record is missing required field(s): {', '.join(missing)}"
            )

        system_verdict = str(payload["system_verdict"])
        reviewer_verdict = str(payload["reviewer_verdict"])
        reviewer_action = str(payload["reviewer_action"])
        if system_verdict not in ALLOWED_VERDICTS:
            raise ReviewStoreError(f"Invalid system_verdict: {system_verdict}")
        if reviewer_verdict not in ALLOWED_VERDICTS:
            raise ReviewStoreError(f"Invalid reviewer_verdict: {reviewer_verdict}")
        if reviewer_action not in ALLOWED_REVIEWER_ACTIONS:
            raise ReviewStoreError(f"Invalid reviewer_action: {reviewer_action}")

        assessment = payload.get("system_assessment")
        if assessment is not None and not isinstance(assessment, Mapping):
            raise ReviewStoreError("system_assessment must be a mapping or null")

        notes = payload.get("review_notes")
        if notes is not None and not isinstance(notes, str):
            raise ReviewStoreError("review_notes must be a string or null")

        reward = payload.get("reward_signal")
        if reward is not None:
            if isinstance(reward, bool) or not isinstance(reward, (int, float)):
                raise ReviewStoreError("reward_signal must be a number or null")
            reward = float(reward)
            if reward != reward or reward in (float("inf"), float("-inf")) or not -1.0 <= reward <= 1.0:
                raise ReviewStoreError("reward_signal must be finite and between -1 and 1")

        return cls(
            claim_id=str(payload["claim_id"]),
            system_verdict=system_verdict,
            reviewer_action=reviewer_action,
            reviewer_verdict=reviewer_verdict,
            overturned=bool(payload["overturned"]),
            recorded_at=str(payload["recorded_at"]),
            review_notes=notes,
            reward_signal=reward,
            system_reasoning=(
                str(payload["system_reasoning"])
                if payload.get("system_reasoning") is not None
                else None
            ),
            system_assessment=(
                dict(assessment) if assessment is not None else None
            ),
        )


class HumanReviewStore(Protocol):
    """Storage interface for human-review feedback."""

    def add(self, record: HumanReviewRecord) -> None: ...

    def all(self) -> list[HumanReviewRecord]: ...

    def for_claim(self, claim_id: str) -> list[HumanReviewRecord]: ...

    def summary(self) -> dict[str, Any]: ...


def _summarize(records: list[HumanReviewRecord]) -> dict[str, Any]:
    rewards = [
        record.reward_signal for record in records if record.reward_signal is not None
    ]
    return {
        "total": len(records),
        "confirmed": sum(1 for record in records if not record.overturned),
        "overturned": sum(1 for record in records if record.overturned),
        "by_system_verdict": dict(
            Counter(record.system_verdict for record in records)
        ),
        "by_reviewer_verdict": dict(
            Counter(record.reviewer_verdict for record in records)
        ),
        "mean_reward_signal": (sum(rewards) / len(rewards)) if rewards else None,
    }


class InMemoryHumanReviewStore:
    """Process-local review store used by tests and local runs."""

    def __init__(self) -> None:
        self._records: list[HumanReviewRecord] = []
        self._lock = Lock()

    def add(self, record: HumanReviewRecord) -> None:
        with self._lock:
            self._records.append(record)

    def all(self) -> list[HumanReviewRecord]:
        with self._lock:
            return list(self._records)

    def for_claim(self, claim_id: str) -> list[HumanReviewRecord]:
        with self._lock:
            return [record for record in self._records if record.claim_id == claim_id]

    def summary(self) -> dict[str, Any]:
        return _summarize(self.all())


class JsonlHumanReviewStore:
    """Append-only JSON Lines review store.

    The file is created on the first write. Each line is one complete review
    record, so the audit trail is easy to export for a future, separately
    approved routing-policy process.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = Lock()

    def add(self, record: HumanReviewRecord) -> None:
        line = json.dumps(record.to_dict(), ensure_ascii=False)
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
            except OSError as exc:
                raise ReviewStoreError(
                    f"Could not write review record to {self.path}"
                ) from exc

    def all(self) -> list[HumanReviewRecord]:
        with self._lock:
            if not self.path.exists():
                return []
            try:
                lines = self.path.read_text(encoding="utf-8").splitlines()
            except OSError as exc:
                raise ReviewStoreError(
                    f"Could not read review records from {self.path}"
                ) from exc

        records: list[HumanReviewRecord] = []
        for index, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ReviewStoreError(
                    f"Invalid JSON in review store at line {index}"
                ) from exc
            records.append(HumanReviewRecord.from_dict(payload))
        return records

    def for_claim(self, claim_id: str) -> list[HumanReviewRecord]:
        return [record for record in self.all() if record.claim_id == claim_id]

    def summary(self) -> dict[str, Any]:
        return _summarize(self.all())


__all__ = [
    "ALLOWED_REVIEWER_ACTIONS",
    "HumanReviewRecord",
    "HumanReviewStore",
    "InMemoryHumanReviewStore",
    "InvalidReviewError",
    "JsonlHumanReviewStore",
    "ReviewError",
    "ReviewStoreError",
    "REVIEWER_CONFIRM",
    "REVIEWER_OVERRIDE",
    "UnknownDecisionError",
]
