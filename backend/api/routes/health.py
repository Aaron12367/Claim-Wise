"""Health-check endpoint."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.api.dependencies import get_app_settings
from backend.core.config import Settings
from backend.schemas.common import SuccessResponse
from backend.schemas.health import HealthData

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=SuccessResponse[HealthData],
    summary="Service health check",
    description=(
        "Return a lightweight readiness signal. This endpoint does not call "
        "the ML, RAG, or workflow components."
    ),
)
def health_check(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> SuccessResponse[HealthData]:
    return SuccessResponse(
        data=HealthData(
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.environment,
            timestamp=datetime.now(timezone.utc),
        )
    )
