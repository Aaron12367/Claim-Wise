"""RAG (IRDAI Compliance) component for AI Claim Fighter.

This package retrieves passages from an indexed corpus of genuine IRDAI
regulatory documents and returns them with source references. It never
generates regulatory text and never turns a retrieved passage into a claim
verdict.
"""

from rag.config import ChunkingConfig, EmbeddingConfig, RagConfig
from rag.pipeline import IngestReport, RagPipeline

__version__ = "0.1.0"

__all__ = [
    "ChunkingConfig",
    "EmbeddingConfig",
    "IngestReport",
    "RagConfig",
    "RagPipeline",
]
