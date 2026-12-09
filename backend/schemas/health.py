"""Health-check response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthData(BaseModel):
    """Service health information."""

    status: Literal["ok"] = "ok"
    service: str = Field(description="Human-readable service name.")
    version: str = Field(description="Backend API version.")
    environment: str = Field(description="Deployment environment name.")
    timestamp: datetime = Field(description="ISO 8601 time the check was served (UTC).")
