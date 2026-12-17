"""Shared enumerations that are part of the cross-component contract."""

from enum import Enum


class Verdict(str, Enum):
    """Allowed final verdict values from CONTRACTS.md Section 9."""

    APPROVE = "APPROVE"
    REJECT = "REJECT"
    ESCALATE_FOR_APPEAL = "ESCALATE_FOR_APPEAL"
    INSUFFICIENT_INFO = "INSUFFICIENT_INFO"


class ProcessingStatus(str, Enum):
    """Lifecycle state of a submitted claim.

    Phase 1 stops after intake. ``RECEIVED`` therefore means the claim was
    validated and stored, not that it has been assessed.
    """

    RECEIVED = "RECEIVED"
