"""FastAPI adapter for the LangGraph claim workflow.

These routes are additive. The existing ``POST /api/v1/claims`` intake endpoint
is unchanged: it still records the claim and returns no fabricated assessment.
A client runs the workflow through ``POST /api/v1/claims/{claim_id}/assessment``
and records human feedback through ``POST /api/v1/claims/{claim_id}/reviews``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.schemas.common import SuccessResponse
from backend.api.routes.auth import authorize_claim
from orchestration.review import InvalidReviewError, UnknownDecisionError
from orchestration.schemas import (
    ClaimAssessmentRequest,
    ClaimDecisionData,
    HumanReviewData,
    HumanReviewRequest,
)
from orchestration.service import ClaimWorkflowService

router = APIRouter(prefix="/claims", tags=["claims-assessment"])


def get_workflow_service(request: Request) -> ClaimWorkflowService:
    """Return the workflow service, or fail with a clear 503."""
    service = getattr(request.app.state, "workflow_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The claim assessment workflow is not available. Train the ML "
                "models, build the RAG index, and start the API with a valid "
                "workflow policy."
            ),
        )
    return service


def get_claim_repository(request: Request):
    repository = getattr(request.app.state, "claim_repository", None)
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The claim repository is not available.",
        )
    return repository


def _claim_input_from_record(record, payload: ClaimAssessmentRequest) -> dict:
    data = payload.model_dump(mode="json")
    # Text extracted from uploaded PDFs becomes the document context for
    # assessment; typed claim_text takes precedence when supplied.
    document_text = str(getattr(record, "extracted_document_text", "") or "")
    if document_text:
        data["document_text"] = document_text
        if not data.get("claim_text"):
            data["claim_text"] = document_text
    return {
        "claim_amount": float(record.claim_amount),
        "diagnosis_code": record.diagnosis_code,
        "policy_id": record.policy_id,
        **data,
    }


@router.post(
    "/{claim_id}/assessment",
    response_model=SuccessResponse[ClaimDecisionData],
    status_code=status.HTTP_200_OK,
    summary="Run the ML, routing, RAG, and decision workflow for a claim",
    responses={
        200: {"description": "Workflow completed and returned a decision."},
        404: {"description": "The claim was not found."},
        422: {"description": "Assessment features failed validation."},
        503: {"description": "The workflow service is not available."},
    },
)
async def assess_claim(
    claim_id: str,
    payload: ClaimAssessmentRequest,
    request: Request,
    service: ClaimWorkflowService = Depends(get_workflow_service),
) -> SuccessResponse[ClaimDecisionData]:
    repository = get_claim_repository(request)
    authorize_claim(request, claim_id)
    record = repository.get(claim_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim '{claim_id}' was not found.",
        )

    decision = service.assess(claim_id, _claim_input_from_record(record, payload))
    return SuccessResponse(
        data=ClaimDecisionData.model_validate(decision.to_contract_dict())
    )


@router.post(
    "/{claim_id}/reviews",
    response_model=SuccessResponse[HumanReviewData],
    status_code=status.HTTP_201_CREATED,
    summary="Record a human reviewer confirmation or override",
    responses={
        201: {"description": "Review feedback stored."},
        404: {"description": "The claim was not found."},
        409: {"description": "No AI decision exists for the claim."},
        422: {"description": "The review payload is inconsistent or invalid."},
        503: {"description": "The workflow service is not available."},
    },
)
async def record_human_review(
    claim_id: str,
    payload: HumanReviewRequest,
    request: Request,
    service: ClaimWorkflowService = Depends(get_workflow_service),
) -> SuccessResponse[HumanReviewData]:
    repository = get_claim_repository(request)
    authorize_claim(request, claim_id)
    if repository.get(claim_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim '{claim_id}' was not found.",
        )

    try:
        record = service.record_review(
            claim_id=claim_id,
            reviewer_action=payload.reviewer_action,
            reviewer_verdict=payload.reviewer_verdict,
            review_notes=payload.review_notes,
        )
    except UnknownDecisionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidReviewError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return SuccessResponse(data=HumanReviewData.model_validate(record.to_dict()))


@router.get(
    "/{claim_id}/reviews",
    response_model=SuccessResponse[list[HumanReviewData]],
    status_code=status.HTTP_200_OK,
    summary="List human-review feedback for a claim",
)
async def list_human_reviews(
    claim_id: str,
    request: Request,
    service: ClaimWorkflowService = Depends(get_workflow_service),
) -> SuccessResponse[list[HumanReviewData]]:
    repository = get_claim_repository(request)
    authorize_claim(request, claim_id)
    if repository.get(claim_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim '{claim_id}' was not found.",
        )

    records = service.reviews_for(claim_id)
    return SuccessResponse(
        data=[HumanReviewData.model_validate(record.to_dict()) for record in records]
    )


__all__ = ["router"]
