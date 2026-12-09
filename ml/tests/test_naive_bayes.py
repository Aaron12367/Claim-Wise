"""Naive Bayes model tests."""

from __future__ import annotations

from ml.models.naive_bayes import NaiveBayesModel
from ml.preprocessing.text import TextFeatureBuilder


def _fitted_model(synthetic_df, dataset_config):
    builder = TextFeatureBuilder(dataset_config.text_columns)
    texts = builder.build_many(synthetic_df)
    model = NaiveBayesModel(
        alpha=0.5,
        max_features=2000,
        ngram_range=(1, 2),
        text_columns=dataset_config.text_columns,
    ).fit(texts, synthetic_df[dataset_config.label_column])
    return model, texts


def test_naive_bayes_predicts_valid_contract(synthetic_df, dataset_config):
    model, _ = _fitted_model(synthetic_df, dataset_config)

    prediction = model.predict_one(
        "repeat admission high cost duplicate documents out of network"
    )

    assert prediction.classification in {"LOW_RISK", "HIGH_RISK"}
    assert prediction.confidence is not None
    assert 0.0 <= prediction.confidence <= 1.0
    assert prediction.to_contract_dict() == {
        "model": "naive_bayes",
        "classification": prediction.classification,
        "confidence": prediction.confidence,
    }


def test_naive_bayes_handles_empty_text(synthetic_df, dataset_config):
    model, _ = _fitted_model(synthetic_df, dataset_config)

    prediction = model.predict_one("")

    assert prediction.classification in model.classes
    assert 0.0 <= prediction.confidence <= 1.0


def test_naive_bayes_evaluation_metrics(synthetic_df, dataset_config):
    model, texts = _fitted_model(synthetic_df, dataset_config)

    metrics = model.evaluate(texts, synthetic_df[dataset_config.label_column])

    assert metrics["n_samples"] == len(synthetic_df)
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert metrics["labels"] == sorted(model.classes)
    assert "confusion_matrix" in metrics
    assert "per_class" in metrics


def test_naive_bayes_save_and_load_round_trip(tmp_path, synthetic_df, dataset_config):
    model, _ = _fitted_model(synthetic_df, dataset_config)
    path = model.save(tmp_path / "naive_bayes.joblib")

    loaded = NaiveBayesModel.load(path)

    sample = "routine follow up stable condition standard treatment"
    assert loaded.predict_one(sample) == model.predict_one(sample)
    assert loaded.classes == model.classes
    assert loaded.text_columns == dataset_config.text_columns


def test_naive_bayes_requires_two_classes():
    model = NaiveBayesModel()

    try:
        model.fit(["same text", "same text"], ["ONLY_CLASS", "ONLY_CLASS"])
    except ValueError as exc:
        assert "two distinct labels" in str(exc)
    else:  # pragma: no cover - defensive
        raise AssertionError("Expected ValueError for single-class training")
