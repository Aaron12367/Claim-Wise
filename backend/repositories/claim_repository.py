"""Persistence boundary for claims.

Phase 1 uses an in-memory store so that the API can be run without a
database. The repository interface keeps the service independent of the
storage mechanism, leaving room for a database-backed implementation during
a later phase.
"""

from __future__ import annotations

from typing import Protocol

from backend.domain.claim import ClaimRecord


class ClaimRepository(Protocol):
    """Minimal repository contract used by :class:`ClaimService`."""

    def add(self, record: ClaimRecord) -> None:
        """Persist a claim record."""

    def get(self, claim_id: str) -> ClaimRecord | None:
        """Return a claim record by identifier, if it exists."""


class InMemoryClaimRepository:
    """Process-local claim store.

    Data is lost when the process restarts. This is intentional for Phase 1;
    durable storage is a documented remaining limitation.
    """

    def __init__(self) -> None:
        self._records: dict[str, ClaimRecord] = {}

    def add(self, record: ClaimRecord) -> None:
        if record.claim_id in self._records:
            raise ValueError(f"Duplicate claim_id: {record.claim_id}")
        self._records[record.claim_id] = record

    def get(self, claim_id: str) -> ClaimRecord | None:
        return self._records.get(claim_id)

    def count(self) -> int:
        """Return the number of stored claims (useful for diagnostics/tests)."""
        return len(self._records)
