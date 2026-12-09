"""Chunking tests: page preservation, overlap, sections, and ids."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from rag.chunking import TextChunker
from rag.config import ChunkingConfig
from rag.documents import Document, PageText, clean_page_text
from rag.sources import metadata_for_file

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _document(pages: list[str], filename: str = "fixture.txt") -> Document:
    return Document(
        metadata=metadata_for_file(filename),
        pages=tuple(
            PageText(page_number=index, text=clean_page_text(text))
            for index, text in enumerate(pages, start=1)
        ),
    )


def test_chunks_never_cross_page_boundaries():
    alpha_page = " ".join(
        f"Alpha sentence number {index} describes a blue shape." for index in range(12)
    )
    beta_page = " ".join(
        f"Beta sentence number {index} describes an omega shape." for index in range(12)
    )
    document = _document([alpha_page, beta_page])
    chunks = TextChunker(
        ChunkingConfig(chunk_size=200, chunk_overlap=40, min_chunk_chars=20)
    ).chunk_document(document)

    assert {chunk.page_number for chunk in chunks} == {1, 2}
    for chunk in chunks:
        if chunk.page_number == 1:
            assert "Beta" not in chunk.text
        else:
            assert "Alpha" not in chunk.text


def test_overlap_repeats_trailing_sentences():
    page = " ".join(
        f"Sentence {index} contains neutral filler words about shape {index}."
        for index in range(20)
    )
    document = _document([page])
    chunks = TextChunker(
        ChunkingConfig(chunk_size=260, chunk_overlap=120, min_chunk_chars=20)
    ).chunk_document(document)

    assert len(chunks) > 2
    sentence_sets = [
        set(part.strip() for part in _SENTENCE_RE.split(chunk.text) if part.strip())
        for chunk in chunks
    ]
    assert any(
        sentence_sets[index] & sentence_sets[index + 1]
        for index in range(len(sentence_sets) - 1)
    )


def test_overlong_sentence_is_split_without_losing_words():
    sentence = " ".join(f"word{index}" for index in range(200))
    document = _document([sentence])
    chunks = TextChunker(
        ChunkingConfig(chunk_size=250, chunk_overlap=0, min_chunk_chars=20)
    ).chunk_document(document)

    assert len(chunks) > 1
    rebuilt = " ".join(chunk.text for chunk in chunks)
    assert rebuilt.split() == sentence.split()


def test_section_headings_are_detected_and_carried_forward():
    page_one = (
        "Chapter I: Alpha Procedure\n"
        "Alpha first sentence is here. Alpha second sentence is here. "
        "Alpha third sentence is here."
    )
    page_two = (
        "Chapter II: Alpha Follow Up\n"
        "Follow up alpha sentence one. Follow up alpha sentence two."
    )
    chunks = TextChunker(
        ChunkingConfig(chunk_size=200, chunk_overlap=0, min_chunk_chars=10)
    ).chunk_document(_document([page_one, page_two]))

    sections = {chunk.section for chunk in chunks}
    assert "Chapter I: Alpha Procedure" in sections
    assert "Chapter II: Alpha Follow Up" in sections


def test_tiny_page_is_skipped_by_minimum_length():
    document = _document(["tiny page"])
    chunks = TextChunker(
        ChunkingConfig(chunk_size=400, chunk_overlap=0, min_chunk_chars=80)
    ).chunk_document(document)

    assert chunks == []


def test_chunk_ids_are_stable_and_unique():
    page = " ".join(
        f"Stable sentence {index} contains enough words to form a chunk."
        for index in range(12)
    )
    document = _document([page])
    chunker = TextChunker(
        ChunkingConfig(chunk_size=200, chunk_overlap=40, min_chunk_chars=20)
    )

    first = chunker.chunk_document(document)
    second = chunker.chunk_document(document)

    assert [chunk.chunk_id for chunk in first] == [
        chunk.chunk_id for chunk in second
    ]
    assert len({chunk.chunk_id for chunk in first}) == len(first)


@pytest.mark.parametrize(
    ("size", "overlap"),
    [(100, 10), (400, 400), (400, 500)],
)
def test_invalid_chunk_config_is_rejected(size: int, overlap: int):
    with pytest.raises(ValueError):
        ChunkingConfig(chunk_size=size, chunk_overlap=overlap)
