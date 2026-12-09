"""Structured risk/fraud model tests."""

from __future__ import annotations

import math

import pytest

from ml.models.structured import StructuredScoreModel


def _fitted_model(synthetic_df, model_type="decision_tree"):
    return StructuredScoreModel(
        model_type=model_type,
        numeric_features=("claim_amount", "claim_history", "policy_tenure"),
        categorical_features=("network_status",),
        random_state=7,
        decision_tree_max_depth=4,
        xgboost_n_estimators=20,
        xgboost_max_depth=2,
    ).fit(
        synthetic_df,
        synthetic_df["risk_score"],
        synthetic_df["fraud_score"],
    )


def test_decision_tree_predicts_scores_on_training_scale(synthetic_df):
    model = _fitted_model(synthetic_df)

    prediction = model.predict_one(
        {
            "claim_amount": 25000.0,
            "network_status": "out_of_network",
            "claim_history": 3,
            "policy_tenure": 18,
        }
    )

    assert prediction.model == "decision_tree"
    assert math.isfinite(prediction.risk_score)
    assert math.isfinite(prediction.fraud_score)
    assert 0.0 <= prediction.risk_score <= 1.0
    assert 0.0 <= prediction.fraud_score <= 1.0
    assert set(prediction.to_contract_dict()) == {
        "model",
        "risk_score",
        "fraud_score",
    }


def test_decision_tree_handles_missing_and_unknown_values(synthetic_df):
    model = _fitted_model(synthetic_df)

    prediction = model.predict_one(
        {
            "claim_amount": None,
            "network_status": "never_seen_before",
            "claim_history": None,
            "policy_tenure": None,
        }
    )

    assert math.isfinite(prediction.risk_score)
    assert math.isfinite(prediction.fraud_score)


def test_structured_evaluation_metrics(synthetic_df):
    model = _fitted_model(synthetic_df)

    metrics = model.evaluate(
        synthetic_df,
        synthetic_df["risk_score"],
        synthetic_df["fraud_score"],
    )

    assert set(metrics) == {"risk", "fraud"}
    for target in ("risk", "fraud"):
        assert metrics[target]["n_samples"] == len(synthetic_df)
        assert metrics[target]["mae"] >= 0
        assert metrics[target]["rmse"] >= 0
        assert metrics[target]["r2"] is not None


def test_structured_save_and_load_round_trip(tmp_path, synthetic_df):
    model = _fitted_model(synthetic_df)
    path = model.save(tmp_path / "structured_model.joblib")

    loaded = StructuredScoreModel.load(path)

    claim = {
        "claim_amount": 18000.0,
        "network_status": "in_network",
        "claim_history": 1,
        "policy_tenure": 30,
    }
    assert loaded.predict_one(claim) == model.predict_one(claim)
    assert loaded.model_type == "decision_tree"
    assert loaded.feature_names == model.feature_names


def test_xgboost_backend_when_available(synthetic_df):
    pytest.importorskip("xgboost")
    model = _fitted_model(synthetic_df, model_type="xgboost")

    prediction = model.predict_one(
        {
            "claim_amount": 25000.0,
            "network_status": "out_of_network",
            "claim_history": 2,
            "policy_tenure": 24,
        }
    )

    assert prediction.model == "xgboost"
    assert math.isfinite(prediction.risk_score)
    assert math.isfinite(prediction.fraud_score)
