"""Grounded compliance responses.

No language model is used here. The reasoning text is a fixed template that
describes what was retrieved; regulatory claims are only ever the retrieved
passages themselves. This is deliberate: it prevents the RAG stage from
inventing rules, citations, or a compliance verdict.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rag.contracts import (
    ASSESSMENT_INSUFFICIENT_EVIDENCE,
    ASSESSMENT_REQUIRES_REVIEW,
    ComplianceAssessment,
    ComplianceRequest,
    ComplianceResponse,
    RetrievalResult,
)
from rag.retriever import RegulatoryRetriever

_QUERY_CONTEXT_FIELDS = (
    "diagnosis_code",
    "claim_amount",
    "network_status",
    "claim_history",
    "policy_tenure",
    "claim_text",
)

_NO_EVIDENCE_REASONING = (
    "No sufficiently relevant IRDAI material was found in the indexed corpus "
    "for this query. No compliance conclusion can be drawn from the available "
    "evidence; the claim should not be treated as compliant or non-compliant "
    "on the basis of this result."
)


def build_compliance_query(request: ComplianceRequest) -> str:
    """Use the explicit query when present, otherwise build one from context.

    Only fields supplied in ``claim_context`` are included. No diagnosis,
    amount, status, or history value is generated.
    """
    explicit = (request.compliance_query or "").strip()
    if explicit:
        return explicit

    parts = ["health insurance claim"]
    for field in _QUERY_CONTEXT_FIELDS:
        value = request.claim_context.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        parts.append(f"{field.replace('_', ' ')} {str(value)[:500]}")

    if len(parts) == 1:
        parts.append("regulatory requirements")
    return " ".join(parts)


class ComplianceEngine:
    """Retrieve IRDAI material and return a non-conclusive compliance report."""

    def __init__(
        self,
        retriever: RegulatoryRetriever,
        default_top_k: int = 5,
        default_min_similarity: float = 0.08,
    ) -> None:
        self.retriever = retriever
        self.default_top_k = default_top_k
        self.default_min_similarity = default_min_similarity

    def assess(
        self,
        payload: Mapping[str, Any] | ComplianceRequest,
        top_k: int | None = None,
        min_similarity: float | None = None,
    ) -> ComplianceResponse:
        request = (
            payload
            if isinstance(payload, ComplianceRequest)
            else ComplianceRequest.from_mapping(payload)
        )
        query = build_compliance_query(request)
        result = self.retriever.search(
            query,
            top_k=self.default_top_k if top_k is None else top_k,
            min_similarity=(
                self.default_min_similarity
                if min_similarity is None
                else min_similarity
            ),
        )
        assessment = self._assess_result(result)
        return ComplianceResponse(
            request=request,
            retrieval=result,
            assessment=assessment,
        )

    @staticmethod
    def _assess_result(result: RetrievalResult) -> ComplianceAssessment:
        if not result.has_evidence:
            return ComplianceAssessment(
                status=ASSESSMENT_INSUFFICIENT_EVIDENCE,
                reasoning=_NO_EVIDENCE_REASONING,
            )

        citations = _format_citations(result)
        reasoning = (
            f"Retrieved {len(result.chunks)} regulatory passage(s) from the "
            f"indexed IRDAI corpus: {citations}. The passages are reproduced "
            "from the source documents for review. This output does not "
            "determine whether the claim complies with any requirement, does "
            "not establish fraud, and does not by itself justify rejection of "
            "a claim."
        )
        return ComplianceAssessment(
            status=ASSESSMENT_REQUIRES_REVIEW,
            reasoning=reasoning,
        )


def _format_citations(result: RetrievalResult) -> str:
    seen: list[str] = []
    for chunk in result.chunks:
        location = chunk.page_or_section or "section not stated"
        citation = f"{chunk.document_title} ({location})"
        if citation not in seen:
            seen.append(citation)
        if len(seen) == 3:
            break
    return "; ".join(seen)
