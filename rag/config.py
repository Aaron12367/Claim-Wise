"""Configuration for corpus ingestion and retrieval.

The project contracts mark the embedding model, vector database, and chunking
settings as Pending. This module records the implementation defaults chosen in
Phase 3; every value can be overridden without changing the contracts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

EmbeddingBackend = Literal["tfidf", "sentence-transformer"]


@dataclass(frozen=True)
class ChunkingConfig:
    """Character-based, sentence-aware chunking settings.

    ``chunk_size`` and ``chunk_overlap`` are measured in characters because the
    corpus mixes English and Devanagari OCR text, where token counts vary.
    """

    chunk_size: int = 1200
    chunk_overlap: int = 200
    # Pages whose total usable text is below this threshold are skipped
    # entirely (for example a title page or a repeated footer). Short trailing
    # fragments on otherwise usable pages are kept to avoid losing text.
    min_chunk_chars: int = 80

    def __post_init__(self) -> None:
        if self.chunk_size < 200:
            raise ValueError("chunk_size must be at least 200 characters")
        if self.chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        if self.min_chunk_chars < 0:
            raise ValueError("min_chunk_chars cannot be negative")

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "min_chunk_chars": self.min_chunk_chars,
        }


@dataclass(frozen=True)
class EmbeddingConfig:
    """Embedding backend settings.

    ``tfidf`` is the offline default: it needs no model download and is
    reproducible. ``sentence-transformer`` is an optional dense backend that
    requires the ``sentence-transformers`` package and a downloaded model.
    """

    backend: EmbeddingBackend = "tfidf"
    ngram_range: tuple[int, int] = (1, 2)
    max_features: int | None = 20000
    min_df: int = 1
    sentence_transformer_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    def __post_init__(self) -> None:
        if self.backend not in {"tfidf", "sentence-transformer"}:
            raise ValueError(
                "embedding backend must be 'tfidf' or 'sentence-transformer'"
            )
        if len(self.ngram_range) != 2 or self.ngram_range[0] < 1:
            raise ValueError("ngram_range must be a pair of positive integers")
        if self.ngram_range[0] > self.ngram_range[1]:
            raise ValueError("ngram_range minimum cannot exceed maximum")
        if self.max_features is not None and self.max_features <= 0:
            raise ValueError("max_features must be positive or None")
        if self.min_df < 1:
            raise ValueError("min_df must be at least 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "ngram_range": list(self.ngram_range),
            "max_features": self.max_features,
            "min_df": self.min_df,
            "sentence_transformer_model": self.sentence_transformer_model,
        }


@dataclass(frozen=True)
class RagConfig:
    """Top-level RAG configuration."""

    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    top_k: int = 5
    min_similarity: float = 0.08
    index_dir: Path = field(default_factory=lambda: Path("rag/index"))

    def __post_init__(self) -> None:
        if self.top_k < 1:
            raise ValueError("top_k must be at least 1")
        if not 0.0 <= self.min_similarity <= 1.0:
            raise ValueError("min_similarity must be between 0 and 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunking": self.chunking.to_dict(),
            "embedding": self.embedding.to_dict(),
            "top_k": self.top_k,
            "min_similarity": self.min_similarity,
            "index_dir": str(self.index_dir),
        }
