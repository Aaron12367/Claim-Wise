"""Corpus discovery and document loading for PDF and plain-text sources.

PDF text is extracted, not OCR'd. Scanned PDFs without a text layer will
produce no chunks; that limitation is reported instead of being hidden.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import pdfplumber

from rag.sources import DocumentMetadata, metadata_for_file

logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_SPACES_RE = re.compile(r"[ \t\u00a0]+")
_MULTI_NEWLINES_RE = re.compile(r"\n{3,}")
_PAGE_FOOTER_RE = re.compile(
    r"^\s*(?:पृष्ठ\s*/\s*)?Page\s+\d+\s*(?:/|of)\s*\d+\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PageText:
    """Extracted text for one page (or one whole text file)."""

    page_number: int | None
    text: str

    @property
    def is_empty(self) -> bool:
        return not self.text.strip()


@dataclass(frozen=True)
class Document:
    """A loaded source document with page-level text."""

    metadata: DocumentMetadata
    pages: tuple[PageText, ...]

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def full_text(self) -> str:
        return "\n".join(page.text for page in self.pages)


class DocumentLoader(Protocol):
    def load(self, path: Path) -> Document: ...


def clean_page_text(text: str) -> str:
    """Normalise extracted text while preserving paragraph breaks.

    Repeated page footers produced by the PDF are removed. No words are added,
    removed, or rewritten; this is whitespace and control-character cleanup.
    """
    if not text:
        return ""

    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)

    lines: list[str] = []
    for raw_line in cleaned.split("\n"):
        line = _SPACES_RE.sub(" ", raw_line).strip()
        if _PAGE_FOOTER_RE.match(line):
            continue
        lines.append(line)

    cleaned = "\n".join(lines)
    cleaned = _MULTI_NEWLINES_RE.sub("\n\n", cleaned)
    return cleaned.strip()


class PdfDocumentLoader:
    """Load a PDF using its embedded text layer."""

    def load(self, path: Path) -> Document:
        metadata = metadata_for_file(path.name)
        try:
            with pdfplumber.open(path) as pdf:
                pages = tuple(
                    PageText(
                        page_number=index,
                        text=clean_page_text(page.extract_text() or ""),
                    )
                    for index, page in enumerate(pdf.pages, start=1)
                )
        except Exception as exc:  # pdfplumber raises several parser errors
            raise ValueError(f"Could not read PDF document: {path}") from exc

        if not any(page.text.strip() for page in pages):
            raise ValueError(
                f"No extractable text in {path.name}. If it is a scanned PDF, "
                "a text layer (OCR) is required before ingestion."
            )

        return Document(metadata=metadata, pages=pages)


class TextDocumentLoader:
    """Load a UTF-8 text or Markdown file."""

    def load(self, path: Path) -> Document:
        metadata = metadata_for_file(path.name)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError(f"Could not read text document: {path}") from exc

        # Treat form feeds as page breaks when the author supplied them.
        raw_pages = text.split("\f")
        if len(raw_pages) > 1:
            pages = tuple(
                PageText(page_number=index, text=clean_page_text(raw))
                for index, raw in enumerate(raw_pages, start=1)
            )
        else:
            pages = (PageText(page_number=1, text=clean_page_text(text)),)

        return Document(metadata=metadata, pages=pages)


def discover_corpus_files(corpus_dir: str | Path) -> list[Path]:
    """Return supported corpus files in deterministic order."""
    directory = Path(corpus_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Corpus directory not found: {directory}")
    if not directory.is_dir():
        raise ValueError(f"Corpus path is not a directory: {directory}")

    files = sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )
    if not files:
        raise ValueError(
            f"No supported documents ({', '.join(sorted(SUPPORTED_SUFFIXES))}) "
            f"found in {directory}"
        )
    return files


def load_document(path: str | Path) -> Document:
    """Load one document based on its suffix."""
    document_path = Path(path)
    suffix = document_path.suffix.lower()

    if suffix == ".pdf":
        return PdfDocumentLoader().load(document_path)
    if suffix in {".txt", ".md"}:
        return TextDocumentLoader().load(document_path)

    raise ValueError(f"Unsupported document type: {document_path.suffix}")


def load_corpus(corpus_dir: str | Path) -> list[Document]:
    """Load every supported document in a corpus directory."""
    documents: list[Document] = []
    for path in discover_corpus_files(corpus_dir):
        document = load_document(path)
        if not document.full_text.strip():
            logger.warning("Skipping empty document: %s", path)
            continue
        documents.append(document)

    if not documents:
        raise ValueError(f"No usable documents found in {corpus_dir}")
    return documents
