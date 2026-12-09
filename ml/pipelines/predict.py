"""Prediction CLI for trained ML artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ml.inference import ClaimAssessmentPipeline


def _load_claim_payload(
    claim_json: str | None,
    input_file: str | None,
) -> Any:
    if claim_json and input_file:
        raise ValueError("Provide only one of --claim-json or --input-file")

    if claim_json:
        return json.loads(claim_json)

    if input_file:
        return json.loads(Path(input_file).read_text(encoding="utf-8"))

    raw = sys.stdin.read().strip()
    if not raw:
        raise ValueError("No claim JSON supplied via --claim-json, --input-file, or stdin")
    return json.loads(raw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the trained Naive Bayes and structured models on one claim "
            "or a JSON list of claims."
        )
    )
    parser.add_argument(
        "--model-dir",
        default="ml/artifacts",
        help="Directory containing naive_bayes.joblib and structured_model.joblib",
    )
    parser.add_argument(
        "--claim-json",
        help="Claim object as a JSON string",
    )
    parser.add_argument(
        "--input-file",
        help="Path to a JSON file containing one claim object or a list of claims",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        pipeline = ClaimAssessmentPipeline.load(args.model_dir)
        payload = _load_claim_payload(args.claim_json, args.input_file)

        if isinstance(payload, list):
            output = [item.to_dict() for item in pipeline.assess_many(payload)]
        elif isinstance(payload, dict):
            output = pipeline.assess(payload).to_dict()
        else:
            raise ValueError("Claim payload must be a JSON object or list of objects")
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"Prediction failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
