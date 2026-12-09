"""Evaluation metrics shared by the ML models.

No thresholds are defined here. Classification metrics describe model
discrimination; regression metrics describe score error. They do not imply a
claim verdict.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    log_loss,
    mean_absolute_error,
    r2_score,
    root_mean_squared_error,
)


def _as_float_or_none(value: float | np.floating[Any]) -> float | None:
    numeric = float(value)
    return numeric if np.isfinite(numeric) else None


def evaluate_classifier(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    y_proba: np.ndarray | None,
    labels: Sequence[str],
) -> dict[str, Any]:
    """Return classification metrics for the Naive Bayes fast filter."""
    true_values = [str(value) for value in y_true]
    predicted_values = [str(value) for value in y_pred]
    label_values = [str(label) for label in labels]

    report = classification_report(
        true_values,
        predicted_values,
        labels=label_values,
        output_dict=True,
        zero_division=0,
    )
    matrix = confusion_matrix(true_values, predicted_values, labels=label_values)

    metrics: dict[str, Any] = {
        "n_samples": len(true_values),
        "accuracy": float(accuracy_score(true_values, predicted_values)),
        "precision_macro": float(report.get("macro avg", {}).get("precision", 0.0)),
        "recall_macro": float(report.get("macro avg", {}).get("recall", 0.0)),
        "f1_macro": float(report.get("macro avg", {}).get("f1-score", 0.0)),
        "precision_weighted": float(
            report.get("weighted avg", {}).get("precision", 0.0)
        ),
        "recall_weighted": float(
            report.get("weighted avg", {}).get("recall", 0.0)
        ),
        "f1_weighted": float(report.get("weighted avg", {}).get("f1-score", 0.0)),
        "labels": label_values,
        "confusion_matrix": matrix.tolist(),
        "per_class": {
            label: report[label]
            for label in label_values
            if label in report
        },
        "log_loss": None,
    }

    if y_proba is not None and len(label_values) > 1:
        try:
            metrics["log_loss"] = float(
                log_loss(true_values, y_proba, labels=label_values)
            )
        except ValueError:
            metrics["log_loss"] = None

    return metrics


def evaluate_regressor(
    y_true: Sequence[float],
    y_pred: Sequence[float],
) -> dict[str, Any]:
    """Return MAE, RMSE, R², and observed ranges for one score target."""
    true_values = np.asarray(y_true, dtype=float)
    predicted_values = np.asarray(y_pred, dtype=float)

    r2 = None
    if len(true_values) >= 2 and np.var(true_values) > 0:
        r2 = _as_float_or_none(r2_score(true_values, predicted_values))

    return {
        "n_samples": int(len(true_values)),
        "mae": float(mean_absolute_error(true_values, predicted_values)),
        "rmse": float(root_mean_squared_error(true_values, predicted_values)),
        "r2": r2,
        "target_min": float(np.min(true_values)) if len(true_values) else None,
        "target_max": float(np.max(true_values)) if len(true_values) else None,
        "prediction_min": (
            float(np.min(predicted_values)) if len(predicted_values) else None
        ),
        "prediction_max": (
            float(np.max(predicted_values)) if len(predicted_values) else None
        ),
    }
