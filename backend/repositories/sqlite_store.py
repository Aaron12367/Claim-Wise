"""SQLite persistence shared by intake, decisions and reviews."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from backend.core.enums import ProcessingStatus
from backend.domain.claim import ClaimRecord, DocumentMetadata, UploadedDocument
from orchestration.contracts import ClaimDecision
from orchestration.review import HumanReviewRecord, _summarize

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    google_id TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    profile_picture_url TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_nonces (
    nonce_hash TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    submitted_at TEXT NOT NULL,
    policyholder_name TEXT,
    policy_number TEXT,
    diagnosis_code TEXT,
    claim_amount REAL,
    status TEXT NOT NULL,
    rejection_reason TEXT,
    uploaded_document_path TEXT,
    claim_payload_json TEXT NOT NULL,
    user_id TEXT REFERENCES users(user_id)
);
CREATE TABLE IF NOT EXISTS assessments (
    assessment_id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(claim_id),
    assessed_at TEXT NOT NULL,
    verdict TEXT NOT NULL,
    reasoning TEXT NOT NULL,
    classification TEXT,
    risk_score REAL,
    compliance_json TEXT,
    assessment_json TEXT NOT NULL,
    requires_human_review INTEGER NOT NULL DEFAULT 0,
    decision_state_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS human_reviews (
    review_id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(claim_id),
    assessment_id TEXT REFERENCES assessments(assessment_id),
    reviewed_at TEXT NOT NULL,
    reviewer_action TEXT NOT NULL,
    reviewer_verdict TEXT NOT NULL,
    original_verdict TEXT NOT NULL,
    review_notes TEXT,
    agreement_reward INTEGER,
    review_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assessments_claim_id ON assessments(claim_id);
CREATE INDEX IF NOT EXISTS idx_reviews_claim_id ON human_reviews(claim_id);
CREATE INDEX IF NOT EXISTS idx_reviews_assessment_id ON human_reviews(assessment_id);
"""


