"""FastAPI integration tests for the assessment and review endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app

PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    b"trailer\n%%EOF\n"
)

CLAIM_DATA = {
    "claim_amount": "25000.00",
    "diagnosis_code": "A01.1",
    "policy_id": "POLICY-EXAMPLE-001",
}


@pytest.fixture()
def app_settings(tmp_path) -> Settings:
    # Disable auto-loading so tests use the injected fake workflow service.
    return Settings(environment="test", workflow_enabled=False,
                    database_path=str(tmp_path / "claims.db"), uploads_dir=str(tmp_path / "uploads"))


@pytest.fixture()
def client(app_settings, workflow_service):
    app = create_app(app_settings, workflow_service=workflow_service)
    with TestClient(app) as test_client:
        yield test_client


def _submit_claim(client: TestClient) -> str:
    response = client.post(
        "/api/v1/claims",
        data=CLAIM_DATA,
        files=[
            (
                "supporting_documents",
                ("discharge_summary.pdf", PDF_BYTES, "application/pdf"),
            )
        ],
    )
    assert response.status_code == 201
    return response.json()["data"]["claim_id"]


def _assess(client: TestClient, claim_id: str, **overrides):
    payload = {
        "network_status": "in_network",
        "claim_history": 0,
        "policy_tenure": 60,
        "claim_text": "routine follow up stable condition",
    }
    payload.update(overrides)
    return client.post(
        f"/api/v1/claims/{claim_id}/assessment",
        json=payload,
    )


def test_fastapi_runs_assessment_and_returns_contract_shape(client):
    claim_id = _submit_claim(client)

    response = _assess(client, claim_id)

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None

    data = payload["data"]
    assert data["claim_id"] == claim_id
    assert data["verdict"] == "APPROVE"
    assert data["reasoning"]
    assert data["assessment"]["initial_classification"] == "LOW_RISK"
    assert data["assessment"]["risk_score"] == pytest.approx(0.10)
    assert data["assessment"]["risk_score"] == pytest.approx(0.10)
    assert data["assessment"]["compliance"] is None


def test_fastapi_flagged_claim_rejects_with_rag_citation(client):
    claim_id = _submit_claim(client)

    response = _assess(
        client,
        claim_id,
        network_status="out_of_network",
        claim_history=5,
        policy_tenure=10,
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["verdict"] == "REJECT"
    compliance = data["assessment"]["compliance"]
    assert compliance["retrieval_status"] == "completed"
    assert compliance["retrieved_chunks"][0]["source"] == "Synthetic Test Regulation"
    assert "not proof of fraud" in data["reasoning"].lower()


def test_fastapi_records_and_lists_human_review(client):
    claim_id = _submit_claim(client)
    assessment = _assess(client, claim_id)
    assert assessment.status_code == 200
    assert assessment.json()["data"]["verdict"] == "APPROVE"

    review = client.post(
        f"/api/v1/claims/{claim_id}/reviews",
        json={
            "reviewer_action": "OVERRIDE",
            "reviewer_verdict": "ESCALATE_FOR_APPEAL",
            "review_notes": "A human reviewer wants a second check.",
        },
    )

    assert review.status_code == 201
    review_data = review.json()["data"]
    assert review_data["system_verdict"] == "APPROVE"
    assert review_data["reviewer_verdict"] == "ESCALATE_FOR_APPEAL"
    assert review_data["overturned"] is True
    assert review_data["reward_signal"] == -1.0
    assert review_data["system_reasoning"]

    listing = client.get(f"/api/v1/claims/{claim_id}/reviews")

    assert listing.status_code == 200
    records = listing.json()["data"]
    assert len(records) == 1
    assert records[0]["reviewer_action"] == "OVERRIDE"


def test_fastapi_rejects_review_before_assessment(client):
    claim_id = _submit_claim(client)

    response = client.post(
        f"/api/v1/claims/{claim_id}/reviews",
        json={
            "reviewer_action": "CONFIRM",
            "reviewer_verdict": "APPROVE",
        },
    )

    assert response.status_code == 409
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "CONFLICT"


def test_fastapi_rejects_inconsistent_review(client):
    claim_id = _submit_claim(client)
    _assess(client, claim_id)

    response = client.post(
        f"/api/v1/claims/{claim_id}/reviews",
        json={
            "reviewer_action": "CONFIRM",
            "reviewer_verdict": "REJECT",
        },
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"


def test_fastapi_returns_404_for_unknown_claim(client):
    response = _assess(client, "claim-does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_fastapi_validates_assessment_features(client):
    claim_id = _submit_claim(client)

    response = client.post(
        f"/api/v1/claims/{claim_id}/assessment",
        json={"claim_history": "many", "continuous_coverage_months": -1},
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
    assert "claim_history" in payload["error"]["details"]


def test_fastapi_returns_503_when_workflow_is_unavailable():
    settings = Settings(environment="test", workflow_enabled=False)
    app = create_app(settings)

    with TestClient(app) as client:
        claim_id = _submit_claim(client)
        response = _assess(client, claim_id)

    assert response.status_code == 503
    payload = response.json()
    assert payload["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "workflow" in payload["error"]["message"].lower()
