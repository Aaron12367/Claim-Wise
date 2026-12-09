"""Embedding and vector-store tests."""

from __future__ import annotations

import numpy as np
import pytest

from rag.config import EmbeddingConfig
from rag.embeddings import TfidfEmbedder, create_embedder, load_embedder
from rag.vector_store import NumpyVectorStore

_TEXTS = (
    "alpha zeta checkpoint blue workflow alpha",
    "beta omega marker green workflow beta",
    "alpha zeta checkpoint alpha zeta repeated",
)


def _fitted_embedder() -> TfidfEmbedder:
    return TfidfEmbedder(EmbeddingConfig(max_features=2000)).fit(_TEXTS)


def test_tfidf_vectors_are_dense_and_l2_normalised():
    embedder = _fitted_embedder()
    vectors = embedder.transform(_TEXTS)

    assert vectors.shape == (3, embedder.dimension)
    assert embedder.dimension > 0
    norms = np.linalg.norm(vectors, axis=1)
    np.testing.assert_allclose(norms, 1.0, atol=1e-6)


def test_tfidf_save_and_load_round_trip(tmp_path):
    embedder = _fitted_embedder()
    path = embedder.save(tmp_path / "embedder.joblib")

    loaded = load_embedder(path)

    assert isinstance(loaded, TfidfEmbedder)
    assert loaded.dimension == embedder.dimension
    np.testing.assert_allclose(
        loaded.transform(["alpha zeta"]),
        embedder.transform(["alpha zeta"]),
        atol=1e-6,
    )


def test_unknown_words_produce_zero_vector():
    embedder = _fitted_embedder()

    vector = embedder.transform(["volcano submarine glacier"])[0]

    assert not np.any(vector)


def test_vector_store_ranks_matching_chunk_first():
    embedder = _fitted_embedder()
    vectors = embedder.transform(_TEXTS)
    store = NumpyVectorStore()
    store.add(
        [f"chunk-{index}" for index in range(len(_TEXTS))],
        vectors,
        [{"chunk_id": f"chunk-{index}"} for index in range(len(_TEXTS))],
    )

    hits = store.search(embedder.transform(["alpha zeta"])[0], top_k=2)

    assert hits
    assert hits[0].chunk_id == "chunk-2"
    assert 0.0 <= hits[0].score <= 1.0


def test_vector_store_returns_empty_for_zero_query():
    embedder = _fitted_embedder()
    store = NumpyVectorStore()
    store.add(
        ["chunk-0", "chunk-1", "chunk-2"],
        embedder.transform(_TEXTS),
        [{"chunk_id": f"chunk-{index}"} for index in range(3)],
    )

    assert store.search(embedder.transform(["unknownword"])[0]) == []


def test_vector_store_save_and_load_round_trip(tmp_path):
    embedder = _fitted_embedder()
    store = NumpyVectorStore()
    store.add(
        ["chunk-0", "chunk-1", "chunk-2"],
        embedder.transform(_TEXTS),
        [{"chunk_id": f"chunk-{index}"} for index in range(3)],
    )

    directory = store.save(tmp_path / "store")
    loaded = NumpyVectorStore.load(directory)

    assert len(loaded) == len(store)
    query = embedder.transform(["beta omega"])[0]
    assert [hit.chunk_id for hit in loaded.search(query)] == [
        hit.chunk_id for hit in store.search(query)
    ]


def test_dimension_mismatch_is_rejected():
    store = NumpyVectorStore()
    store.add(["chunk-0"], np.ones((1, 3), dtype=np.float32), [{"x": 1}])

    with pytest.raises(ValueError, match="dimension mismatch"):
        store.add(["chunk-1"], np.ones((1, 4), dtype=np.float32), [{"x": 2}])

    with pytest.raises(ValueError, match="dimension mismatch"):
        store.search(np.ones(4, dtype=np.float32))


def test_duplicate_chunk_ids_are_rejected():
    store = NumpyVectorStore()
    store.add(["chunk-0"], np.ones((1, 3), dtype=np.float32), [{"x": 1}])

    with pytest.raises(ValueError, match="already exist"):
        store.add(["chunk-0"], np.ones((1, 3), dtype=np.float32), [{"x": 2}])


def test_invalid_embedding_backend_is_rejected():
    with pytest.raises(ValueError, match="backend"):
        EmbeddingConfig(backend="made-up")  # type: ignore[arg-type]


def test_sentence_transformer_backend_can_be_constructed_without_download():
    embedder = create_embedder(
        EmbeddingConfig(backend="sentence-transformer")
    )

    assert embedder.backend == "sentence-transformer"
