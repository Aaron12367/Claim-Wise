"""Claim intake business logic.

Phase 1 deliberately stops after intake validation and storage. The ML, RAG,
and LangGraph stages described in PROJECT CONTEXT.md are not invoked here, and
no prediction, score, compliance result, or verdict is generated. The async
service method is intentionally shaped so those stages can be added later
without changing the HTTP layer.
"""

from __future__ import annotations

import io
import logging
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Sequence
from uuid import uuid4

from backend.core.config import Settings
from backend.core.exceptions import (
    DocumentTooLargeError,
    DocumentValidationError,
    EmptyDocumentError,
    MissingDocumentsError,
    TooManyDocumentsError,
    UnsupportedDocumentTypeError,
)
from backend.domain.claim import ClaimRecord, DocumentMetadata, UploadedDocument
from backend.repositories.claim_repository import ClaimRepository
from backend.schemas.claim import ClaimCreate, ProcessingStatus

logger = logging.getLogger(__name__)

_CONTENT_TYPE_ALIASES: dict[str, str] = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
    "application/x-pdf": "application/pdf",
}

# Expected MIME type per accepted extension.
_EXTENSION_CONTENT_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

# Basic magic-number checks. They are not a virus scanner, but they prevent a
# non-PDF (for example) from being accepted simply because it was renamed.
_FILE_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
}


