"""Embedding backends.

The default backend is TF-IDF: an offline, reproducible vector representation
that requires no model download. It is lexical rather than dense-semantic, so
it is documented as such. A sentence-transformer backend is provided behind
the same interface for deployments that can install the optional package and
download a model.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from rag.config import EmbeddingConfig


@runtime_checkable
class Embedder(Protocol):
    backend: str

    def fit(self, texts: Sequence[str]) -> "Embedder": ...

    def transform(self, texts: Sequence[str]) -> np.ndarray: ...

    @property
    def dimension(self) -> int: ...

    def save(self, path: str | Path) -> Path: ...


class TfidfEmbedder:
    """TF-IDF vectors with L2 normalisation (cosine-ready)."""

    backend = "tfidf"

    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        self.config = config or EmbeddingConfig(backend="tfidf")
        if self.config.backend != "tfidf":
            raise ValueError("TfidfEmbedder requires the 'tfidf' backend")
        self._vectorizer: TfidfVectorizer | None = None
        self._dimension = 0

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def is_fitted(self) -> bool:
        return self._vectorizer is not None

    def _require_fitted(self) -> TfidfVectorizer:
        if self._vectorizer is None:
            raise RuntimeError("TfidfEmbedder must be fitted before transform()")
        return self._vectorizer

    def fit(self, texts: Sequence[str]) -> "TfidfEmbedder":
        values = [str(text) for text in texts]
        if not values:
            raise ValueError("Cannot fit embeddings on an empty corpus")
        if not any(value.strip() for value in values):
            raise ValueError("Cannot fit embeddings on only empty text")

        vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            ngram_range=self.config.ngram_range,
            max_features=self.config.max_features,
            min_df=self.config.min_df,
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w\w+\b",
        )
        try:
            vectorizer.fit(values)
        except ValueError as exc:
            raise ValueError(
                "Could not build a TF-IDF vocabulary from the supplied corpus"
            ) from exc

        self._vectorizer = vectorizer
        self._dimension = len(vectorizer.vocabulary_)
        return self

    def transform(self, texts: Sequence[str]) -> np.ndarray:
        vectorizer = self._require_fitted()
        values = ["" if text is None else str(text) for text in texts]
        matrix = normalize(vectorizer.transform(values), copy=False)
        return np.asarray(matrix.toarray(), dtype=np.float32)

    def save(self, path: str | Path) -> Path:
        self._require_fitted()
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "backend": self.backend,
                "config": self.config.to_dict(),
                "dimension": self._dimension,
                "vectorizer": self._vectorizer,
            },
            output_path,
        )
        return output_path

    @classmethod
    def _from_bundle(cls, bundle: dict[str, Any]) -> "TfidfEmbedder":
        config = _config_from_dict(bundle.get("config", {}))
        embedder = cls(config)
        embedder._vectorizer = bundle["vectorizer"]
        embedder._dimension = int(bundle.get("dimension", 0))
        return embedder


class SentenceTransformerEmbedder:
    """Optional dense-semantic backend.

    Requires ``sentence-transformers`` to be installed and the configured
    model to be downloadable. Save/load stores the model name, not the model
    weights.
    """

    backend = "sentence-transformer"

    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        self.config = config or EmbeddingConfig(backend="sentence-transformer")
        if self.config.backend != "sentence-transformer":
            raise ValueError(
                "SentenceTransformerEmbedder requires the "
                "'sentence-transformer' backend"
            )
        self._model: Any = None
        self._dimension = 0

    @property
    def dimension(self) -> int:
        return self._dimension

    def _ensure_model(self) -> Any:
        if self._model is not None:
            return self._model

        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "The 'sentence-transformers' backend was selected but the "
                "package is not installed. Install it or use the default "
                "'tfidf' backend."
            ) from exc

        self._model = SentenceTransformer(self.config.sentence_transformer_model)
        return self._model

    def fit(self, texts: Sequence[str]) -> "SentenceTransformerEmbedder":
        if not any(str(text).strip() for text in texts):
            raise ValueError("Cannot fit embeddings on only empty text")
        self._ensure_model()
        return self

    def transform(self, texts: Sequence[str]) -> np.ndarray:
        model = self._ensure_model()
        values = ["" if text is None else str(text) for text in texts]
        vectors = model.encode(
            values,
            normalize_embeddings=True,
            convert_to_numpy=True,
            batch_size=32,
            show_progress_bar=False,
        )
        array = np.asarray(vectors, dtype=np.float32)
        self._dimension = int(array.shape[1])
        return array

    def save(self, path: str | Path) -> Path:
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "backend": self.backend,
                "config": self.config.to_dict(),
                "dimension": self._dimension,
            },
            output_path,
        )
        return output_path

    @classmethod
    def _from_bundle(cls, bundle: dict[str, Any]) -> "SentenceTransformerEmbedder":
        embedder = cls(_config_from_dict(bundle.get("config", {})))
        embedder._dimension = int(bundle.get("dimension", 0))
        return embedder


def _config_from_dict(values: dict[str, Any]) -> EmbeddingConfig:
    return EmbeddingConfig(
        backend=values.get("backend", "tfidf"),
        ngram_range=tuple(values.get("ngram_range", (1, 2))),
        max_features=values.get("max_features", 20000),
        min_df=int(values.get("min_df", 1)),
        sentence_transformer_model=values.get(
            "sentence_transformer_model",
            "sentence-transformers/all-MiniLM-L6-v2",
        ),
    )


def create_embedder(config: EmbeddingConfig | None = None) -> Embedder:
    """Build the configured embedding backend."""
    resolved = config or EmbeddingConfig()
    if resolved.backend == "tfidf":
        return TfidfEmbedder(resolved)
    if resolved.backend == "sentence-transformer":
        return SentenceTransformerEmbedder(resolved)
    raise ValueError(f"Unsupported embedding backend: {resolved.backend}")


def load_embedder(path: str | Path) -> Embedder:
    """Load a saved embedding backend."""
    input_path = Path(path)
    if not input_path.exists():
        raise FileNotFoundError(f"Embedding artifact not found: {input_path}")

    bundle = joblib.load(input_path)
    backend = bundle.get("backend")
    if backend == "tfidf":
        return TfidfEmbedder._from_bundle(bundle)
    if backend == "sentence-transformer":
        return SentenceTransformerEmbedder._from_bundle(bundle)
    raise ValueError(f"Unsupported embedding artifact backend: {backend}")
