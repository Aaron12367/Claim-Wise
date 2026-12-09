"""Document discovery and loading tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag.documents import (
    TextDocumentLoader,
    clean_page_text,
    discover_corpus_files,
    load_corpus,
    load_document,
)
from rag.sources import KNOWN_SOURCES, metadata_for_file

_REAL_PDF = Path(__file__).resolve().parents[1] / "data" / "irdaihealth.pdf"


def test_known_irdai_metadata_is_preserved():
    metadata = metadata_for_file("irdaihealth.pdf")

    assert metadata is KNOWN_SOURCES["irdaihealth.pdf"]
    assert metadata.title == "Master Circular on Health Insurance Business"
    assert metadata.reference == "IRDAI/HLT/CIR/PRO/84/5/2024"
    assert metadata.publisher.startswith("Insurance Regulatory")
    assert metadata.effective_date == "2024-05-29"
    assert "irdai.gov.in" in (metadata.source_url or "")
    assert metadata.source_label.startswith("Master Circular")


def test_unknown_file_gets_neutral_metadata():
    metadata = metadata_for_file("some_local_notes.txt")

    assert metadata.title == "Some Local Notes"
    assert metadata.reference is None
    assert metadata.source_url is None
    assert metadata.publisher == "Unspecified"


def test_clean_page_text_removes_footer_and_control_characters():
    raw = "Chapter I: Test\x00\nLine one   with   spaces\nपृष्ठ / Page 2 / 30\n\n"

    cleaned = clean_page_text(raw)

    assert "Page 2 / 30" not in cleaned
    assert "\x00" not in cleaned
    assert "Line one with spaces" in cleaned


def test_text_loader_splits_form_feed_pages(tmp_path: Path):
    path = tmp_path / "multi_page.txt"
    path.write_text("First page text.\fSecond page text.", encoding="utf-8")

    document = TextDocumentLoader().load(path)

    assert document.page_count == 2
    assert document.pages[0].page_number == 1
    assert document.pages[1].page_number == 2
    assert "Second page" in document.pages[1].text
    assert document.metadata.title == "Multi Page"


def test_discover_corpus_returns_supported_files_in_order(corpus_dir: Path):
    files = discover_corpus_files(corpus_dir)

    assert [path.name for path in files] == [
        "alpha_fixture.txt",
        "beta_fixture.txt",
    ]


def test_load_corpus_loads_all_documents(corpus_dir: Path):
    documents = load_corpus(corpus_dir)

    assert len(documents) == 2
    assert {document.metadata.doc_id for document in documents} == {
        "alpha_fixture",
        "beta_fixture",
    }


def test_missing_corpus_directory_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Corpus directory not found"):
        discover_corpus_files(tmp_path / "missing")


def test_empty_corpus_directory_raises(tmp_path: Path):
    empty = tmp_path / "empty"
    empty.mkdir()

    with pytest.raises(ValueError, match="No supported documents"):
        discover_corpus_files(empty)


def test_unsupported_suffix_is_rejected(tmp_path: Path):
    path = tmp_path / "notes.docx"
    path.write_bytes(b"not a supported document")

    with pytest.raises(ValueError, match="Unsupported document type"):
        load_document(path)


@pytest.mark.skipif(
    not _REAL_PDF.exists(),
    reason="Real IRDAI PDF is not present in rag/data",
)
def test_genuine_irdai_pdf_loads_with_source_metadata():
    document = load_document(_REAL_PDF)

    assert document.page_count == 30
    assert document.metadata.reference == "IRDAI/HLT/CIR/PRO/84/5/2024"
    assert document.metadata.document_type == "master_circular"
    assert "Master Circular on Health Insurance Business" in (
        document.pages[0].text
    )
    assert any("IRDAI" in page.text for page in document.pages)
