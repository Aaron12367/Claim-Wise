"""FastAPI application package."""

from backend.api.dependencies import get_app_settings, get_claim_service
from backend.api.router import api_router

__all__ = ["api_router", "get_app_settings", "get_claim_service"]
