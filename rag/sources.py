"""Source metadata for the IRDAI corpus.

Only documents that were actually obtained from IRDAI (or an official IRDAI
publication) are registered here. Unknown filenames receive neutral fallback
metadata rather than a guessed regulator or citation.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

IRDAI_PUBLISHER = "Insurance Regulatory and Development Authority of India (IRDAI)"


@dataclass(frozen=True)
class DocumentMetadata:
    """Bibliographic metadata preserved with every indexed chunk."""

    doc_id: str
    title: str
    publisher: str
    filename: str
    reference: str | None = None
    document_type: str = "unknown"
    effective_date: str | None = None
    source_url: str | None = None

    @property
    def source_label(self) -> str:
        """Human-readable source reference used in retrieval results."""
        if self.reference:
            return f"{self.title} ({self.reference})"
        return self.title

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# The document in rag/data was verified against IRDAI's official document
# listing (documentId=4942918) and its bilingual PDF (version 2.1).
KNOWN_SOURCES: dict[str, DocumentMetadata] = {
    "irdaihealth.pdf": DocumentMetadata(
        doc_id="irdai_health_master_circular_2024",
        title="Master Circular on Health Insurance Business",
        publisher=IRDAI_PUBLISHER,
        filename="irdaihealth.pdf",
        reference="IRDAI/HLT/CIR/PRO/84/5/2024",
        document_type="master_circular",
        effective_date="2024-05-29",
        source_url=(
            "https://irdai.gov.in/web/guest/document-detail?documentId=4942918"
        ),
    ),
}


def metadata_for_file(filename: str) -> DocumentMetadata:
    """Return registered metadata, or neutral metadata for an unknown file."""
    known = KNOWN_SOURCES.get(filename)
    if known is not None:
        return known

    stem = filename.rsplit(".", 1)[0]
    return DocumentMetadata(
        doc_id=stem.lower().replace(" ", "_"),
        title=stem.replace("_", " ").replace("-", " ").strip().title(),
        publisher="Unspecified",
        filename=filename,
    )
