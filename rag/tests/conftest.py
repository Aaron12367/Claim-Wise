"""Shared RAG test fixtures.

The corpus files created here are synthetic test fixtures. They are clearly
labelled as non-regulatory and must never be presented as IRDAI material.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rag.config import ChunkingConfig, EmbeddingConfig, RagConfig
from rag.pipeline import RagPipeline

ALPHA_TEXT = """SYNTHETIC TEST FIXTURE - NOT A REGULATION AND NOT LEGAL ADVICE.

Chapter I: Alpha Procedure

The alpha procedure is a fictional topic used only by the automated test
suite. It describes a zeta checkpoint for the imaginary blue workflow. The
procedure contains several sentences so that the chunker can create more than
one chunk. Each sentence adds neutral filler words about colours, shapes, and
numbers. The blue workflow records a zeta value of forty two during the test.
This paragraph is intentionally long enough to require chunking with a small
test configuration. The alpha test continues with additional harmless
sentences about circles and squares. A final alpha sentence marks the end of
the fictional topic.

Chapter II: Alpha Follow Up

This follow up section repeats the word alpha for retrieval tests. It also
mentions the zeta checkpoint once more. No regulatory meaning is intended or
implied by these sentences. They exist only to verify chunking, indexing,
retrieval, and citation behaviour.
"""

BETA_TEXT = """SYNTHETIC TEST FIXTURE - NOT A REGULATION AND NOT LEGAL ADVICE.

Chapter I: Beta Procedure

The beta procedure is a different fictional test topic. It focuses on the
omega marker and the green workflow. These sentences are unrelated to the
alpha material and should rank lower for alpha queries. The beta record stores
an omega value of seventeen. Additional filler text mentions triangles,
rectangles, and the number nine. This fixture exists only for automated tests
of ingestion and retrieval.

Chapter II: Beta Notes

The beta notes mention omega again. They contain no regulatory content and
must never be presented as a real requirement. The green workflow ends with
another harmless sentence about a rectangle.
"""


@pytest.fixture()
def chunking_config() -> ChunkingConfig:
    return ChunkingConfig(
        chunk_size=300,
        chunk_overlap=150,
        min_chunk_chars=20,
    )


@pytest.fixture()
def corpus_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "corpus"
    directory.mkdir()
    (directory / "alpha_fixture.txt").write_text(ALPHA_TEXT, encoding="utf-8")
    (directory / "beta_fixture.txt").write_text(BETA_TEXT, encoding="utf-8")
    return directory


@pytest.fixture()
def index_dir(tmp_path: Path) -> Path:
    return tmp_path / "index"


@pytest.fixture()
def pipeline(
    corpus_dir: Path,
    index_dir: Path,
    chunking_config: ChunkingConfig,
) -> RagPipeline:
    config = RagConfig(
        chunking=chunking_config,
        embedding=EmbeddingConfig(backend="tfidf", max_features=5000),
        top_k=3,
        min_similarity=0.05,
    )
    RagPipeline.ingest(corpus_dir=corpus_dir, index_dir=index_dir, config=config)
    return RagPipeline.load(index_dir)
