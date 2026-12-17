"""Claim submission, validation, and upload tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    b"trailer\n%%EOF\n"
)
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8

VALID_METADATA = {
    "claim_amount": "25000.00",
    "diagnosis_code": "A01.1",
    "policy_id": "POLICY-EXAMPLE-001",
}


def _pdf(name: str = "discharge_summary.pdf", content_type: str = "application/pdf"):
    return ("supporting_documents", (name, PDF_BYTES, content_type))


def _post_claim(client, *, data=None, files=None):
    return client.post(
        "/api/v1/claims",
        data=VALID_METADATA if data is None else data,
        files=[_pdf()] if files is None else files,
    )


def _assert_error(response, status_code: int, code: str):
    assert response.status_code == status_code
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["data"] is None
    assert payload["error"]["code"] == code
    return payload


def _assert_validation_error(response, field: str):
    payload = _assert_error(response, 422, "VALIDATION_ERROR")
    assert field in payload["error"]["details"]
    assert payload["error"]["message"] == "Claim request validation failed."


def test_submit_valid_claim_returns_record_without_fake_assessment(client):
    response = _post_claim(client)

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None

    data = payload["data"]
    assert data["claim_id"].startswith("claim-")
    assert data["processing_status"] == "RECEIVED"
    assert data["claim_amount"] == 25000.0
    assert data["diagnosis_code"] == "A01.1"
    assert data["policy_id"] == "POLICY-EXAMPLE-001"
    assert data["submitted_at"]

    # Phase 1 must not invent an assessment or verdict.
    assert data["verdict"] is None
    assert data["reasoning"] is None
    assert data["assessment"] == {
        "initial_classification": None,
        "risk_score": None,
        "fraud_score": None,
        "compliance": None,
    }

    assert data["supporting_documents"] == [
        {
            "filename": "discharge_summary.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(PDF_BYTES),
        }
    ]


def test_submit_claim_accepts_multiple_supported_documents(client):
    response = _post_claim(
        client,
        files=[
            _pdf(),
            ("supporting_documents", ("scan.png", PNG_BYTES, "image/png")),
        ],
    )

    assert response.status_code == 201
    documents = response.json()["data"]["supporting_documents"]
    assert [document["filename"] for document in documents] == [
        "discharge_summary.pdf",
        "scan.png",
    ]
    assert documents[1]["content_type"] == "image/png"


def test_octet_stream_upload_infers_content_type_from_extension(client):
    response = _post_claim(
        client,
        files=[_pdf(content_type="application/octet-stream")],
    )

    assert response.status_code == 201
    document = response.json()["data"]["supporting_documents"][0]
    assert document["content_type"] == "application/pdf"


def test_upload_filename_is_sanitised_to_basename(client):
    response = _post_claim(
        client,
        files=[_pdf(name="../../outside/evil.pdf")],
    )

    assert response.status_code == 201
    document = response.json()["data"]["supporting_documents"][0]
    assert document["filename"] == "evil.pdf"


@pytest.mark.parametrize("amount", ["0", "-10.00", "abc", ""])
def test_invalid_claim_amount_is_rejected(client, amount):
    data = {**VALID_METADATA, "claim_amount": amount}
    response = _post_claim(client, data=data)

    _assert_validation_error(response, "claim_amount")


def test_missing_claim_amount_is_rejected(client):
    data = {key: value for key, value in VALID_METADATA.items() if key != "claim_amount"}
    response = _post_claim(client, data=data)

    _assert_validation_error(response, "claim_amount")


@pytest.mark.parametrize("code", ["", "BAD CODE", "A01.1!", "X" * 33])
def test_invalid_diagnosis_code_is_rejected(client, code):
    data = {**VALID_METADATA, "diagnosis_code": code}
    response = _post_claim(client, data=data)

    _assert_validation_error(response, "diagnosis_code")


@pytest.mark.parametrize("policy_id", ["", "POLICY#123", "P" * 65])
def test_invalid_policy_id_is_rejected(client, policy_id):
    data = {**VALID_METADATA, "policy_id": policy_id}
    response = _post_claim(client, data=data)

    _assert_validation_error(response, "policy_id")


def test_missing_supporting_documents_is_rejected(client):
    response = client.post("/api/v1/claims", data=VALID_METADATA, files=[])

    _assert_validation_error(response, "supporting_documents")


def test_unsupported_document_extension_is_rejected(client):
    response = _post_claim(
        client,
        files=[("supporting_documents", ("notes.txt", b"hello", "text/plain"))],
    )

    payload = _assert_error(response, 415, "UNSUPPORTED_DOCUMENT_TYPE")
    assert payload["error"]["details"]["filename"] == "notes.txt"


def test_document_content_must_match_extension(client):
    response = _post_claim(
        client,
        files=[
            (
                "supporting_documents",
                ("fake.pdf", b"this is not a pdf", "application/pdf"),
            )
        ],
    )

    payload = _assert_error(response, 415, "UNSUPPORTED_DOCUMENT_TYPE")
    assert payload["error"]["details"]["filename"] == "fake.pdf"


def test_declared_content_type_must_match_extension(client):
    response = _post_claim(
        client,
        files=[_pdf(name="report.pdf", content_type="image/png")],
    )

    _assert_error(response, 415, "UNSUPPORTED_DOCUMENT_TYPE")


def test_empty_document_is_rejected(client):
    response = client.post(
        "/api/v1/claims",
        data=VALID_METADATA,
        files=[("supporting_documents", ("empty.pdf", b"", "application/pdf"))],
    )

    payload = _assert_error(response, 400, "INVALID_DOCUMENT")
    assert payload["error"]["details"]["filename"] == "empty.pdf"


def test_oversized_document_is_rejected(small_upload_client):
    response = small_upload_client.post(
        "/api/v1/claims",
        data=VALID_METADATA,
        files=[_pdf()],
    )

    payload = _assert_error(response, 413, "DOCUMENT_TOO_LARGE")
    assert payload["error"]["details"]["filename"] == "discharge_summary.pdf"


def test_too_many_documents_are_rejected(single_document_client):
    response = single_document_client.post(
        "/api/v1/claims",
        data=VALID_METADATA,
        files=[
            _pdf(),
            ("supporting_documents", ("scan.png", PNG_BYTES, "image/png")),
        ],
    )

    payload = _assert_error(response, 400, "TOO_MANY_DOCUMENTS")
    assert payload["error"]["details"]["supporting_documents"]["maximum"] == 1


def test_unknown_route_returns_error_envelope(client):
    response = client.get("/api/v1/unknown")

    payload = _assert_error(response, 404, "NOT_FOUND")
    assert payload["error"]["message"]


def test_method_not_allowed_returns_error_envelope(client):
    response = client.get("/api/v1/claims")

    _assert_error(response, 405, "METHOD_NOT_ALLOWED")


def test_unexpected_exception_returns_internal_error_envelope(app, monkeypatch):
    async def explode(*args, **kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(app.state.claim_service, "submit_claim", explode)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            "/api/v1/claims",
            data=VALID_METADATA,
            files=[_pdf()],
        )

    payload = _assert_error(response, 500, "INTERNAL_ERROR")
    assert payload["error"]["message"] == "An unexpected internal error occurred."


def test_extract_document_text_reads_uploaded_pdf():
    from backend.domain.claim import UploadedDocument
    from backend.services.claim_service import _extract_document_text

    pdf_path = Path(__file__).resolve().parents[2] / "rag" / "data" / "irdaihealth.pdf"
    if not pdf_path.exists():
        pytest.skip("IRDAI reference PDF not present in this checkout")

    text = _extract_document_text(
        [
            UploadedDocument(
                filename="rejection_letter.pdf",
                content_type="application/pdf",
                content=pdf_path.read_bytes(),
            )
        ]
    )

    assert "health insurance" in text.lower()
    assert len(text) <= 60000


def test_extract_document_text_ignores_images_and_unreadable_pdfs():
    from backend.domain.claim import UploadedDocument
    from backend.services.claim_service import _extract_document_text

    assert (
        _extract_document_text(
            [UploadedDocument(filename="scan.png", content_type="image/png", content=PNG_BYTES)]
        )
        == ""
    )
    assert (
        _extract_document_text(
            [UploadedDocument(filename="empty.pdf", content_type="application/pdf", content=PDF_BYTES)]
        )
        == ""
    )
