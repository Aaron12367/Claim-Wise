"""Reusable FastAPI dependencies."""

from __future__ import annotations

from fastapi import Request

from backend.core.config import Settings
from backend.services.claim_service import ClaimService


def get_app_settings(request: Request) -> Settings:
    """Return the settings attached to the current application instance."""
    return request.app.state.settings


def get_claim_service(request: Request) -> ClaimService:
    """Return the claim service attached to the current application instance."""
    return request.app.state.claim_service
