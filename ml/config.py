"""Configuration objects for dataset schemas and model training.

The exact dataset, label names, feature units, and score scales are marked as
pending in CONTRACTS.md. These dataclasses therefore make every one of those
choices explicit and configurable rather than hard-coding a dataset schema.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class DatasetConfig:
    """Column names expected in a training/evaluation dataset.

    Defaults match the field names used by the project contracts. Custom
    datasets can rename columns without changing the code.
    """

    text_columns: tuple[str, ...] = ("claim_text", "diagnosis_code")
    label_column: str = "initial_label"
    numeric_features: tuple[str, ...] = (
        "claim_amount",
        "claim_history",
        "policy_tenure",
    )
    categorical_features: tuple[str, ...] = ("network_status",)
    risk_column: str = "risk_score"
    fraud_column: str = "fraud_score"  # set to "" when no real fraud label exists

    def __post_init__(self) -> None:
        if not self.text_columns:
            raise ValueError("At least one text column is required")
        if not self.numeric_features and not self.categorical_features:
            raise ValueError("At least one structured feature is required")
        if not self.label_column.strip():
            raise ValueError("label_column cannot be empty")
        if not self.risk_column.strip():
            raise ValueError("risk_column cannot be empty")

        feature_names = list(self.numeric_features) + list(self.categorical_features)
        if len(feature_names) != len(set(feature_names)):
            raise ValueError(
                "A column cannot appear in both numeric_features and "
                "categorical_features"
            )

    @property
    def required_columns(self) -> tuple[str, ...]:
        """All columns that must exist in the source dataset."""
        columns = (
            list(self.text_columns)
            + [self.label_column]
            + list(self.numeric_features)
            + list(self.categorical_features)
            + [self.risk_column]
        )
        if self.fraud_column.strip():
            columns.append(self.fraud_column)
        return tuple(dict.fromkeys(columns))

    def to_dict(self) -> dict[str, Any]:
        return {
            "text_columns": list(self.text_columns),
            "label_column": self.label_column,
            "numeric_features": list(self.numeric_features),
            "categorical_features": list(self.categorical_features),
            "risk_column": self.risk_column,
            "fraud_column": self.fraud_column,
        }


@dataclass(frozen=True)
class TrainingConfig:
    """Training hyperparameters and split settings.

    Defaults are implementation choices, not contract-mandated thresholds.
    No routing or verdict thresholds are defined here.
    """

    test_size: float = 0.2
    random_state: int = 42
    naive_bayes_alpha: float = 1.0
    naive_bayes_max_features: int | None = 5000
    ngram_range: tuple[int, int] = (1, 2)
    min_df: int = 1
    structured_model: Literal["decision_tree", "xgboost"] = "decision_tree"
    decision_tree_max_depth: int | None = None
    xgboost_n_estimators: int = 100
    xgboost_max_depth: int = 3
    xgboost_learning_rate: float = 0.1
    xgboost_subsample: float = 0.9
    xgboost_colsample_bytree: float = 0.9

    def __post_init__(self) -> None:
        if not 0 < self.test_size < 1:
            raise ValueError("test_size must be between 0 and 1")
        if self.naive_bayes_alpha <= 0:
            raise ValueError("naive_bayes_alpha must be greater than zero")
        if self.naive_bayes_max_features is not None and self.naive_bayes_max_features <= 0:
            raise ValueError("naive_bayes_max_features must be positive or None")
        if len(self.ngram_range) != 2 or self.ngram_range[0] < 1:
            raise ValueError("ngram_range must be a pair of positive integers")
        if self.ngram_range[0] > self.ngram_range[1]:
            raise ValueError("ngram_range minimum cannot exceed maximum")
        if self.min_df < 1:
            raise ValueError("min_df must be at least 1")
        if self.decision_tree_max_depth is not None and self.decision_tree_max_depth < 1:
            raise ValueError("decision_tree_max_depth must be positive or None")
        if self.xgboost_n_estimators < 1:
            raise ValueError("xgboost_n_estimators must be positive")
        if self.xgboost_max_depth < 1:
            raise ValueError("xgboost_max_depth must be positive")
        if not 0 < self.xgboost_learning_rate <= 1:
            raise ValueError("xgboost_learning_rate must be in (0, 1]")
        if not 0 < self.xgboost_subsample <= 1:
            raise ValueError("xgboost_subsample must be in (0, 1]")
        if not 0 < self.xgboost_colsample_bytree <= 1:
            raise ValueError("xgboost_colsample_bytree must be in (0, 1]")

    def to_dict(self) -> dict[str, Any]:
        return {
            "test_size": self.test_size,
            "random_state": self.random_state,
            "naive_bayes_alpha": self.naive_bayes_alpha,
            "naive_bayes_max_features": self.naive_bayes_max_features,
            "ngram_range": list(self.ngram_range),
            "min_df": self.min_df,
            "structured_model": self.structured_model,
            "decision_tree_max_depth": self.decision_tree_max_depth,
            "xgboost_n_estimators": self.xgboost_n_estimators,
            "xgboost_max_depth": self.xgboost_max_depth,
            "xgboost_learning_rate": self.xgboost_learning_rate,
            "xgboost_subsample": self.xgboost_subsample,
            "xgboost_colsample_bytree": self.xgboost_colsample_bytree,
        }
