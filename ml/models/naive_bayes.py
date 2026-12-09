"""Naive Bayes fast first-pass claim classifier."""

from __future__ import annotations

import platform
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from ml.contracts import NaiveBayesPrediction
from ml.evaluation import evaluate_classifier

_ARTIFACT_VERSION = 1


class NaiveBayesModel:
    """TF-IDF + Multinomial Naive Bayes text classifier.

    The class labels are whatever labels the training dataset supplies. No
    label names or verdict values are hard-coded here.
    """

    def __init__(
        self,
        alpha: float = 1.0,
        max_features: int | None = 5000,
        ngram_range: tuple[int, int] = (1, 2),
        min_df: int = 1,
        text_columns: Sequence[str] = (),
    ) -> None:
        if alpha <= 0:
            raise ValueError("alpha must be greater than zero")
        if max_features is not None and max_features <= 0:
            raise ValueError("max_features must be positive or None")
        if len(ngram_range) != 2 or ngram_range[0] < 1 or ngram_range[0] > ngram_range[1]:
            raise ValueError("ngram_range must be a valid pair of positive integers")
        if min_df < 1:
            raise ValueError("min_df must be at least 1")

        self.alpha = alpha
        self.max_features = max_features
        self.ngram_range = tuple(ngram_range)
        self.min_df = min_df
        self.text_columns = tuple(text_columns)
        self._pipeline: Pipeline | None = None
        self._classes: list[str] = []
        self._trained_at: str | None = None

    @property
    def is_fitted(self) -> bool:
        return self._pipeline is not None

    @property
    def classes(self) -> list[str]:
        return list(self._classes)

    def _require_fitted(self) -> Pipeline:
        if self._pipeline is None:
            raise RuntimeError("NaiveBayesModel must be fitted before prediction")
        return self._pipeline

    def fit(
        self,
        texts: Sequence[str],
        labels: Sequence[str],
    ) -> "NaiveBayesModel":
        text_values = ["" if value is None else str(value) for value in texts]
        label_values = [str(value).strip() for value in labels]

        if len(text_values) != len(label_values):
            raise ValueError("texts and labels must have the same length")
        if not text_values:
            raise ValueError("Cannot train Naive Bayes on an empty dataset")
        if any(not label for label in label_values):
            raise ValueError("Labels must be non-empty strings")
        if len(set(label_values)) < 2:
            raise ValueError(
                "Naive Bayes training requires at least two distinct labels"
            )

        pipeline = Pipeline(
            steps=[
                (
                    "tfidf",
                    TfidfVectorizer(
                        lowercase=True,
                        ngram_range=self.ngram_range,
                        max_features=self.max_features,
                        min_df=self.min_df,
                        sublinear_tf=True,
                    ),
                ),
                ("classifier", MultinomialNB(alpha=self.alpha)),
            ]
        )
        pipeline.fit(text_values, label_values)

        self._pipeline = pipeline
        self._classes = [
            str(label)
            for label in pipeline.named_steps["classifier"].classes_.tolist()
        ]
        self._trained_at = datetime.now(timezone.utc).isoformat()
        return self

    def predict_proba(self, texts: Sequence[str]) -> np.ndarray:
        pipeline = self._require_fitted()
        text_values = ["" if value is None else str(value) for value in texts]
        return np.asarray(pipeline.predict_proba(text_values), dtype=float)

    def predict_one(self, text: str | None) -> NaiveBayesPrediction:
        probabilities = self.predict_proba(["" if text is None else text])[0]
        index = int(np.argmax(probabilities))
        classifier = self._require_fitted().named_steps["classifier"]
        classification = str(classifier.classes_[index])
        return NaiveBayesPrediction(
            classification=classification,
            confidence=float(probabilities[index]),
        )

    def predict_many(self, texts: Sequence[str | None]) -> list[NaiveBayesPrediction]:
        return [self.predict_one(text) for text in texts]

    def evaluate(
        self,
        texts: Sequence[str],
        labels: Sequence[str],
    ) -> dict[str, Any]:
        predictions = self.predict_many(list(texts))
        predicted_labels = [prediction.classification for prediction in predictions]
        probabilities = self.predict_proba(texts)
        return evaluate_classifier(
            y_true=list(labels),
            y_pred=predicted_labels,
            y_proba=probabilities,
            labels=self._classes,
        )

    def save(self, path: str | Path) -> Path:
        pipeline = self._require_fitted()
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "artifact_version": _ARTIFACT_VERSION,
            "model_type": "naive_bayes",
            "pipeline": pipeline,
            "classes": self._classes,
            "text_columns": list(self.text_columns),
            "config": {
                "alpha": self.alpha,
                "max_features": self.max_features,
                "ngram_range": list(self.ngram_range),
                "min_df": self.min_df,
            },
            "trained_at": self._trained_at,
            "library_versions": {
                "scikit_learn": sklearn.__version__,
                "numpy": np.__version__,
                "python": platform.python_version(),
            },
        }
        joblib.dump(bundle, output_path)
        return output_path

    @classmethod
    def load(cls, path: str | Path) -> "NaiveBayesModel":
        input_path = Path(path)
        if not input_path.exists():
            raise FileNotFoundError(f"Naive Bayes artifact not found: {input_path}")

        bundle = joblib.load(input_path)
        if bundle.get("model_type") != "naive_bayes":
            raise ValueError("Artifact is not a Naive Bayes model")
        if bundle.get("artifact_version") != _ARTIFACT_VERSION:
            raise ValueError("Unsupported Naive Bayes artifact version")

        config = bundle.get("config", {})
        model = cls(
            alpha=float(config.get("alpha", 1.0)),
            max_features=config.get("max_features", 5000),
            ngram_range=tuple(config.get("ngram_range", (1, 2))),
            min_df=int(config.get("min_df", 1)),
            text_columns=tuple(bundle.get("text_columns", ())),
        )
        model._pipeline = bundle["pipeline"]
        model._classes = [str(label) for label in bundle.get("classes", [])]
        model._trained_at = bundle.get("trained_at")
        return model
