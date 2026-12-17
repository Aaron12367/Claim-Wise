"""Application configuration.

All settings can be overridden with environment variables using the
``CLAIM_`` prefix. List settings are parsed as JSON, for example::

    CLAIM_CORS_ORIGINS='["https://app.example.com"]'
    CLAIM_ALLOWED_UPLOAD_EXTENSIONS='[".pdf", ".png"]'
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the FastAPI application."""

    model_config = SettingsConfigDict(
        env_prefix="CLAIM_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = "ClaimWise API"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    docs_url: str | None = "/docs"
    redoc_url: str | None = "/redoc"
    openapi_url: str | None = "/openapi.json"

    # CORS. Use ["*"] to allow every origin during local development.
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    cors_allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: list[str] = Field(default_factory=lambda: ["*"])

    # Upload limits and accepted document types. These values are Phase 1
    # implementation choices; CONTRACTS.md marks the final limits as pending.
    max_upload_size_bytes: int = 10 * 1024 * 1024
    max_supporting_documents: int = 5
    min_supporting_documents: int = 1
    allowed_upload_content_types: list[str] = Field(
        default_factory=lambda: [
            "application/pdf",
            "image/jpeg",
            "image/png",
        ]
    )
    allowed_upload_extensions: list[str] = Field(
        default_factory=lambda: [".pdf", ".jpg", ".jpeg", ".png"]
    )

    # Phase 4 workflow integration. The API attempts to load the Phase 2 model
    # artifacts and Phase 3 RAG index at startup. If they are absent, the intake
    # endpoint still works and the assessment endpoint returns 503.
    workflow_enabled: bool = True
    ml_model_dir: str = "ml/artifacts"
    rag_index_dir: str = "rag/index"
    workflow_policy_path: str | None = None
    human_review_store_path: str = "orchestration/data/human_reviews.jsonl"
    database_path: str = "data/claim_fighter.db"
    uploads_dir: str = "data/uploads"
    google_client_id: str = ""
    session_cookie_secure: bool = False  # Set true behind HTTPS in production.
    session_days: int = Field(default=7, ge=1, le=30)

    @field_validator("api_v1_prefix")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("/"):
            raise ValueError("api_v1_prefix must start with '/'")
        return value.rstrip("/") or "/"

    @field_validator("cors_origins")
    @classmethod
    def _normalise_origins(cls, value: list[str]) -> list[str]:
        origins: list[str] = []
        for origin in value:
            cleaned = origin.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
        return origins

    @field_validator(
        "cors_allow_methods",
        "cors_allow_headers",
        mode="before",
    )
    @classmethod
    def _normalise_cors_lists(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if item and item.strip()]

    @field_validator("allowed_upload_content_types")
    @classmethod
    def _normalise_content_types(cls, value: list[str]) -> list[str]:
        content_types: list[str] = []
        for item in value:
            cleaned = item.split(";", 1)[0].strip().lower()
            if cleaned and cleaned not in content_types:
                content_types.append(cleaned)
        if not content_types:
            raise ValueError("At least one upload content type must be configured")
        return content_types

    @field_validator("allowed_upload_extensions")
    @classmethod
    def _normalise_extensions(cls, value: list[str]) -> list[str]:
        extensions: list[str] = []
        for item in value:
            cleaned = item.strip().lower()
            if not cleaned:
                continue
            if not cleaned.startswith("."):
                cleaned = f".{cleaned}"
            if cleaned not in extensions:
                extensions.append(cleaned)
        if not extensions:
            raise ValueError("At least one upload extension must be configured")
        return extensions

    @field_validator("max_upload_size_bytes", "max_supporting_documents")
    @classmethod
    def _require_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Value must be greater than zero")
        return value

    @field_validator("min_supporting_documents")
    @classmethod
    def _require_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Value must be zero or greater")
        return value

    @model_validator(mode="after")
    def _validate_document_limits(self) -> "Settings":
        if self.min_supporting_documents > self.max_supporting_documents:
            raise ValueError(
                "min_supporting_documents must not exceed max_supporting_documents"
            )
        return self

    @property
    def cors_allow_credentials(self) -> bool:
        """Credentials cannot be combined with a wildcard CORS origin."""
        return "*" not in self.cors_origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached)."""
    return Settings()
