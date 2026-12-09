"""Preprocessing for structured claim features.

Numeric features are coerced to numbers and median-imputed. Categorical
features are stripped, most-frequent-imputed, and one-hot encoded. Unknown
categories at prediction time are encoded as all-zero rows so the service
remains usable without inventing a category.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


class StructuredFeaturePreprocessor:
    """Fit/transform pipeline for the four structured claim features."""

    def __init__(
        self,
        numeric_features: Sequence[str],
        categorical_features: Sequence[str],
    ) -> None:
        self.numeric_features = tuple(numeric_features)
        self.categorical_features = tuple(categorical_features)
        if not self.numeric_features and not self.categorical_features:
            raise ValueError("At least one structured feature is required")
        self._transformer: ColumnTransformer | None = None

    @property
    def is_fitted(self) -> bool:
        return self._transformer is not None

    def _clean(self, frame: pd.DataFrame) -> pd.DataFrame:
        missing = [
            column
            for column in self.numeric_features + self.categorical_features
            if column not in frame.columns
        ]
        if missing:
            raise ValueError(
                "Dataset is missing structured feature column(s): "
                + ", ".join(missing)
            )

        cleaned = pd.DataFrame(index=frame.index)
        for column in self.numeric_features:
            values = pd.to_numeric(frame[column], errors="coerce")
            cleaned[column] = values.where(np.isfinite(values), np.nan)

        for column in self.categorical_features:
            values = frame[column].astype("object")
            values = values.where(frame[column].notna(), np.nan)
            cleaned[column] = values.map(
                lambda value: str(value).strip()
                if not pd.isna(value) and str(value).strip()
                else np.nan
            )

        return cleaned

    def _build_transformer(self) -> ColumnTransformer:
        transformers: list[tuple[str, Any, list[str]]] = []

        if self.numeric_features:
            transformers.append(
                (
                    "numeric",
                    Pipeline(
                        steps=[
                            (
                                "imputer",
                                SimpleImputer(
                                    strategy="median",
                                    add_indicator=True,
                                ),
                            ),
                        ]
                    ),
                    list(self.numeric_features),
                )
            )

        if self.categorical_features:
            transformers.append(
                (
                    "categorical",
                    Pipeline(
                        steps=[
                            (
                                "imputer",
                                SimpleImputer(strategy="most_frequent"),
                            ),
                            (
                                "onehot",
                                OneHotEncoder(
                                    handle_unknown="ignore",
                                    sparse_output=False,
                                ),
                            ),
                        ]
                    ),
                    list(self.categorical_features),
                )
            )

        return ColumnTransformer(
            transformers=transformers,
            remainder="drop",
            verbose_feature_names_out=False,
        )

    def fit(self, frame: pd.DataFrame) -> "StructuredFeaturePreprocessor":
        self._transformer = self._build_transformer()
        self._transformer.fit(self._clean(frame))
        return self

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        if self._transformer is None:
            raise RuntimeError("Preprocessor must be fitted before transform()")
        return self._transformer.transform(self._clean(frame))

    def fit_transform(self, frame: pd.DataFrame) -> np.ndarray:
        return self.fit(frame).transform(frame)

    def get_feature_names_out(self) -> list[str]:
        if self._transformer is None:
            raise RuntimeError("Preprocessor must be fitted before requesting names")
        return [str(name) for name in self._transformer.get_feature_names_out()]

    def to_config(self) -> dict[str, Any]:
        return {
            "numeric_features": list(self.numeric_features),
            "categorical_features": list(self.categorical_features),
            "feature_names_out": (
                self.get_feature_names_out() if self.is_fitted else []
            ),
        }
