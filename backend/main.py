"""AI Claim Fighter FastAPI application.

Claim intake remains the Phase 1 validation and storage boundary. Phase 4 adds
additive assessment and human-review endpoints that run the LangGraph workflow
over the existing ML and RAG components.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.router import api_router
from backend.api.routes import health
from backend.api.routes import auth
from backend.core.config import Settings, get_settings
from backend.core.error_handlers import register_exception_handlers
from backend.repositories.sqlite_store import SqliteReviewStore, SqliteStore
from backend.services.claim_service import ClaimService
from orchestration.api import router as workflow_router
from orchestration.wiring import build_default_workflow

logger = logging.getLogger(__name__)

_DESCRIPTION = """
AI-assisted insurance claim intake and assessment API.

**Intake:** claim submission, field validation, supporting-document validation,
CORS, structured responses, and centralised error handling. Intake deliberately
returns `null` assessment fields; it never fabricates a prediction or verdict.

**Assessment:** `POST /api/v1/claims/{claim_id}/assessment` runs the LangGraph
workflow. The default health policy reviews the stated rejection reason against
retrieved IRDAI passages and returns `INSUFFICIENT_INFO` when the facts or
evidence do not support a conclusion. ML models run only when a verified
real Indian health-claim model is configured (labelled in the assessment
payload); otherwise ML outputs are `null`. Scores never decide a rejected
claim's verdict and are not shown to users.

**Human review:** reviewer confirmations and overrides are stored with a
bounded agreement reward (+1/-1). The reward updates the retrieval-query
strategy bandit and the routing skip threshold. It does not retrain models
or learn verdicts.
"""

_OPENAPI_TAGS = [
    {
        "name": "health",
        "description": "Service availability checks.",
    },
    {
        "name": "claims",
        "description": (
            "Claim intake and supporting-document validation. Intake does not "
            "run the assessment workflow."
        ),
    },
    {
        "name": "claims-assessment",
        "description": (
            "LangGraph assessment and human-review feedback endpoints."
        ),
    },
]


def create_app(
    settings: Settings | None = None,
    workflow_service=None,
) -> FastAPI:
    """Application factory, also used by the test suite.

    ``workflow_service`` is injectable for tests. When omitted, the factory
    attempts to load the existing ML artifacts and RAG index. A missing artifact
    disables only the assessment endpoint; intake remains available.
    """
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
    repository = SqliteStore(settings.database_path, settings.uploads_dir)
    app.state.claim_repository = repository
    app.state.claim_service = ClaimService(
        repository=repository,
        settings=settings,
    )

    if workflow_service is None and settings.workflow_enabled:
        try:
            workflow_service = build_default_workflow(
                ml_model_dir=settings.ml_model_dir,
                rag_index_dir=settings.rag_index_dir,
                policy_path=settings.workflow_policy_path,
                review_store_path=settings.human_review_store_path,
                review_store=SqliteReviewStore(repository),
                decision_store=repository,
            )
        except (ImportError, FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
            logger.warning(
                "Claim assessment workflow is unavailable: %s",
                exc,
            )
            workflow_service = None
    elif workflow_service is not None:
        # Injected workflows retain their test doubles but persist decisions
        # and reviews for actual HTTP requests.
        workflow_service._decision_store = repository
        workflow_service._review_store = SqliteReviewStore(repository)
    app.state.workflow_service = workflow_service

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
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(workflow_router, prefix=settings.api_v1_prefix)

    logger.debug(
        "Created %s v%s in %s mode",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    return app


app = create_app()

__all__ = ["app", "create_app"]
