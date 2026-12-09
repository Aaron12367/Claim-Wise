"""Evaluate saved ML artifacts on a labelled dataset."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from ml.config import DatasetConfig
from ml.inference import (
    NAIVE_BAYES_ARTIFACT,
    STRUCTURED_ARTIFACT,
    ClaimAssessmentPipeline,
)
from ml.pipelines.data import DatasetValidationError, load_dataset
from ml.preprocessing.text import TextFeatureBuilder

logger = logging.getLogger(__name__)

# Acceptance target for the Naive Bayes first-pass classifier. This is an ML
# quality gate only; it is not a claim-verdict or routing threshold.
DEFAULT_MIN_ACCURACY = 0.88


def evaluate_from_csv(
    model_dir: str | Path,
    dataset_path: str | Path,
    dataset_config: DatasetConfig | None = None,
    dataset_kind: str = "unknown",
    min_accuracy: float | None = None,
) -> dict[str, Any]:
    """Evaluate saved models on a labelled CSV dataset.

    For a trustworthy estimate, supply a held-out dataset that was not used for
    training. Metrics on the training dataset are optimistic and are not a
    measure of real-world performance.

    When ``min_accuracy`` is set, the report includes a ``quality_gate`` block
    describing whether Naive Bayes accuracy met that target. A gate on
    synthetic data only proves the pipeline runs; it says nothing about
    real-world accuracy.
    """
    if min_accuracy is not None and not 0.0 <= min_accuracy <= 1.0:
        raise ValueError("min_accuracy must be between 0 and 1, or None")

    dataset_config = dataset_config or DatasetConfig()
    pipeline = ClaimAssessmentPipeline.load(model_dir)
    frame, summary = load_dataset(dataset_path, dataset_config)

    required = (
        list(pipeline.naive_bayes.text_columns)
        + list(pipeline.structured.numeric_features)
        + list(pipeline.structured.categorical_features)
        + [
            dataset_config.label_column,
            dataset_config.risk_column,
            dataset_config.fraud_column,
        ]
    )
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise DatasetValidationError(
            "Evaluation dataset is missing column(s) required by the loaded "
            "models: " + ", ".join(missing)
        )

    text_builder = TextFeatureBuilder(pipeline.naive_bayes.text_columns)
    texts = text_builder.build_many(frame)
    naive_bayes_metrics = pipeline.naive_bayes.evaluate(
        texts,
        frame[dataset_config.label_column],
    )

    report: dict[str, Any] = {
        "dataset": {
            "path": str(Path(dataset_path)),
            "kind": dataset_kind,
            **summary.to_dict(),
        },
        "naive_bayes": naive_bayes_metrics,
        "structured": pipeline.structured.evaluate(
            frame,
            frame[dataset_config.risk_column],
            frame[dataset_config.fraud_column],
        ),
        "artifacts": {
            "naive_bayes": str(Path(model_dir) / NAIVE_BAYES_ARTIFACT),
            "structured": str(Path(model_dir) / STRUCTURED_ARTIFACT),
        },
        "notes": (
            "Metrics are only valid for the supplied dataset. Use a held-out "
            "dataset for an unbiased estimate. No verdict thresholds are defined."
        ),
    }

    if min_accuracy is not None:
        observed_accuracy = float(naive_bayes_metrics["accuracy"])
        report["quality_gate"] = {
            "metric": "naive_bayes_accuracy",
            "min_accuracy": float(min_accuracy),
            "observed_accuracy": observed_accuracy,
            "passed": observed_accuracy >= min_accuracy,
        }

    return report


def _split_csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate saved ML artifacts on a labelled CSV dataset. Prefer a "
            "held-out dataset that was not used for training."
        )
    )
    parser.add_argument("--model-dir", default="ml/artifacts")
    parser.add_argument("--dataset", required=True)
    parser.add_argument(
        "--dataset-kind",
        choices=["real", "synthetic", "unknown"],
        default="unknown",
    )
    parser.add_argument(
        "--text-columns",
        type=_split_csv,
        default=DatasetConfig.text_columns,
    )
    parser.add_argument("--label-column", default=DatasetConfig.label_column)
    parser.add_argument(
        "--numeric-features",
        type=_split_csv,
        default=DatasetConfig.numeric_features,
    )
    parser.add_argument(
        "--categorical-features",
        type=_split_csv,
        default=DatasetConfig.categorical_features,
    )
    parser.add_argument("--risk-column", default=DatasetConfig.risk_column)
    parser.add_argument("--fraud-column", default=DatasetConfig.fraud_column)
    parser.add_argument(
        "--min-accuracy",
        type=float,
        default=DEFAULT_MIN_ACCURACY,
        help=(
            "Fail with exit code 1 when Naive Bayes accuracy is below this "
            f"value. Use 0 to disable the gate (default: {DEFAULT_MIN_ACCURACY})."
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    dataset_config = DatasetConfig(
        text_columns=tuple(args.text_columns),
        label_column=args.label_column,
        numeric_features=tuple(args.numeric_features),
        categorical_features=tuple(args.categorical_features),
        risk_column=args.risk_column,
        fraud_column=args.fraud_column,
    )

    try:
        metrics = evaluate_from_csv(
            model_dir=args.model_dir,
            dataset_path=args.dataset,
            dataset_config=dataset_config,
            dataset_kind=args.dataset_kind,
            min_accuracy=None if args.min_accuracy == 0 else args.min_accuracy,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(metrics, indent=2))

    gate = metrics.get("quality_gate")
    if gate is not None and not gate["passed"]:
        print(
            "Quality gate failed: naive Bayes accuracy "
            f"{gate['observed_accuracy']:.4f} is below the required "
            f"{gate['min_accuracy']:.4f}",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
