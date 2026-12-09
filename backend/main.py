"""AI Claim Fighter FastAPI application.

Phase 1 provides claim intake, validation, structured responses, and the
supporting-document upload boundary. It intentionally does not implement or
call ML models, RAG retrieval, or LangGraph orchestration.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.router import api_router
from backend.api.routes import health
from backend.core.config import Settings, get_settings
from backend.core.error_handlers import register_exception_handlers
from backend.repositories.claim_repository import InMemoryClaimRepository
from backend.services.claim_service import ClaimService

logger = logging.getLogger(__name__)

_DESCRIPTION = """
AI-assisted insurance claim intake API.

**Phase 1 scope:** claim submission, field validation, supporting-document
validation, CORS, structured responses, and centralised error handling.

This phase does **not** run Naive Bayes, Decision Tree/XGBoost, RAG, or the
LangGraph decision workflow, and it does not produce predictions, risk/fraud
scores, compliance findings, or claim verdicts. Assessment fields in responses
are `null` to mean "not calculated".

The service layer is structured so those stages can be integrated in a later
phase without changing the public intake contract.
"""

_OPENAPI_TAGS = [
    {
        "name": "health",
        "description": "Service availability checks.",
    },
    {
        "name": "claims",
        "description": (
            "Claim intake and supporting-document validation. Assessment is "
            "not performed in Phase 1."
        ),
    },
]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory, also used by the test suite."""
    settings = settings or get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=_DESCRIPTION,
        debug=settings.debug,
        docs_url=settings.docs_url,
        redoc_url=settings.redoc_url,
        openapi_url=settings.openapi_url,
        openapi_tags=_OPENAPI_TAGS,
    )

    app.state.settings = settings
    repository = InMemoryClaimRepository()
    app.state.claim_repository = repository
    app.state.claim_service = ClaimService(
        repository=repository,
        settings=settings,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    logger.debug(
        "Created %s v%s in %s mode",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    return app


app = create_app()

__all__ = ["app", "create_app"]
