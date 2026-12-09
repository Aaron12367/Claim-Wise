"""Claim intake request and response schemas.

Field names follow CONTRACTS.md. The verdict values are the exact
machine-readable strings required by the final decision contract.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

from backend.core.enums import ProcessingStatus, Verdict

# JSON has no native Decimal type. Serialise monetary values as JSON numbers
# (the contract describes claim_amount as a Number) while validating with
# Decimal internally to avoid binary floating-point artefacts.
JsonDecimal = Annotated[
    Decimal,
    PlainSerializer(
        lambda value: float(value),
        return_type=float,
        when_used="json",
    ),
]

# Diagnosis codes are intentionally permissive enough to support common
# formats such as ICD-10 ("A01.1") while rejecting whitespace and punctuation
# that cannot be part of a normalised code.
_DIAGNOSIS_CODE_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$"
_POLICY_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$"


class ClaimCreate(BaseModel):
    """Validated claim metadata received from the intake form."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    claim_amount: Annotated[
        Decimal,
        Field(
            gt=0,
            max_digits=12,
            decimal_places=2,
            allow_inf_nan=False,
            description="Amount requested by the claimant. Must be greater than zero.",
        ),
    ]
    diagnosis_code: Annotated[
        str,
        Field(
            min_length=1,
            max_length=32,
            pattern=_DIAGNOSIS_CODE_PATTERN,
            description="Diagnosis code associated with the claim (for example A01.1).",
        ),
    ]
    policy_id: Annotated[
        str,
        Field(
            min_length=1,
            max_length=64,
            pattern=_POLICY_ID_PATTERN,
            description="Identifier of the insurance policy.",
        ),
    ]


class SupportingDocumentMetadata(BaseModel):
    """Metadata for a validated supporting document."""

    filename: str = Field(description="Sanitised original filename.")
    content_type: str = Field(description="Normalised MIME type.")
    size_bytes: int = Field(ge=0, description="Size of the uploaded document in bytes.")


class ClaimAssessment(BaseModel):
    """Assessment slots reserved for the future ML/RAG workflow.

    Every value is ``None`` in Phase 1 because no model or retrieval stage
    has run. Null explicitly means "not calculated"; it is never a fake score.
    """

    initial_classification: str | None = Field(
        default=None,
        description="Naive Bayes first-pass classification, when available.",
    )
    risk_score: float | None = Field(
        default=None,
        description="Structured risk score, when its scale is defined.",
    )
    fraud_score: float | None = Field(
        default=None,
        description="Fraud-related score, when its scale is defined.",
    )
    compliance: dict[str, Any] | None = Field(
        default=None,
        description="RAG compliance assessment, when it was actually performed.",
    )


class ClaimSubmissionData(BaseModel):
    """Response payload for a successfully received claim."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "claim_id": "claim-0123456789abcdef0123456789abcdef",
                "processing_status": "RECEIVED",
                "claim_amount": 25000.0,
                "diagnosis_code": "EXAMPLE_CODE",
                "policy_id": "POLICY-EXAMPLE-001",
                "supporting_documents": [
                    {
                        "filename": "discharge_summary.pdf",
                        "content_type": "application/pdf",
                        "size_bytes": 48213,
                    }
                ],
                "submitted_at": "2026-01-01T00:00:00Z",
                "verdict": None,
                "reasoning": None,
                "assessment": {
                    "initial_classification": None,
                    "risk_score": None,
                    "fraud_score": None,
                    "compliance": None,
                },
            }
        }
    )

    claim_id: str = Field(description="Server-generated claim identifier.")
    processing_status: ProcessingStatus = Field(
        description="Intake state. RECEIVED means validated and stored, not assessed."
    )
    claim_amount: JsonDecimal = Field(description="Amount requested by the claimant.")
    diagnosis_code: str = Field(description="Diagnosis code associated with the claim.")
    policy_id: str = Field(description="Identifier of the insurance policy.")
    supporting_documents: list[SupportingDocumentMetadata] = Field(
        description="Metadata for each validated supporting document."
    )
    submitted_at: datetime = Field(description="ISO 8601 submission timestamp (UTC).")
    verdict: Verdict | None = Field(
        default=None,
        description=(
            "Final verdict. Null in Phase 1 because the assessment workflow has "
            "not run; null is not an implicit approval or rejection."
        ),
    )
    reasoning: str | None = Field(
        default=None,
        description="Explanation for the verdict, when a verdict exists.",
    )
    assessment: ClaimAssessment = Field(
        default_factory=ClaimAssessment,
        description="Assessment results. All fields are null in Phase 1.",
    )
