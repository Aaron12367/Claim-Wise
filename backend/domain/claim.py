"""Framework-independent claim domain models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from backend.core.enums import ProcessingStatus


@dataclass(frozen=True, slots=True)
class UploadedDocument:
    """Raw document received from the HTTP layer and handed to the service."""

    filename: str | None
    content_type: str | None
    content: bytes


@dataclass(frozen=True, slots=True)
class DocumentMetadata:
    """Validated metadata retained for a supporting document."""

    filename: str
    content_type: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ClaimRecord:
    """Stored representation of a received claim.

    ``verdict``, ``reasoning``, and assessment values are intentionally
    absent: Phase 1 does not run the ML/RAG/LangGraph workflow. Extracted
    PDF text (bounded) is retained so the assessment workflow can use what
    the uploaded documents actually say; raw bytes are not persisted.
    """

    claim_id: str
    claim_amount: Decimal
    diagnosis_code: str
    policy_id: str
    supporting_documents: tuple[DocumentMetadata, ...]
    submitted_at: datetime
    processing_status: ProcessingStatus = ProcessingStatus.RECEIVED
    extracted_document_text: str = ""
    user_id: str | None = None
