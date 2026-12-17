"""Training pipeline for Naive Bayes and structured risk/fraud models."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn

import ml
from ml.config import DatasetConfig, TrainingConfig
from ml.models.naive_bayes import NaiveBayesModel
from ml.models.structured import StructuredScoreModel
from ml.pipelines.data import load_dataset, split_dataset
from ml.preprocessing.text import TextFeatureBuilder

logger = logging.getLogger(__name__)

NAIVE_BAYES_ARTIFACT = "naive_bayes.joblib"
STRUCTURED_ARTIFACT = "structured_model.joblib"
METRICS_ARTIFACT = "metrics.json"
DATASET_KINDS = {"real", "synthetic", "unknown"}


@dataclass(frozen=True)
class TrainingArtifacts:
    """Paths and metrics produced by a training run."""

    output_dir: Path
    naive_bayes_path: Path
    structured_model_path: Path
    metrics_path: Path
    metrics: dict[str, Any]


def _validate_dataset_kind(dataset_kind: str) -> str:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError(
            f"dataset_kind must be one of {sorted(DATASET_KINDS)}, got "
            f"{dataset_kind!r}"
        )
    return dataset_kind


def train_from_csv(
    dataset_path: str | Path,
    output_dir: str | Path,
    dataset_config: DatasetConfig | None = None,
    training_config: TrainingConfig | None = None,
    dataset_kind: str = "unknown",
    dataset_metadata: dict[str, Any] | None = None,
) -> TrainingArtifacts:
    """Train both model families from a configured CSV dataset.

    The dataset must contain the configured text, structured feature, label,
    risk target, and fraud target columns. No in-code dataset or synthetic
    default is used.
    """
    dataset_config = dataset_config or DatasetConfig()
    training_config = training_config or TrainingConfig()
    dataset_kind = _validate_dataset_kind(dataset_kind)

    frame, summary = load_dataset(dataset_path, dataset_config)
    split = split_dataset(frame, dataset_config, training_config)

    if split.train[dataset_config.label_column].nunique() < 2:
        raise ValueError(
            "Training split must contain at least two distinct initial_label "
            "classes for Naive Bayes"
        )

    text_builder = TextFeatureBuilder(dataset_config.text_columns)
    train_texts = text_builder.build_many(split.train)
    test_texts = text_builder.build_many(split.test)

    naive_bayes = NaiveBayesModel(
        alpha=training_config.naive_bayes_alpha,
        max_features=training_config.naive_bayes_max_features,
        ngram_range=training_config.ngram_range,
        min_df=training_config.min_df,
        text_columns=dataset_config.text_columns,
    ).fit(train_texts, split.train[dataset_config.label_column])

    naive_bayes_metrics = naive_bayes.evaluate(
        test_texts,
        split.test[dataset_config.label_column],
    )

    fraud_train = None if not dataset_config.fraud_column.strip() else split.train[dataset_config.fraud_column]
    fraud_test = None if not dataset_config.fraud_column.strip() else split.test[dataset_config.fraud_column]
    structured = StructuredScoreModel(
        model_type=training_config.structured_model,
        numeric_features=dataset_config.numeric_features,
        categorical_features=dataset_config.categorical_features,
        random_state=training_config.random_state,
        decision_tree_max_depth=training_config.decision_tree_max_depth,
        xgboost_n_estimators=training_config.xgboost_n_estimators,
        xgboost_max_depth=training_config.xgboost_max_depth,
        xgboost_learning_rate=training_config.xgboost_learning_rate,
        xgboost_subsample=training_config.xgboost_subsample,
        xgboost_colsample_bytree=training_config.xgboost_colsample_bytree,
    ).fit(
        split.train,
        split.train[dataset_config.risk_column],
        fraud_train,
    )

    structured_metrics = structured.evaluate(
        split.test,
        split.test[dataset_config.risk_column],
        fraud_test,
    )

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    naive_bayes_path = naive_bayes.save(output_path / NAIVE_BAYES_ARTIFACT)
    structured_path = structured.save(output_path / STRUCTURED_ARTIFACT)

    metrics: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(Path(dataset_path)),
            "kind": dataset_kind,
            **summary.to_dict(),
            **(dataset_metadata or {}),
        },
        "split": {
            **split.to_dict(),
            "test_size": training_config.test_size,
            "random_state": training_config.random_state,
        },
        "naive_bayes": {
            "artifact": naive_bayes_path.name,
            "config": {
                "alpha": training_config.naive_bayes_alpha,
                "max_features": training_config.naive_bayes_max_features,
                "ngram_range": list(training_config.ngram_range),
                "min_df": training_config.min_df,
                "text_columns": list(dataset_config.text_columns),
            },
            "metrics": naive_bayes_metrics,
        },
        "structured": {
            "artifact": structured_path.name,
            "model": training_config.structured_model,
            "config": {
                "numeric_features": list(dataset_config.numeric_features),
                "categorical_features": list(
                    dataset_config.categorical_features
                ),
                "decision_tree_max_depth": training_config.decision_tree_max_depth,
                "xgboost_n_estimators": training_config.xgboost_n_estimators,
                "xgboost_max_depth": training_config.xgboost_max_depth,
                "xgboost_learning_rate": training_config.xgboost_learning_rate,
            },
            "metrics": structured_metrics,
        },
        "library_versions": {
            "ml_package": ml.__version__,
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "notes": (
            "Metrics describe only the supplied dataset. Synthetic results are "
            "not evidence of real-world performance. No verdict or routing "
            "thresholds are defined by the ML layer."
        ),
    }

    metrics_path = output_path / METRICS_ARTIFACT
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    logger.info(
        "Trained models on %d rows (%d train / %d test); artifacts in %s",
        summary.rows,
        len(split.train),
        len(split.test),
        output_path,
    )
    return TrainingArtifacts(
        output_dir=output_path,
        naive_bayes_path=naive_bayes_path,
        structured_model_path=structured_path,
        metrics_path=metrics_path,
        metrics=metrics,
    )


def _split_csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Train the AI Claim Fighter ML models from a configured CSV "
            "dataset. No synthetic data is used unless you supply it."
        )
    )
    parser.add_argument("--dataset", required=True, help="Path to the training CSV")
    parser.add_argument(
        "--output-dir",
        default="ml/artifacts",
        help="Directory for model artifacts (default: ml/artifacts)",
    )
    parser.add_argument(
        "--dataset-kind",
        choices=sorted(DATASET_KINDS),
        default="unknown",
        help="Dataset provenance label written to metrics.json",
    )

    parser.add_argument(
        "--text-columns",
        type=_split_csv,
        default=DatasetConfig.text_columns,
        help="Comma-separated text columns for Naive Bayes",
    )
    parser.add_argument(
        "--label-column",
        default=DatasetConfig.label_column,
        help="Initial classification label column",
    )
    parser.add_argument(
        "--numeric-features",
        type=_split_csv,
        default=DatasetConfig.numeric_features,
        help="Comma-separated numeric structured feature columns",
    )
    parser.add_argument(
        "--categorical-features",
        type=_split_csv,
        default=DatasetConfig.categorical_features,
        help="Comma-separated categorical structured feature columns",
    )
    parser.add_argument(
        "--risk-column",
        default=DatasetConfig.risk_column,
        help="Risk-score target column",
    )
    parser.add_argument(
        "--fraud-column",
        default=DatasetConfig.fraud_column,
        help="Fraud-score target column",
    )

    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--nb-alpha", type=float, default=1.0)
    parser.add_argument(
        "--nb-max-features",
        type=int,
        default=5000,
        help="Maximum TF-IDF features; use 0 for no limit",
    )
    parser.add_argument("--ngram-min", type=int, default=1)
    parser.add_argument("--ngram-max", type=int, default=2)
    parser.add_argument(
        "--structured-model",
        choices=["decision_tree", "xgboost"],
        default="decision_tree",
    )
    parser.add_argument("--tree-max-depth", type=int, default=None)
    parser.add_argument("--xgb-n-estimators", type=int, default=100)
    parser.add_argument("--xgb-max-depth", type=int, default=3)
    parser.add_argument("--xgb-learning-rate", type=float, default=0.1)
    parser.add_argument("--xgb-subsample", type=float, default=0.9)
    parser.add_argument("--xgb-colsample-bytree", type=float, default=0.9)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)

    dataset_config = DatasetConfig(
        text_columns=tuple(args.text_columns),
        label_column=args.label_column,
        numeric_features=tuple(args.numeric_features),
        categorical_features=tuple(args.categorical_features),
        risk_column=args.risk_column,
        fraud_column=args.fraud_column,
    )
    training_config = TrainingConfig(
        test_size=args.test_size,
        random_state=args.random_state,
        naive_bayes_alpha=args.nb_alpha,
        naive_bayes_max_features=(
            None if args.nb_max_features == 0 else args.nb_max_features
        ),
        ngram_range=(args.ngram_min, args.ngram_max),
        structured_model=args.structured_model,
        decision_tree_max_depth=args.tree_max_depth,
        xgboost_n_estimators=args.xgb_n_estimators,
        xgboost_max_depth=args.xgb_max_depth,
        xgboost_learning_rate=args.xgb_learning_rate,
        xgboost_subsample=args.xgb_subsample,
        xgboost_colsample_bytree=args.xgb_colsample_bytree,
    )

    try:
        artifacts = train_from_csv(
            dataset_path=args.dataset,
            output_dir=args.output_dir,
            dataset_config=dataset_config,
            training_config=training_config,
            dataset_kind=args.dataset_kind,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Training failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(artifacts.metrics, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
