"""Retrieval tests with synthetic fixtures."""

from __future__ import annotations

import numpy as np
import pytest

from rag.config import EmbeddingConfig
from rag.documents import load_document
from rag.embeddings import TfidfEmbedder
from rag.retriever import RegulatoryRetriever
from rag.vector_store import NumpyVectorStore


def test_retrieval_returns_relevant_chunks_with_source_references(pipeline):
    result = pipeline.retrieve("alpha zeta", top_k=3)

    assert result.retrieval_status == "completed"
    assert result.has_evidence
    assert result.chunks

    top = result.chunks[0]
    assert top.doc_id == "alpha_fixture"
    assert "alpha" in top.text.lower()
    assert top.source == "Alpha Fixture"
    assert top.page_or_section is not None
    assert top.page_number in {1, 2}
    assert top.chunk_id
    assert 0.0 <= top.score <= 1.0
    assert result.best_score == top.score


def test_retrieval_filters_unrelated_queries(pipeline):
    result = pipeline.retrieve("volcano submarine glacier")

    assert result.retrieval_status == "no_relevant_information"
    assert not result.has_evidence
    assert result.chunks == ()
    assert result.best_score is None


def test_retrieval_respects_high_similarity_threshold(pipeline):
    result = pipeline.retrieve("alpha zeta", min_similarity=0.99)

    assert result.retrieval_status == "no_relevant_information"
    assert result.chunks == ()


def test_empty_query_is_rejected(pipeline):
    with pytest.raises(ValueError, match="non-empty"):
        pipeline.retrieve("   ")


def test_retrieved_text_is_verbatim_from_the_cited_page(pipeline, corpus_dir):
    document = load_document(corpus_dir / "alpha_fixture.txt")
    page_text = {
        page.page_number: " ".join(page.text.split())
        for page in document.pages
    }

    result = pipeline.retrieve("alpha zeta", top_k=3)

    assert result.chunks
    for chunk in result.chunks:
        assert chunk.page_number in page_text
        assert " ".join(chunk.text.split()) in page_text[chunk.page_number]


def test_empty_store_returns_no_evidence():
    embedder = TfidfEmbedder(EmbeddingConfig()).fit(
        ["alpha zeta text", "beta omega text"]
    )
    retriever = RegulatoryRetriever(embedder, NumpyVectorStore())

    result = retriever.search("alpha zeta")

    assert result.retrieval_status == "no_relevant_information"
    assert result.chunks == ()


def test_mismatched_embedding_and_store_dimensions_are_rejected():
    embedder = TfidfEmbedder(EmbeddingConfig()).fit(
        ["alpha zeta text", "beta omega text"]
    )
    store = NumpyVectorStore()
    store.add(["chunk-0"], np.ones((1, 7), dtype=np.float32), [{"text": "x"}])

    with pytest.raises(ValueError, match="dimension"):
        RegulatoryRetriever(embedder, store)