def _normalise_content_type(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.split(";", 1)[0].strip().lower()
    if not cleaned:
        return None
    return _CONTENT_TYPE_ALIASES.get(cleaned, cleaned)


def _extract_document_text(
    documents: Sequence[UploadedDocument], *, max_chars: int = 60000
) -> str:
    """Extract bounded text from uploaded PDFs for the assessment workflow.

    Image uploads are validation-only (no OCR dependency). PDF extraction is
    best-effort: unreadable files yield no text instead of failing intake.
    """
    parts: list[str] = []
    total = 0
    for document in documents:
        content_type = _normalise_content_type(document.content_type)
        filename = (document.filename or "").lower()
        if content_type != "application/pdf" and not filename.endswith(".pdf"):
            continue
        try:
            import pdfplumber
        except ImportError:
            logger.debug("pdfplumber unavailable; document text extraction skipped")
            return ""
        try:
            with pdfplumber.open(io.BytesIO(document.content)) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        except Exception:  # noqa: BLE001 - extraction must never break intake
            logger.warning("Could not extract text from uploaded PDF %s", filename)
            continue
        cleaned = text.strip()
        if cleaned:
            parts.append(cleaned)
            total += len(cleaned)
            if total >= max_chars:
                break
    return "\n\n".join(parts)[:max_chars]


def _safe_filename(value: str | None) -> str:
    """Return a basename only, preventing path traversal in stored metadata."""
    if not value:
        return ""
    # Normalise both Windows and POSIX separators before taking the basename.
    candidate = value.replace("\\", "/").split("/")[-1]
    candidate = candidate.replace("\x00", "").strip()
    return candidate


class ClaimService:
    """Validates and records incoming claims."""

    def __init__(self, repository: ClaimRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings
        self._allowed_content_types = frozenset(
            settings.allowed_upload_content_types
        )
        self._allowed_extensions = frozenset(settings.allowed_upload_extensions)

    async def submit_claim(
        self,
        claim: ClaimCreate,
        documents: Sequence[UploadedDocument],
        user_id: str | None = None,
    ) -> ClaimRecord:
        """Validate documents, create a claim record, and store it.

        The claim metadata is already validated by :class:`ClaimCreate`.
        Document validation happens here so the rules live in one place and
        apply regardless of which transport calls the service.
        """
        validated_documents = self._validate_documents(documents)
        extracted_text = _extract_document_text(documents)

        record = ClaimRecord(
            claim_id=f"claim-{uuid4().hex}",
            claim_amount=claim.claim_amount,
            diagnosis_code=claim.diagnosis_code,
            policy_id=claim.policy_id,
            supporting_documents=validated_documents,
            submitted_at=datetime.now(timezone.utc),
            processing_status=ProcessingStatus.RECEIVED,
            extracted_document_text=extracted_text,
            user_id=user_id,
        )
        if hasattr(self._repository, "add_claim"):
            self._repository.add_claim(record, tuple(documents))
        else:
            self._repository.add(record)

        # Extension point for Phase 2: invoke the ML/RAG/LangGraph assessment
        # here and persist real results. Nothing is fabricated in Phase 1.
        logger.info("Claim %s received with %d document(s)", record.claim_id, len(validated_documents))
        return record

    def _validate_documents(
        self,
        documents: Sequence[UploadedDocument],
    ) -> tuple[DocumentMetadata, ...]:
        count = len(documents)
        minimum = self._settings.min_supporting_documents
        maximum = self._settings.max_supporting_documents

        if count < minimum:
            raise MissingDocumentsError(
                details={
                    "supporting_documents": (
                        f"At least {minimum} supporting document(s) are required."
                    )
                },
            )

        if count > maximum:
            raise TooManyDocumentsError(
                message=(
                    f"A maximum of {maximum} supporting document(s) is allowed; "
                    f"received {count}."
                ),
                details={
                    "supporting_documents": {
                        "received": count,
                        "maximum": maximum,
                    }
                },
            )

        return tuple(self._validate_document(document) for document in documents)

    def _validate_document(self, document: UploadedDocument) -> DocumentMetadata:
        filename = _safe_filename(document.filename)
        if not filename:
            raise DocumentValidationError(
                message="Every supporting document must have a filename.",
                details={"filename": "A filename is required."},
            )

        if len(filename) > 255:
            raise DocumentValidationError(
                message="The uploaded filename is too long.",
                details={"filename": filename},
            )

        extension = PurePosixPath(filename).suffix.lower()
        if extension not in self._allowed_extensions:
            raise UnsupportedDocumentTypeError(
                message=(
                    f"Unsupported file type for '{filename}'. "
                    f"Allowed extensions: {', '.join(sorted(self._allowed_extensions))}."
                ),
                details={
                    "filename": filename,
                    "allowed_extensions": sorted(self._allowed_extensions),
                },
            )

        declared_content_type = _normalise_content_type(document.content_type)
        expected_content_type = _EXTENSION_CONTENT_TYPES.get(extension)

        if declared_content_type in {None, "application/octet-stream"}:
            content_type = expected_content_type
            if content_type is None:
                raise UnsupportedDocumentTypeError(
                    message=f"Could not determine a content type for '{filename}'.",
                    details={"filename": filename},
                )
        elif declared_content_type not in self._allowed_content_types:
            raise UnsupportedDocumentTypeError(
                message=(
                    f"Unsupported content type '{declared_content_type}' for "
                    f"'{filename}'."
                ),
                details={
                    "filename": filename,
                    "content_type": declared_content_type,
                    "allowed_content_types": sorted(self._allowed_content_types),
                },
            )
        else:
            content_type = declared_content_type
            if expected_content_type and content_type != expected_content_type:
                raise UnsupportedDocumentTypeError(
                    message=(
                        f"The declared content type '{content_type}' does not match "
                        f"the file extension '{extension}'."
                    ),
                    details={
                        "filename": filename,
                        "content_type": content_type,
                        "expected_content_type": expected_content_type,
                    },
                )

        size_bytes = len(document.content)
        if size_bytes == 0:
            raise EmptyDocumentError(
                message=f"The uploaded document '{filename}' is empty.",
                details={"filename": filename},
            )

        if size_bytes > self._settings.max_upload_size_bytes:
            raise DocumentTooLargeError(
                message=(
                    f"'{filename}' exceeds the maximum allowed size of "
                    f"{self._settings.max_upload_size_bytes} bytes."
                ),
                details={
                    "filename": filename,
                    "size_bytes": size_bytes,
                    "max_size_bytes": self._settings.max_upload_size_bytes,
                },
            )

        signatures = _FILE_SIGNATURES.get(extension)
        if signatures and not any(
            document.content.startswith(signature) for signature in signatures
        ):
            raise UnsupportedDocumentTypeError(
                message=(
                    f"The content of '{filename}' does not match its "
                    f"declared file type."
                ),
                details={"filename": filename},
            )

        return DocumentMetadata(
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
        )
