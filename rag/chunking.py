"""Sentence-aware, page-preserving text chunking.

Chunks never cross page boundaries, so every retrieved passage can be cited
with an exact page number. Section headings are detected on a best-effort
basis (Chapter / Annexure / lettered or Roman-numbered headings) and are
carried forward until the next heading. When no heading is found the section
is ``None`` rather than guessed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Iterable

from rag.config import ChunkingConfig
from rag.documents import Document
from rag.sources import DocumentMetadata

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WHITESPACE_RE = re.compile(r"\s+")

_HEADING_PATTERNS = (
    re.compile(r"^Chapter\s+[IVXLC]+\b.*$", re.IGNORECASE),
    re.compile(r"^Annexure\b.*$", re.IGNORECASE),
    re.compile(r"^[A-Z]\.\s+[A-Z][A-Za-z0-9 ,&/()'\-—–:]{3,120}$"),
    re.compile(r"^[IVX]{1,6}\.\s+[A-Z][A-Za-z0-9 ,&/()'\-—–:]{3,120}$"),
)


@dataclass(frozen=True)
class Chunk:
    """One citable unit of regulatory text."""

    chunk_id: str
    doc_id: str
    text: str
    page_number: int | None
    section: str | None
    metadata: DocumentMetadata


def _looks_like_heading(line: str) -> bool:
    stripped = line.strip().rstrip(":")
    if len(stripped) < 4 or len(stripped) > 160:
        return False
    return any(pattern.match(stripped) for pattern in _HEADING_PATTERNS)


def _hard_split(sentence: str, size: int) -> list[str]:
    """Split an over-long sentence at word boundaries without losing words."""
    if len(sentence) <= size:
        return [sentence]

    parts: list[str] = []
    current: list[str] = []
    current_length = 0

    for word in sentence.split():
        addition = len(word) + (1 if current else 0)
        if current and current_length + addition > size:
            parts.append(" ".join(current))
            current = [word]
            current_length = len(word)
        else:
            current.append(word)
            current_length += addition

    if current:
        parts.append(" ".join(current))
    return [part for part in parts if part]


class TextChunker:
    """Split documents into overlapping chunks without crossing pages."""

    def __init__(self, config: ChunkingConfig | None = None) -> None:
        self.config = config or ChunkingConfig()

    def chunk_document(self, document: Document) -> list[Chunk]:
        chunks: list[Chunk] = []
        current_section: str | None = None

        for page in document.pages:
            if page.is_empty:
                continue

            units = self._page_units(page.text, current_section)
            if units:
                # Track the last heading seen so it carries into later pages.
                current_section = units[-1][1]

            page_chunks = self._build_chunks(units)
            if (
                len(page_chunks) == 1
                and len(page_chunks[0][0]) < self.config.min_chunk_chars
            ):
                # Skip pages that contain only a stub (cover, footer, etc.).
                continue

            for index, (text, section) in enumerate(page_chunks):
                digest = hashlib.sha1(
                    f"{document.metadata.doc_id}|{page.page_number}|"
                    f"{index}|{text}".encode("utf-8")
                ).hexdigest()[:12]
                page_part = page.page_number if page.page_number is not None else 0
                chunks.append(
                    Chunk(
                        chunk_id=(
                            f"{document.metadata.doc_id}:p{page_part}:"
                            f"{index}:{digest}"
                        ),
                        doc_id=document.metadata.doc_id,
                        text=text,
                        page_number=page.page_number,
                        section=section,
                        metadata=document.metadata,
                    )
                )

        return chunks

    def chunk_documents(self, documents: Iterable[Document]) -> list[Chunk]:
        chunks: list[Chunk] = []
        for document in documents:
            chunks.extend(self.chunk_document(document))
        return chunks

    def _page_units(
        self,
        text: str,
        initial_section: str | None,
    ) -> list[tuple[str, str | None]]:
        units: list[tuple[str, str | None]] = []
        current_section = initial_section

        for raw_line in text.split("\n"):
            line = _WHITESPACE_RE.sub(" ", raw_line).strip()
            if not line:
                continue

            if _looks_like_heading(line):
                current_section = line.rstrip(":")

            for sentence in _SENTENCE_SPLIT_RE.split(line):
                sentence = sentence.strip()
                if not sentence:
                    continue
                for part in _hard_split(sentence, self.config.chunk_size):
                    units.append((part, current_section))

        return units

    def _build_chunks(
        self,
        units: list[tuple[str, str | None]],
    ) -> list[tuple[str, str | None]]:
        """Greedily group units into overlapping chunks."""
        if not units:
            return []

        size = self.config.chunk_size
        overlap = self.config.chunk_overlap
        sentences = [unit[0] for unit in units]
        sections = [unit[1] for unit in units]

        chunks: list[tuple[str, str | None]] = []
        start = 0
        total = len(sentences)

        while start < total:
            end = start
            length = 0
            while end < total:
                addition = len(sentences[end]) + (1 if end > start else 0)
                if end > start and length + addition > size:
                    break
                length += addition
                end += 1

            text = " ".join(sentences[start:end]).strip()
            if text:
                chunks.append((text, sections[start]))

            if end >= total:
                break

            # Rewind by whole sentences up to the configured overlap.
            next_start = end
            overlap_length = 0
            while (
                next_start > start + 1
                and overlap_length + len(sentences[next_start - 1]) + 1 <= overlap
            ):
                next_start -= 1
                overlap_length += len(sentences[next_start]) + 1

            start = max(next_start, start + 1)

        return chunks
