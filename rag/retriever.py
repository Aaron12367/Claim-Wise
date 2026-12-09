"""Semantic/lexical retrieval over the indexed regulatory corpus."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from rag.contracts import RetrievalResult, RetrievedChunk
from rag.embeddings import Embedder
from rag.vector_store import NumpyVectorStore, SearchHit

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_DEDUPE_JACCARD = 0.85


@dataclass(frozen=True)
class _Candidate:
    chunk: RetrievedChunk
    tokens: frozenset[str]


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_TOKEN_RE.findall(text.lower()))


def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    return len(left & right) / len(union)


class RegulatoryRetriever:
    """Embed a query and return the most relevant indexed chunks."""

    def __init__(self, embedder: Embedder, store: NumpyVectorStore) -> None:
        self.embedder = embedder
        self.store = store
        if len(store) and embedder.dimension != store.dimension:
            raise ValueError(
                "Embedding dimension does not match the vector store "
                f"({embedder.dimension} != {store.dimension})"
            )

    def search(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.08,
    ) -> RetrievalResult:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Retrieval query must be a non-empty string")
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if min_similarity < 0.0:
            raise ValueError("min_similarity cannot be negative")

        normalized_query = " ".join(query.split())
        if len(self.store) == 0:
            return RetrievalResult(
                query=normalized_query,
                min_similarity=min_similarity,
            )

        query_vector = self.embedder.transform([normalized_query])[0]
        hits = self.store.search(
            query_vector,
            top_k=max(top_k * 3, top_k),
            min_score=min_similarity,
        )

        selected: list[_Candidate] = []
        for hit in hits:
            chunk = self._to_chunk(hit)
            tokens = _tokens(chunk.text)
            if any(
                _jaccard(tokens, existing.tokens) >= _DEDUPE_JACCARD
                for existing in selected
            ):
                continue
            selected.append(_Candidate(chunk=chunk, tokens=tokens))
            if len(selected) >= top_k:
                break

        chunks = tuple(candidate.chunk for candidate in selected)
        best_score = chunks[0].score if chunks else None
        return RetrievalResult(
            query=normalized_query,
            chunks=chunks,
            best_score=best_score,
            min_similarity=min_similarity,
        )

    @staticmethod
    def _to_chunk(hit: SearchHit) -> RetrievedChunk:
        record: dict[str, Any] = hit.record
        text = str(record.get("text", "")).strip()
        page = record.get("page_number")
        page_or_section = record.get("page_or_section")
        if page_or_section is None:
            page_or_section = f"p. {page}" if page is not None else None

        return RetrievedChunk(
            text=text,
            source=str(record.get("source", "")),
            page_or_section=page_or_section,
            document_title=str(record.get("document_title", "")),
            doc_id=str(record.get("doc_id", "")),
            page_number=int(page) if page is not None else None,
            section=(
                str(record["section"])
                if record.get("section") is not None
                else None
            ),
            score=float(hit.score),
            chunk_id=str(record.get("chunk_id", hit.chunk_id)),
        )
