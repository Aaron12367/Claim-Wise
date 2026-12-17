"""Real HTTP flows must survive app reconstruction and be visible in SQLite."""

import json
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app
from backend.domain.claim import ClaimRecord, DocumentMetadata, UploadedDocument
from backend.repositories.sqlite_store import SqliteStore

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n%%EOF\n"


def test_claim_assessment_and_review_survive_restart(tmp_path):
    db = tmp_path / "claims.db"
    settings = Settings(
        environment="test",
        database_path=str(db),
        uploads_dir=str(tmp_path / "uploads"),
    )
    with TestClient(create_app(settings)) as client:
        intake = client.post(
            "/api/v1/claims",
            data={"claim_amount": "25000.00", "diagnosis_code": "A01.1", "policy_id": "POL-123"},
            files={"supporting_documents": ("letter.pdf", PDF, "application/pdf")},
        )
        assert intake.status_code == 201, intake.text
        claim_id = intake.json()["data"]["claim_id"]
        assessment = client.post(
            f"/api/v1/claims/{claim_id}/assessment",
            json={"rejection_reason": "NON_DISCLOSURE"},
        )
        assert assessment.status_code == 200, assessment.text
        verdict = assessment.json()["data"]["verdict"]
        assert verdict in {"APPROVE", "REJECT", "ESCALATE_FOR_APPEAL", "INSUFFICIENT_INFO"}

    # A fresh app must find the original claim and decision without in-process state.
    with TestClient(create_app(settings)) as restarted:
        review = restarted.post(
            f"/api/v1/claims/{claim_id}/reviews",
            json={"reviewer_action": "CONFIRM", "reviewer_verdict": verdict},
        )
        assert review.status_code == 201, review.text
        listing = restarted.get(f"/api/v1/claims/{claim_id}/reviews")
        assert listing.status_code == 200
        assert len(listing.json()["data"]) == 1

    with sqlite3.connect(db) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        claim = conn.execute(
            "SELECT claim_id, status, rejection_reason, uploaded_document_path, claim_payload_json "
            "FROM claims WHERE claim_id = ?", (claim_id,),
        ).fetchone()
        decision = conn.execute(
            "SELECT assessment_id, claim_id, verdict, assessment_json FROM assessments WHERE claim_id = ?",
            (claim_id,),
        ).fetchone()
        feedback = conn.execute(
            "SELECT claim_id, assessment_id, reviewer_action, agreement_reward "
            "FROM human_reviews WHERE claim_id = ?", (claim_id,),
        ).fetchone()
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert claim[0] == decision[1] == feedback[0] == claim_id
    assert claim[1] == "ASSESSED"
    assert decision[2] == verdict
    assert json.loads(decision[3]) == assessment.json()["data"]
    assert feedback[1] == decision[0]
    assert feedback[2:] == ("CONFIRM", 1)
    paths = json.loads(claim[3])
    assert len(paths) == 1 and Path(paths[0]).read_bytes() == PDF
    assert "content" not in json.loads(claim[4])


def test_extracted_pdf_text_is_reloaded_from_disk_not_database(tmp_path):
    store = SqliteStore(tmp_path / "claims.db", tmp_path / "uploads")
    record = ClaimRecord(
        claim_id="claim-document-test", claim_amount=Decimal("100.00"),
        diagnosis_code="A01.1", policy_id="POL-123",
        supporting_documents=(DocumentMetadata("letter.pdf", "application/pdf", len(PDF)),),
        submitted_at=datetime.now(timezone.utc),
        extracted_document_text="actual extracted PDF passage",
    )
    store.add_claim(record, (UploadedDocument("letter.pdf", "application/pdf", PDF),))
    assert store.get(record.claim_id).extracted_document_text == record.extracted_document_text
    with sqlite3.connect(store.path) as conn:
        row = conn.execute("SELECT claim_payload_json FROM claims WHERE claim_id = ?",
                           (record.claim_id,)).fetchone()
    assert "actual extracted PDF passage" not in row[0]
    assert Path(json.loads(row[0])["document_text_path"]).read_text() == record.extracted_document_text
