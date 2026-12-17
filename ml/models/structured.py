"""Structured risk/fraud scoring models.

The same fitted preprocessor feeds two estimators: one for risk and one for
fraud. Scores are returned on whatever scale the training targets use. No
score thresholds are defined here.
"""

from __future__ import annotations

import platform
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.tree import DecisionTreeRegressor

from ml.contracts import StructuredAssessment
from ml.evaluation import evaluate_regressor
from ml.preprocessing.structured import StructuredFeaturePreprocessor

_ARTIFACT_VERSION = 1
ModelType = Literal["decision_tree", "xgboost"]


class StructuredScoreModel:
    """Decision Tree or XGBoost regressor pair for risk and fraud scores."""

    def __init__(
        self,
        model_type: ModelType = "decision_tree",
        numeric_features: Sequence[str] = (
            "claim_amount",
            "claim_history",
            "policy_tenure",
        ),
        categorical_features: Sequence[str] = ("network_status",),
        random_state: int = 42,
        decision_tree_max_depth: int | None = None,
        xgboost_n_estimators: int = 100,
        xgboost_max_depth: int = 3,
        xgboost_learning_rate: float = 0.1,
        xgboost_subsample: float = 0.9,
        xgboost_colsample_bytree: float = 0.9,
    ) -> None:
        if model_type not in {"decision_tree", "xgboost"}:
            raise ValueError("model_type must be 'decision_tree' or 'xgboost'")
        if decision_tree_max_depth is not None and decision_tree_max_depth < 1:
            raise ValueError("decision_tree_max_depth must be positive or None")

        self.model_type = model_type
        self.numeric_features = tuple(numeric_features)
        self.categorical_features = tuple(categorical_features)
        self.random_state = random_state
        self.decision_tree_max_depth = decision_tree_max_depth
        self.xgboost_n_estimators = xgboost_n_estimators
        self.xgboost_max_depth = xgboost_max_depth
        self.xgboost_learning_rate = xgboost_learning_rate
        self.xgboost_subsample = xgboost_subsample
        self.xgboost_colsample_bytree = xgboost_colsample_bytree

        self._preprocessor = StructuredFeaturePreprocessor(
            numeric_features=self.numeric_features,
            categorical_features=self.categorical_features,
        )
        self._risk_model: Any = None
        self._fraud_model: Any = None
        self._risk_range: tuple[float, float] | None = None
        self._fraud_range: tuple[float, float] | None = None
        self._trained_at: str | None = None

    @property
    def is_fitted(self) -> bool:
        return self._risk_model is not None

    @property
    def feature_names(self) -> list[str]:
        return self._preprocessor.get_feature_names_out()

    def _make_estimator(self) -> Any:
        if self.model_type == "decision_tree":
            return DecisionTreeRegressor(
                random_state=self.random_state,
                max_depth=self.decision_tree_max_depth,
            )

        try:
            from xgboost import XGBRegressor
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise RuntimeError(
                "XGBoost backend selected but xgboost is not installed. "
                "Install ml/requirements.txt or use model_type='decision_tree'."
            ) from exc

        return XGBRegressor(
            objective="reg:squarederror",
            n_estimators=self.xgboost_n_estimators,
            max_depth=self.xgboost_max_depth,
            learning_rate=self.xgboost_learning_rate,
            subsample=self.xgboost_subsample,
            colsample_bytree=self.xgboost_colsample_bytree,
            random_state=self.random_state,
            n_jobs=1,
            verbosity=0,
        )

    def _require_fitted(self) -> None:
        if not self.is_fitted:
            raise RuntimeError(
                "StructuredScoreModel must be fitted before prediction"
            )

    def fit(
        self,
        frame: pd.DataFrame,
        risk_targets: Sequence[float],
        fraud_targets: Sequence[float] | None = None,
    ) -> "StructuredScoreModel":
        risk_values = np.asarray(risk_targets, dtype=float)
        fraud_values = None if fraud_targets is None else np.asarray(fraud_targets, dtype=float)

        if len(frame) != len(risk_values):
            raise ValueError("frame and risk_targets must have the same length")
        if fraud_values is not None and len(frame) != len(fraud_values):
            raise ValueError("frame and fraud_targets must have the same length")
        if len(frame) == 0:
            raise ValueError("Cannot train structured models on an empty dataset")
        if not np.all(np.isfinite(risk_values)):
            raise ValueError("risk_targets must contain only finite values")
        if fraud_values is not None and not np.all(np.isfinite(fraud_values)):
            raise ValueError("fraud_targets must contain only finite values")

        features = self._preprocessor.fit_transform(frame)

        self._risk_model = self._make_estimator()
        self._risk_model.fit(features, risk_values)
        self._fraud_model = None
        self._fraud_range = None
        if fraud_values is not None:
            self._fraud_model = self._make_estimator()
            self._fraud_model.fit(features, fraud_values)
            self._fraud_range = (float(fraud_values.min()), float(fraud_values.max()))

        self._risk_range = (float(risk_values.min()), float(risk_values.max()))
        self._trained_at = datetime.now(timezone.utc).isoformat()
        return self

    def predict_scores(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray | None]:
        self._require_fitted()
        features = self._preprocessor.transform(frame)
        risk_scores = np.asarray(self._risk_model.predict(features), dtype=float)
        fraud_scores = None
        if self._fraud_model is not None:
            fraud_scores = np.asarray(self._fraud_model.predict(features), dtype=float)
        return risk_scores, fraud_scores

    def predict_one(self, record: Mapping[str, Any]) -> StructuredAssessment:
        feature_names = self.numeric_features + self.categorical_features
        row = {feature: record.get(feature) for feature in feature_names}
        frame = pd.DataFrame([row])
        risk_scores, fraud_scores = self.predict_scores(frame)
        return StructuredAssessment(
            risk_score=float(risk_scores[0]),
            fraud_score=None if fraud_scores is None else float(fraud_scores[0]),
            model=self.model_type,
        )

    def predict_many(
        self,
        frame: pd.DataFrame,
    ) -> list[StructuredAssessment]:
        risk_scores, fraud_scores = self.predict_scores(frame)
        fraud_values = [None] * len(risk_scores) if fraud_scores is None else [float(v) for v in fraud_scores]
        return [
            StructuredAssessment(
                risk_score=float(risk),
                fraud_score=fraud,
                model=self.model_type,
            )
            for risk, fraud in zip(risk_scores, fraud_values, strict=True)
        ]

    def evaluate(
        self,
        frame: pd.DataFrame,
        risk_targets: Sequence[float],
        fraud_targets: Sequence[float] | None = None,
    ) -> dict[str, Any]:
        risk_scores, fraud_scores = self.predict_scores(frame)
        result = {"risk": evaluate_regressor(risk_targets, risk_scores), "fraud": None}
        if fraud_targets is not None and fraud_scores is not None:
            result["fraud"] = evaluate_regressor(fraud_targets, fraud_scores)
        return result

    def save(self, path: str | Path) -> Path:
        self._require_fitted()
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "artifact_version": 2,
            "model_type": self.model_type,
            "preprocessor": self._preprocessor,
            "risk_model": self._risk_model,
            "fraud_model": self._fraud_model,
            "numeric_features": list(self.numeric_features),
            "categorical_features": list(self.categorical_features),
            "risk_target_range": self._risk_range,
            "fraud_target_range": self._fraud_range,
            "config": {
                "random_state": self.random_state,
                "decision_tree_max_depth": self.decision_tree_max_depth,
                "xgboost_n_estimators": self.xgboost_n_estimators,
                "xgboost_max_depth": self.xgboost_max_depth,
                "xgboost_learning_rate": self.xgboost_learning_rate,
                "xgboost_subsample": self.xgboost_subsample,
                "xgboost_colsample_bytree": self.xgboost_colsample_bytree,
            },
            "trained_at": self._trained_at,
            "library_versions": {
                "scikit_learn": sklearn.__version__,
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "python": platform.python_version(),
            },
        }
        joblib.dump(bundle, output_path)
        return output_path

    @classmethod
    def load(cls, path: str | Path) -> "StructuredScoreModel":
        input_path = Path(path)
        if not input_path.exists():
            raise FileNotFoundError(
                f"Structured model artifact not found: {input_path}"
            )

        bundle = joblib.load(input_path)
        if bundle.get("artifact_version") not in {_ARTIFACT_VERSION, 2}:
            raise ValueError("Unsupported structured model artifact version")
        model_type = bundle.get("model_type")
        if model_type not in {"decision_tree", "xgboost"}:
            raise ValueError("Artifact is not a supported structured model")

        config = bundle.get("config", {})
        model = cls(
            model_type=model_type,
            numeric_features=tuple(bundle.get("numeric_features", ())),
            categorical_features=tuple(bundle.get("categorical_features", ())),
            random_state=int(config.get("random_state", 42)),
            decision_tree_max_depth=config.get("decision_tree_max_depth"),
            xgboost_n_estimators=int(config.get("xgboost_n_estimators", 100)),
            xgboost_max_depth=int(config.get("xgboost_max_depth", 3)),
            xgboost_learning_rate=float(
                config.get("xgboost_learning_rate", 0.1)
            ),
            xgboost_subsample=float(config.get("xgboost_subsample", 0.9)),
            xgboost_colsample_bytree=float(
                config.get("xgboost_colsample_bytree", 0.9)
            ),
        )
        model._preprocessor = bundle["preprocessor"]
        model._risk_model = bundle["risk_model"]
        model._fraud_model = bundle["fraud_model"]
        risk_range = bundle.get("risk_target_range")
        fraud_range = bundle.get("fraud_target_range")
        model._risk_range = tuple(risk_range) if risk_range else None
        model._fraud_range = tuple(fraud_range) if fraud_range else None
        model._trained_at = bundle.get("trained_at")
        return model


__all__ = ["StructuredScoreModel"]
