"""End-to-end pipeline tests using clearly labelled synthetic data."""

from __future__ import annotations

import json

import pytest

from ml.config import DatasetConfig, TrainingConfig
from ml.inference import ClaimAssessmentPipeline
from ml.pipelines.data import DatasetValidationError
from ml.pipelines.evaluate import evaluate_from_csv
from ml.pipelines.train import (
    METRICS_ARTIFACT,
    NAIVE_BAYES_ARTIFACT,
    STRUCTURED_ARTIFACT,
    train_from_csv,
)


def _write_dataset(tmp_path, frame, name="synthetic_claims.csv"):
    path = tmp_path / name
    frame.to_csv(path, index=False)
    return path


def test_train_save_load_and_predict(tmp_path, synthetic_df, dataset_config, training_config):
    dataset_path = _write_dataset(tmp_path, synthetic_df)
    output_dir = tmp_path / "artifacts"

    artifacts = train_from_csv(
        dataset_path=dataset_path,
        output_dir=output_dir,
        dataset_config=dataset_config,
        training_config=training_config,
        dataset_kind="synthetic",
    )

    assert artifacts.naive_bayes_path.exists()
    assert artifacts.structured_model_path.exists()
    assert artifacts.metrics_path.exists()
    assert (output_dir / NAIVE_BAYES_ARTIFACT).exists()
    assert (output_dir / STRUCTURED_ARTIFACT).exists()
    assert (output_dir / METRICS_ARTIFACT).exists()

    metrics = json.loads(artifacts.metrics_path.read_text(encoding="utf-8"))
    assert metrics["dataset"]["kind"] == "synthetic"
    assert metrics["dataset"]["rows"] == len(synthetic_df)
    assert metrics["split"]["n_train"] > 0
    assert metrics["split"]["n_test"] > 0
    assert 0.0 <= metrics["naive_bayes"]["metrics"]["accuracy"] <= 1.0
    assert metrics["structured"]["metrics"]["risk"]["mae"] >= 0
    assert "not evidence of real-world performance" in metrics["notes"]

    pipeline = ClaimAssessmentPipeline.load(output_dir)
    result = pipeline.assess(
        {
            "claim_amount": 25000.0,
            "network_status": "out_of_network",
            "claim_history": 3,
            "policy_tenure": 18,
            "claim_text": "repeat admission high cost duplicate documents",
            "diagnosis_code": "A01.1",
        }
    )

    payload = result.to_dict()
    assert set(payload) == {"naive_bayes", "structured"}
    assert set(payload["naive_bayes"]) == {
        "model",
        "classification",
        "confidence",
    }
    assert set(payload["structured"]) == {"model", "risk_score", "fraud_score"}
    assert "verdict" not in payload

    workflow_fields = result.to_workflow_state_fields()
    assert set(workflow_fields) == {
        "naive_bayes_result",
        "structured_model_result",
    }


def test_missing_required_column_is_rejected(tmp_path, synthetic_df, dataset_config):
    broken = synthetic_df.drop(columns=["risk_score"])
    dataset_path = _write_dataset(tmp_path, broken, "broken.csv")

    with pytest.raises(DatasetValidationError, match="missing required column"):
        train_from_csv(
            dataset_path=dataset_path,
            output_dir=tmp_path / "artifacts",
            dataset_config=dataset_config,
            training_config=TrainingConfig(test_size=0.25),
            dataset_kind="synthetic",
        )


def test_rows_with_missing_targets_are_dropped(
    tmp_path,
    synthetic_df,
    dataset_config,
    training_config,
):
    frame = synthetic_df.copy()
    frame.loc[0, "risk_score"] = None
    frame.loc[1, "fraud_score"] = None
    frame.loc[2, "initial_label"] = None
    dataset_path = _write_dataset(tmp_path, frame)

    artifacts = train_from_csv(
        dataset_path=dataset_path,
        output_dir=tmp_path / "artifacts",
        dataset_config=dataset_config,
        training_config=training_config,
        dataset_kind="synthetic",
    )

    assert artifacts.metrics["dataset"]["dropped_rows"] == 3
    assert artifacts.metrics["dataset"]["rows"] == len(frame) - 3


def test_evaluate_from_csv_returns_metrics(
    tmp_path,
    synthetic_df,
    dataset_config,
    training_config,
):
    dataset_path = _write_dataset(tmp_path, synthetic_df)
    output_dir = tmp_path / "artifacts"
    train_from_csv(
        dataset_path=dataset_path,
        output_dir=output_dir,
        dataset_config=dataset_config,
        training_config=training_config,
        dataset_kind="synthetic",
    )

    metrics = evaluate_from_csv(
        model_dir=output_dir,
        dataset_path=dataset_path,
        dataset_config=dataset_config,
        dataset_kind="synthetic",
    )

    assert metrics["dataset"]["kind"] == "synthetic"
    assert "naive_bayes" in metrics
    assert "risk" in metrics["structured"]
    assert "fraud" in metrics["structured"]
    assert "held-out" in metrics["notes"]


def test_unknown_dataset_kind_is_rejected(tmp_path, synthetic_df):
    dataset_path = _write_dataset(tmp_path, synthetic_df)

    with pytest.raises(ValueError, match="dataset_kind"):
        train_from_csv(
            dataset_path=dataset_path,
            output_dir=tmp_path / "artifacts",
            dataset_kind="made_up",
        )
