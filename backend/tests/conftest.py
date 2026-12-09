"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        environment="test",
        cors_origins=["http://localhost:3000"],
        max_upload_size_bytes=1024 * 1024,
        min_supporting_documents=1,
        max_supporting_documents=5,
    )


@pytest.fixture()
def app(test_settings: Settings):
    return create_app(test_settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def small_upload_client():
    settings = Settings(environment="test", max_upload_size_bytes=16)
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def single_document_client():
    settings = Settings(
        environment="test",
        min_supporting_documents=1,
        max_supporting_documents=1,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
