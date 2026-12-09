"""A small persistent vector store backed by NumPy.

The regulatory corpus is small (tens to hundreds of chunks), so an in-process
cosine-similarity store is sufficient and has no external service dependency.
The class exposes a minimal add/search/save/load surface so a FAISS, Chroma, or
pgvector implementation can replace it behind the same calls.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

_ARTIFACT_VERSION = 1
_VECTORS_FILE = "vectors.npy"
_RECORDS_FILE = "records.json"
_META_FILE = "meta.json"


@dataclass(frozen=True)
class SearchHit:
    """One similarity-search result."""

    chunk_id: str
    score: float
    record: dict[str, Any]


class NumpyVectorStore:
    """Normalised cosine-similarity store with JSON metadata."""

    def __init__(self) -> None:
        self._vectors = np.zeros((0, 0), dtype=np.float32)
        self._ids: list[str] = []
        self._records: list[dict[str, Any]] = []

    def __len__(self) -> int:
        return len(self._ids)

    @property
    def dimension(self) -> int:
        return int(self._vectors.shape[1]) if len(self._ids) else 0

    def add(
        self,
        ids: list[str],
        vectors: np.ndarray,
        records: list[dict[str, Any]],
    ) -> None:
        """Append vectors and their metadata."""
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2:
            raise ValueError("vectors must be a 2-D array")
        if len(ids) != matrix.shape[0] or len(records) != matrix.shape[0]:
            raise ValueError("ids, vectors, and records must have equal length")
        if len(ids) == 0:
            return
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate chunk ids cannot be added")
        if set(ids) & set(self._ids):
            raise ValueError("Chunk ids already exist in the store")

        if self._ids and matrix.shape[1] != self.dimension:
            raise ValueError(
                f"Vector dimension mismatch: store has {self.dimension}, "
                f"new vectors have {matrix.shape[1]}"
            )

        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        matrix = matrix / norms

        if self._ids:
            self._vectors = np.vstack([self._vectors, matrix])
        else:
            self._vectors = matrix
        self._ids.extend(str(item) for item in ids)
        self._records.extend(records)

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> list[SearchHit]:
        """Return the highest-scoring chunks at or above ``min_score``."""
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if not self._ids:
            return []

        query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
        if query.shape[0] != self.dimension:
            raise ValueError(
                f"Query dimension mismatch: expected {self.dimension}, "
                f"got {query.shape[0]}"
            )

        norm = float(np.linalg.norm(query))
        if norm == 0.0:
            return []
        query = query / norm

        scores = self._vectors @ query
        order = np.argsort(-scores, kind="stable")[:top_k]

        hits: list[SearchHit] = []
        for index in order:
            score = float(scores[index])
            if score < min_score:
                continue
            hits.append(
                SearchHit(
                    chunk_id=self._ids[index],
                    score=score,
                    record=self._records[index],
                )
            )
        return hits

    def save(self, directory: str | Path) -> Path:
        """Persist vectors and metadata to a directory."""
        output_dir = Path(directory)
        output_dir.mkdir(parents=True, exist_ok=True)

        np.save(output_dir / _VECTORS_FILE, self._vectors, allow_pickle=False)
        (output_dir / _RECORDS_FILE).write_text(
            json.dumps(
                {"ids": self._ids, "records": self._records},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        (output_dir / _META_FILE).write_text(
            json.dumps(
                {
                    "artifact_version": _ARTIFACT_VERSION,
                    "count": len(self._ids),
                    "dimension": self.dimension,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return output_dir

    @classmethod
    def load(cls, directory: str | Path) -> "NumpyVectorStore":
        input_dir = Path(directory)
        vectors_path = input_dir / _VECTORS_FILE
        records_path = input_dir / _RECORDS_FILE
        meta_path = input_dir / _META_FILE

        for path in (vectors_path, records_path, meta_path):
            if not path.exists():
                raise FileNotFoundError(f"Vector store file not found: {path}")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("artifact_version") != _ARTIFACT_VERSION:
            raise ValueError("Unsupported vector store artifact version")

        payload = json.loads(records_path.read_text(encoding="utf-8"))
        ids = [str(item) for item in payload.get("ids", [])]
        records = list(payload.get("records", []))

        vectors = np.load(vectors_path, allow_pickle=False)
        if vectors.ndim != 2:
            raise ValueError("Stored vectors are not a 2-D array")
        if len(ids) != vectors.shape[0] or len(records) != vectors.shape[0]:
            raise ValueError("Stored ids, records, and vectors are inconsistent")

        store = cls()
        store._vectors = np.asarray(vectors, dtype=np.float32)
        store._ids = ids
        store._records = records
        return store
