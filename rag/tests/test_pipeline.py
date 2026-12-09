"""End-to-end ingestion, loading, and retrieval pipeline tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rag.config import ChunkingConfig, EmbeddingConfig, RagConfig
from rag.pipeline import RagPipeline

_REAL_PDF = Path(__file__).resolve().parents[1] / "data" / "irdaihealth.pdf"


def test_ingest_builds_persistent_index(
    corpus_dir: Path,
    index_dir: Path,
    chunking_config: ChunkingConfig,
):
    config = RagConfig(
        chunking=chunking_config,
        embedding=EmbeddingConfig(max_features=5000),
        top_k=3,
        min_similarity=0.05,
        index_dir=index_dir,
    )

    report = RagPipeline.ingest(corpus_dir, index_dir, config)

    assert report.document_count == 2
    assert report.chunk_count > 0
    assert report.embedding_backend == "tfidf"
    assert (index_dir / "manifest.json").exists()
    assert (index_dir / "embedder.joblib").exists()
    assert (index_dir / "store" / "vectors.npy").exists()

    manifest = json.loads(
        (index_dir / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["artifact_version"] == 1
    assert manifest["chunk_count"] == report.chunk_count
    assert manifest["chunking"]["chunk_size"] == chunking_config.chunk_size
    assert {doc["doc_id"] for doc in manifest["documents"]} == {
        "alpha_fixture",
        "beta_fixture",
    }
    assert "not proof of fraud" in manifest["notes"]

    loaded = RagPipeline.load(index_dir)
    assert loaded.document_count == 2
    assert loaded.chunk_count == report.chunk_count
    assert loaded.retrieve("alpha zeta").retrieval_status == "completed"


def test_empty_corpus_is_rejected(tmp_path: Path):
    corpus = tmp_path / "empty"
    corpus.mkdir()

    with pytest.raises(ValueError, match="No supported documents"):
        RagPipeline.ingest(corpus, tmp_path / "index")


def test_missing_index_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Run ingestion first"):
        RagPipeline.load(tmp_path / "missing-index")


@pytest.mark.skipif(
    not _REAL_PDF.exists(),
    reason="Real IRDAI PDF is not present in rag/data",
)
def test_real_irdai_corpus_ingestion_and_retrieval(tmp_path: Path):
    index_dir = tmp_path / "irdai-index"
    config = RagConfig(
        chunking=ChunkingConfig(
            chunk_size=1200,
            chunk_overlap=200,
            min_chunk_chars=80,
        ),
        embedding=EmbeddingConfig(max_features=20000),
        top_k=5,
        min_similarity=0.03,
        index_dir=index_dir,
    )

    report = RagPipeline.ingest(_REAL_PDF.parent, index_dir, config)

    assert report.document_count == 1
    assert report.chunk_count > 10
    assert report.documents[0].reference == "IRDAI/HLT/CIR/PRO/84/5/2024"

    manifest = json.loads(
        (index_dir / "manifest.json").read_text(encoding="utf-8")
    )
    document = manifest["documents"][0]
    assert document["title"] == "Master Circular on Health Insurance Business"
    assert document["reference"] == "IRDAI/HLT/CIR/PRO/84/5/2024"
    assert document["page_count"] == 30

    pipeline = RagPipeline.load(index_dir)
    response = pipeline.assess(
        {"compliance_query": "cashless claim settlement and authorisation"}
    )
    payload = response.to_contract_dict()

    assert payload["retrieval_status"] == "completed"
    assert payload["retrieved_chunks"]
    assert payload["compliance_assessment"]["status"] == "REQUIRES_REVIEW"
    for chunk in payload["retrieved_chunks"]:
        assert chunk["source"].startswith(
            "Master Circular on Health Insurance Business"
        )
        assert chunk["page_or_section"].startswith("p. ")
