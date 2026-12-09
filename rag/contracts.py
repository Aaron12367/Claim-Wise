"""RAG input/output contracts from CONTRACTS.md Sections 7.2 and 7.4.

Retrieved regulatory text is kept separate from the generated explanation.
The explanation is a fixed template describing what was retrieved; it never
asserts that a claim complies, that fraud occurred, or that a claim should be
rejected.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

RETRIEVAL_COMPLETED = "completed"
RETRIEVAL_NO_RELEVANT_INFORMATION = "no_relevant_information"

ASSESSMENT_REQUIRES_REVIEW = "REQUIRES_REVIEW"
ASSESSMENT_INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass(frozen=True)
class RetrievedChunk:
    """One retrieved passage with its source reference."""

    text: str
    source: str
    page_or_section: str | None
    document_title: str
    doc_id: str
    page_number: int | None
    section: str | None
    score: float
    chunk_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "source": self.source,
            "page_or_section": self.page_or_section,
            "document_title": self.document_title,
            "doc_id": self.doc_id,
            "page_number": self.page_number,
            "section": self.section,
            "score": round(float(self.score), 6),
            "chunk_id": self.chunk_id,
        }


@dataclass(frozen=True)
class RetrievalResult:
    """Result of one semantic/lexical search over the regulatory corpus."""

    query: str
    chunks: tuple[RetrievedChunk, ...] = ()
    best_score: float | None = None
    min_similarity: float = 0.0

    @property
    def retrieval_status(self) -> str:
        return (
            RETRIEVAL_COMPLETED
            if self.chunks
            else RETRIEVAL_NO_RELEVANT_INFORMATION
        )

    @property
    def has_evidence(self) -> bool:
        return bool(self.chunks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "retrieval_status": self.retrieval_status,
            "retrieved_chunks": [chunk.to_dict() for chunk in self.chunks],
        }


@dataclass(frozen=True)
class ComplianceAssessment:
    """Non-conclusive compliance status derived from retrieval evidence."""

    status: str
    reasoning: str

    def to_dict(self) -> dict[str, str]:
        return {"status": self.status, "reasoning": self.reasoning}


@dataclass(frozen=True)
class ComplianceRequest:
    """Logical RAG input (CONTRACTS.md Section 7.2)."""

    compliance_query: str | None = None
    claim_id: str | None = None
    claim_context: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "ComplianceRequest":
        if not isinstance(payload, Mapping):
            raise ValueError("RAG input must be a mapping")

        raw_context = payload.get("claim_context", {})
        if raw_context is None:
            raw_context = {}
        if not isinstance(raw_context, Mapping):
            raise ValueError("claim_context must be a mapping when provided")

        query = payload.get("compliance_query")
        if query is not None and not isinstance(query, str):
            raise ValueError("compliance_query must be a string when provided")

        claim_id = payload.get("claim_id")
        if claim_id is not None:
            claim_id = str(claim_id)

        request = cls(
            compliance_query=query,
            claim_id=claim_id,
            claim_context=dict(raw_context),
        )
        if not (request.compliance_query or "").strip() and not request.claim_context:
            raise ValueError(
                "RAG input requires a non-empty compliance_query or claim_context"
            )
        return request


@dataclass(frozen=True)
class ComplianceResponse:
    """Contract output (CONTRACTS.md Section 7.4)."""

    request: ComplianceRequest
    retrieval: RetrievalResult
    assessment: ComplianceAssessment

    def to_contract_dict(self) -> dict[str, Any]:
        return {
            "retrieval_status": self.retrieval.retrieval_status,
            "retrieved_chunks": [
                chunk.to_dict() for chunk in self.retrieval.chunks
            ],
            "compliance_assessment": self.assessment.to_dict(),
        }

    # Short alias matching the rest of the codebase.
    to_dict = to_contract_dict

    def to_workflow_state_fields(self) -> dict[str, Any]:
        """Map onto the proposed ClaimWorkflowState ``rag_result`` field."""
        return {"rag_result": self.to_contract_dict()}
