"""Aggregate versioned API routes."""

from fastapi import APIRouter

from backend.api.routes import claims

api_router = APIRouter()
api_router.include_router(claims.router)

__all__ = ["api_router"]
