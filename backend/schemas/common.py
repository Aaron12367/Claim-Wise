"""Shared response envelopes used by every endpoint."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

DataT = TypeVar("DataT")


class ErrorDetail(BaseModel):
    """Machine-readable error information."""

    code: str = Field(description="Stable error code, for example VALIDATION_ERROR.")
    message: str = Field(description="Human-readable explanation of the error.")
    details: dict[str, Any] | None = Field(
        default=None,
        description="Optional field-level or context-specific error details.",
    )


class SuccessResponse(BaseModel, Generic[DataT]):
    """Successful response envelope."""

    status: Literal["success"] = "success"
    data: DataT
    error: None = None


class ErrorResponse(BaseModel):
    """Error response envelope (used in OpenAPI documentation)."""

    status: Literal["error"] = "error"
    data: None = None
    error: ErrorDetail