class SqliteStore:
    def __init__(self, path: str | Path, uploads_dir: str | Path):
        self.path = Path(path)
        self.uploads_dir = Path(uploads_dir)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(SCHEMA)
            # A database initialized by an earlier local run may lack this
            # nullable field; retain its existing rows on upgrade.
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(claims)")}
            if "policyholder_name" not in columns:
                conn.execute("ALTER TABLE claims ADD COLUMN policyholder_name TEXT")
            if "user_id" not in columns:
                conn.execute("ALTER TABLE claims ADD COLUMN user_id TEXT REFERENCES users(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_user_id ON claims(user_id)")

    @contextmanager
    def connection(self):
        # Connections are short-lived and used only on the calling thread.
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get(self, claim_id: str) -> ClaimRecord | None:
        from datetime import datetime
        from decimal import Decimal

        with self.connection() as conn:
            row = conn.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
        if row is None:
            return None
        payload = json.loads(row["claim_payload_json"])
        return ClaimRecord(
            claim_id=row["claim_id"], claim_amount=Decimal(payload["claim_amount"]),
            user_id=row["user_id"],
            diagnosis_code=row["diagnosis_code"], policy_id=payload["policy_id"],
            supporting_documents=tuple(DocumentMetadata(**d) for d in payload["supporting_documents"]),
            submitted_at=datetime.fromisoformat(row["submitted_at"]),
            processing_status=ProcessingStatus(row["status"] if row["status"] == "RECEIVED" else "RECEIVED"),
            extracted_document_text=(
                Path(payload["document_text_path"]).read_text(encoding="utf-8")
                if payload.get("document_text_path") else ""
            ),
        )

    def count(self) -> int:
        with self.connection() as conn:
            return conn.execute("SELECT count(*) FROM claims").fetchone()[0]

    def add_decision(self, decision: ClaimDecision) -> None:
        assessment = decision.assessment
        compliance = assessment.get("compliance")
        context = decision.state.get("claim_input", {})
        reason = context.get("rejection_reason") if isinstance(context, dict) else None
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO assessments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(uuid4()), decision.claim_id, decision.decided_at, decision.verdict,
                 decision.reasoning, assessment.get("initial_classification"), assessment.get("risk_score"),
                 json.dumps(compliance, default=str) if compliance is not None else None,
                 json.dumps(decision.to_contract_dict(), default=str),
                 int(decision.verdict in {"ESCALATE_FOR_APPEAL", "INSUFFICIENT_INFO"}),
                 json.dumps(decision.state, default=str)),
            )
            conn.execute(
                "UPDATE claims SET status = ?, rejection_reason = ? WHERE claim_id = ?",
                ("ASSESSED", reason, decision.claim_id),
            )

    def latest_decision(self, claim_id: str) -> ClaimDecision | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM assessments WHERE claim_id = ? ORDER BY assessed_at DESC, rowid DESC LIMIT 1",
                (claim_id,),
            ).fetchone()
        if row is None:
            return None
        data = json.loads(row["assessment_json"])
        return ClaimDecision(
            claim_id=claim_id, verdict=row["verdict"], reasoning=row["reasoning"],
            assessment=data["assessment"], decided_at=row["assessed_at"],
            state=json.loads(row["decision_state_json"]),
        )

    def add(self, record: ClaimRecord, documents: tuple[UploadedDocument, ...] = ()) -> None:
        self.add_claim(record, documents)

    def add_claim(self, record: ClaimRecord, documents: tuple[UploadedDocument, ...] = ()) -> None:
        paths: list[str] = []
        try:
            if documents:
                directory = self.uploads_dir / record.claim_id
                directory.mkdir(parents=True, exist_ok=True)
                for index, document in enumerate(documents):
                    extension = Path(record.supporting_documents[index].filename).suffix.lower()
                    path = directory / f"{uuid4().hex}{extension}"
                    with path.open("xb") as output:
                        output.write(document.content)
                    paths.append(str(path))
            text_path = None
            if record.extracted_document_text:
                directory = self.uploads_dir / record.claim_id
                directory.mkdir(parents=True, exist_ok=True)
                path = directory / f"{uuid4().hex}.txt"
                path.write_text(record.extracted_document_text, encoding="utf-8")
                paths.append(str(path))
                text_path = str(path)
            payload = {
                "claim_amount": str(record.claim_amount), "diagnosis_code": record.diagnosis_code,
                "policy_id": record.policy_id,
                "supporting_documents": [
                    {"filename": d.filename, "content_type": d.content_type, "size_bytes": d.size_bytes}
                    for d in record.supporting_documents
                ],
                "document_text_path": text_path,
            }
            with self.connection() as conn:
                conn.execute(
                    "INSERT INTO claims (claim_id, submitted_at, policyholder_name, policy_number, "
                    "diagnosis_code, claim_amount, status, rejection_reason, uploaded_document_path, "
                    "claim_payload_json, user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (record.claim_id, record.submitted_at.isoformat(), None, record.policy_id,
                     record.diagnosis_code, float(record.claim_amount), record.processing_status.value,
                     None, json.dumps(paths[:len(documents)]) if documents else None, json.dumps(payload),
                     record.user_id),
                )
        except BaseException:
            for path in paths:
                Path(path).unlink(missing_ok=True)
            raise


class SqliteReviewStore:
    def __init__(self, store: SqliteStore):
        self.store = store

    def add(self, record: HumanReviewRecord) -> None:
        with self.store.connection() as conn:
            assessment = conn.execute(
                "SELECT assessment_id FROM assessments WHERE claim_id = ? "
                "ORDER BY assessed_at DESC, rowid DESC LIMIT 1", (record.claim_id,),
            ).fetchone()
            conn.execute(
                """INSERT INTO human_reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(uuid4()), record.claim_id, assessment["assessment_id"] if assessment else None,
                 record.recorded_at, record.reviewer_action, record.reviewer_verdict,
                 record.system_verdict, record.review_notes,
                 int(record.reward_signal) if record.reward_signal is not None else None,
                 json.dumps(record.to_dict(), default=str)),
            )

    def all(self) -> list[HumanReviewRecord]:
        with self.store.connection() as conn:
            rows = conn.execute("SELECT review_json FROM human_reviews ORDER BY reviewed_at, rowid").fetchall()
        return [HumanReviewRecord.from_dict(json.loads(row[0])) for row in rows]

    def for_claim(self, claim_id: str) -> list[HumanReviewRecord]:
        with self.store.connection() as conn:
            rows = conn.execute(
                "SELECT review_json FROM human_reviews WHERE claim_id = ? ORDER BY reviewed_at, rowid",
                (claim_id,),
            ).fetchall()
        return [HumanReviewRecord.from_dict(json.loads(row[0])) for row in rows]

    def summary(self) -> dict:
        return _summarize(self.all())
