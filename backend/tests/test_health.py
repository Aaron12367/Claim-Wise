"""Health, documentation, and CORS tests."""

from __future__ import annotations


def test_health_returns_success_envelope(client):
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None
    data = payload["data"]
    assert data["status"] == "ok"
    assert data["service"] == "AI Claim Fighter API"
    assert data["version"] == "0.1.0"
    assert data["environment"] == "test"
    assert data["timestamp"]


def test_swagger_ui_and_openapi_are_available(client):
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "text/html" in docs_response.headers["content-type"]

    schema_response = client.get("/openapi.json")
    assert schema_response.status_code == 200
    schema = schema_response.json()
    assert schema["info"]["title"] == "AI Claim Fighter API"
    assert "/health" in schema["paths"]
    assert "/api/v1/claims" in schema["paths"]

    request_body = schema["paths"]["/api/v1/claims"]["post"]["requestBody"]
    assert "multipart/form-data" in request_body["content"]


def test_cors_preflight_allows_configured_origin(client):
    response = client.options(
        "/api/v1/claims",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
