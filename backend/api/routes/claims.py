"""Claim submission endpoint."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, Request, Response, status
from backend.api.routes.auth import optional_user, require_user
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from backend.api.dependencies import get_app_settings, get_claim_service
from backend.core.config import Settings
from backend.core.exceptions import (
    DocumentTooLargeError,
    TooManyDocumentsError,
    UploadReadError,
)
from backend.domain.claim import ClaimRecord, UploadedDocument
from backend.schemas.claim import ClaimCreate, ClaimSubmissionData
from backend.schemas.common import ErrorResponse, SuccessResponse
from backend.services.claim_service import ClaimService
from orchestration.schemas import ClaimAssessmentRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/claims", tags=["claims"])

_READ_CHUNK_SIZE = 1024 * 1024


def _to_response(record: ClaimRecord) -> ClaimSubmissionData:
    """Map the domain record onto the public response schema."""
    return ClaimSubmissionData(
        claim_id=record.claim_id,
        processing_status=record.processing_status,
        claim_amount=record.claim_amount,
        diagnosis_code=record.diagnosis_code,
        policy_id=record.policy_id,
        supporting_documents=[
            {
                "filename": document.filename,
                "content_type": document.content_type,
                "size_bytes": document.size_bytes,
            }
            for document in record.supporting_documents
        ],
        submitted_at=record.submitted_at,
    )


async def _read_upload(
    upload: UploadFile,
    max_size_bytes: int,
) -> UploadedDocument:
    """Read an upload while enforcing the size limit incrementally."""
    filename = upload.filename
    content_type = upload.content_type
    display_name = filename or "supporting document"

    try:
        await upload.seek(0)
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await upload.read(_READ_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_size_bytes:
                raise DocumentTooLargeError(
                    message=(
                        f"'{display_name}' exceeds the maximum allowed size of "
                        f"{max_size_bytes} bytes."
                    ),
                    details={
                        "filename": filename,
                        "max_size_bytes": max_size_bytes,
                    },
                )
            chunks.append(chunk)
    except DocumentTooLargeError:
        raise
    except Exception as exc:
        logger.warning("Failed to read upload %r", display_name, exc_info=exc)
        raise UploadReadError(
            message=f"Could not read the uploaded document '{display_name}'.",
            details={"filename": filename},
        ) from exc
    finally:
        try:
            await upload.close()
        except Exception:  # pragma: no cover - close failures are non-fatal
            logger.debug("Ignoring upload close failure", exc_info=True)

    return UploadedDocument(
        filename=filename,
        content_type=content_type,
        content=b"".join(chunks),
    )


@router.post(
    "",
    response_model=SuccessResponse[ClaimSubmissionData],
    status_code=status.HTTP_201_CREATED,
    summary="Submit an insurance claim",
    description=(
        "Validate claim metadata and supporting documents and record the claim. "
        "Phase 1 performs intake only: the response intentionally contains no "
        "ML score, compliance result, or verdict. A null verdict means the "
        "assessment workflow has not run."
    ),
    responses={
        201: {"description": "Claim received, validated, and stored."},
        413: {
            "model": ErrorResponse,
            "description": "An uploaded document exceeds the size limit.",
        },
        415: {
            "model": ErrorResponse,
            "description": "An uploaded document has an unsupported type.",
        },
        422: {
            "model": ErrorResponse,
            "description": "Claim metadata or form fields failed validation.",
        },
        500: {
            "model": ErrorResponse,
            "description": "Unexpected internal failure.",
        },
    },
)
async def submit_claim(
    claim_amount: Annotated[
        Decimal,
        Form(
            description=(
                "Amount requested by the claimant. Must be greater than zero, "
                "with at most two decimal places."
            )
        ),
    ],
    diagnosis_code: Annotated[
        str,
        Form(
            description=(
                "Diagnosis code associated with the claim, for example A01.1."
            )
        ),
    ],
    policy_id: Annotated[
        str,
        Form(description="Identifier of the insurance policy."),
    ],
    supporting_documents: Annotated[
        list[UploadFile],
        File(
            description=(
                "Supporting documents as multipart file parts. Accepted types: "
                "PDF, JPEG, PNG."
            )
        ),
    ],
    claim_service: Annotated[ClaimService, Depends(get_claim_service)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    user: Annotated[dict | None, Depends(optional_user)],
) -> SuccessResponse[ClaimSubmissionData]:
    try:
        claim = ClaimCreate(
            claim_amount=claim_amount,
            diagnosis_code=diagnosis_code,
            policy_id=policy_id,
        )
    except ValidationError as exc:
        # Re-raise through FastAPI so the central handler applies the shared
        # VALIDATION_ERROR envelope to metadata errors as well as form errors.
        raise RequestValidationError(exc.errors()) from exc

    if len(supporting_documents) > settings.max_supporting_documents:
        raise TooManyDocumentsError(
            message=(
                f"A maximum of {settings.max_supporting_documents} supporting "
                f"document(s) is allowed; received "
                f"{len(supporting_documents)}."
            ),
            details={
                "supporting_documents": {
                    "received": len(supporting_documents),
                    "maximum": settings.max_supporting_documents,
                }
            },
        )

    documents = [
        await _read_upload(upload, settings.max_upload_size_bytes)
        for upload in supporting_documents
    ]
    record = await claim_service.submit_claim(claim, documents, user_id=user["user_id"] if user else None)
    return SuccessResponse(data=_to_response(record))


@router.get("/mine")
def list_my_claims(request: Request, response: Response, user=Depends(require_user)):
    """Only the authenticated user's history, never a global claims list."""
    repository = request.app.state.claim_repository
    with repository.connection() as conn:
        rows = conn.execute(
            "SELECT claim_id FROM claims WHERE user_id = ? ORDER BY submitted_at DESC LIMIT 200",
            (user["user_id"],),
        ).fetchall()
    history = []
    for row in rows:
        record = repository.get(row["claim_id"])
        decision = repository.latest_decision(record.claim_id)
        context = decision.state.get("claim_input", {}) if decision else {}
        history.append({
            "claimId": record.claim_id,
            "claim": _to_response(record).model_dump(mode="json"),
            "decision": decision.to_contract_dict() if decision else None,
            "features": {key: context[key] for key in ClaimAssessmentRequest.model_fields if key in context},
            "assessmentError": None,
            "updatedAt": decision.decided_at if decision else record.submitted_at.isoformat(),
        })
    response.headers["Cache-Control"] = "no-store"
    return SuccessResponse(data=history)
