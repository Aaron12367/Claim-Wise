"""Domain-level exceptions that map onto the structured API error envelope."""

from __future__ import annotations

from typing import Any


class APIError(Exception):
    """Base class for errors that should be returned to API clients."""

    status_code: int = 500
    code: str = "API_ERROR"
    default_message: str = "An API error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class ClaimValidationError(APIError):
    """The claim payload is present but does not satisfy validation rules."""

    status_code = 422
    code = "VALIDATION_ERROR"
    default_message = "Claim request validation failed."


class MissingDocumentsError(ClaimValidationError):
    """No supporting documents were supplied where at least one is required."""

    default_message = "At least one supporting document is required."


class DocumentValidationError(APIError):
    """An uploaded supporting document is invalid."""

    status_code = 400
    code = "INVALID_DOCUMENT"
    default_message = "The uploaded document is invalid."


class UnsupportedDocumentTypeError(DocumentValidationError):
    """The uploaded document's extension, MIME type, or content is unsupported."""

    status_code = 415
    code = "UNSUPPORTED_DOCUMENT_TYPE"
    default_message = "The uploaded document type is not supported."


class DocumentTooLargeError(DocumentValidationError):
    """An uploaded document exceeds the configured size limit."""

    status_code = 413
    code = "DOCUMENT_TOO_LARGE"
    default_message = "The uploaded document exceeds the maximum allowed size."


class TooManyDocumentsError(DocumentValidationError):
    """More documents were supplied than the configured maximum."""

    status_code = 400
    code = "TOO_MANY_DOCUMENTS"
    default_message = "Too many supporting documents were uploaded."


class EmptyDocumentError(DocumentValidationError):
    """The uploaded document contains no data."""

    code = "INVALID_DOCUMENT"
    default_message = "The uploaded document is empty."


class UploadReadError(DocumentValidationError):
    """The server could not read the uploaded document."""

    code = "FILE_UPLOAD_ERROR"
    default_message = "The uploaded document could not be read."
