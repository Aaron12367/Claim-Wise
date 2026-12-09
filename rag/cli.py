"""Command-line interface for the IRDAI RAG component.

Examples:
    python -m rag.cli ingest --corpus rag/data --index-dir rag/index
    python -m rag.cli query --index-dir rag/index --query "cashless claim settlement"
    python -m rag.cli assess --index-dir rag/index --request-file request.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from rag.config import ChunkingConfig, EmbeddingConfig, RagConfig
from rag.pipeline import RagPipeline


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build and query an index of genuine IRDAI regulatory documents. "
            "Retrieved passages are evidence, not a claim verdict."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Build an index from a corpus")
    ingest.add_argument(
        "--corpus",
        default="rag/data",
        help="Directory containing PDF/TXT/MD documents (default: rag/data)",
    )
    ingest.add_argument(
        "--index-dir",
        default="rag/index",
        help="Directory for the built index (default: rag/index)",
    )
    ingest.add_argument("--chunk-size", type=int, default=1200)
    ingest.add_argument("--chunk-overlap", type=int, default=200)
    ingest.add_argument("--min-chunk-chars", type=int, default=80)
    ingest.add_argument(
        "--embedding-backend",
        choices=["tfidf", "sentence-transformer"],
        default="tfidf",
    )
    ingest.add_argument("--top-k", type=int, default=5)
    ingest.add_argument("--min-similarity", type=float, default=0.08)

    query = subparsers.add_parser("query", help="Retrieve passages for a query")
    query.add_argument("--index-dir", default="rag/index")
    query.add_argument("--query", required=True)
    query.add_argument("--top-k", type=int, default=None)
    query.add_argument("--min-similarity", type=float, default=None)

    assess = subparsers.add_parser(
        "assess",
        help="Run the contract-shaped RAG assessment",
    )
    assess.add_argument("--index-dir", default="rag/index")
    source = assess.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--request-file",
        help="JSON file with claim_id, claim_context, and/or compliance_query",
    )
    source.add_argument(
        "--query",
        help="Compliance query as a plain string",
    )
    assess.add_argument("--top-k", type=int, default=None)
    assess.add_argument("--min-similarity", type=float, default=None)

    return parser


def _run_ingest(args: argparse.Namespace) -> int:
    config = RagConfig(
        chunking=ChunkingConfig(
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
            min_chunk_chars=args.min_chunk_chars,
        ),
        embedding=EmbeddingConfig(backend=args.embedding_backend),
        top_k=args.top_k,
        min_similarity=args.min_similarity,
    )
    report = RagPipeline.ingest(
        corpus_dir=args.corpus,
        index_dir=args.index_dir,
        config=config,
    )
    _print_json(report.to_dict())
    return 0


def _run_query(args: argparse.Namespace) -> int:
    pipeline = RagPipeline.load(args.index_dir)
    result = pipeline.retrieve(
        args.query,
        top_k=args.top_k,
        min_similarity=args.min_similarity,
    )
    _print_json(result.to_dict())
    return 0


def _run_assess(args: argparse.Namespace) -> int:
    pipeline = RagPipeline.load(args.index_dir)
    if args.request_file:
        payload = json.loads(Path(args.request_file).read_text(encoding="utf-8"))
    else:
        payload = {"compliance_query": args.query}

    response = pipeline.assess(
        payload,
        top_k=args.top_k,
        min_similarity=args.min_similarity,
    )
    _print_json(response.to_contract_dict())
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ingest":
            return _run_ingest(args)
        if args.command == "query":
            return _run_query(args)
        if args.command == "assess":
            return _run_assess(args)
        raise ValueError(f"Unknown command: {args.command}")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"RAG {args.command} failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
