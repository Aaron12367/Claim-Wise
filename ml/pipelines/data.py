"""Dataset loading, validation, and splitting."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from ml.config import DatasetConfig, TrainingConfig

logger = logging.getLogger(__name__)


class DatasetValidationError(ValueError):
    """The supplied dataset does not satisfy the configured schema."""


@dataclass(frozen=True)
class DatasetSummary:
    """Non-sensitive summary of a loaded dataset."""

    rows: int
    dropped_rows: int
    label_distribution: dict[str, int]
    columns: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rows": self.rows,
            "dropped_rows": self.dropped_rows,
            "label_distribution": self.label_distribution,
            "columns": self.columns,
        }


@dataclass(frozen=True)
class DatasetSplit:
    """Train/test split shared by both ML model families."""

    train: pd.DataFrame
    test: pd.DataFrame
    stratified: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_train": int(len(self.train)),
            "n_test": int(len(self.test)),
            "stratified": self.stratified,
        }


def load_dataset(
    path: str | Path,
    config: DatasetConfig,
) -> tuple[pd.DataFrame, DatasetSummary]:
    """Load a CSV dataset, validate its schema, and drop unusable target rows.

    Missing feature values are retained for imputation. Rows with a missing or
    invalid initial label, risk target, or fraud target are dropped because
    they cannot be used for supervised training.
    """
    dataset_path = Path(path)
    if not dataset_path.exists():
        raise DatasetValidationError(f"Dataset not found: {dataset_path}")
    if not dataset_path.is_file():
        raise DatasetValidationError(f"Dataset path is not a file: {dataset_path}")

    try:
        frame = pd.read_csv(dataset_path)
    except (OSError, pd.errors.ParserError) as exc:
        raise DatasetValidationError(
            f"Could not read dataset: {dataset_path}"
        ) from exc

    missing_columns = [
        column for column in config.required_columns if column not in frame.columns
    ]
    if missing_columns:
        raise DatasetValidationError(
            "Dataset is missing required column(s): " + ", ".join(missing_columns)
        )

    original_rows = len(frame)

    # Targets must be numeric/finite. Coerce first so malformed values are
    # treated as missing, then drop those rows rather than inventing targets.
    target_columns = [config.risk_column] + ([config.fraud_column] if config.fraud_column.strip() else [])
    for column in target_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    valid = np.isfinite(frame[config.risk_column])
    if config.fraud_column.strip():
        valid = valid & np.isfinite(frame[config.fraud_column])
    frame = frame[valid]

    label_series = frame[config.label_column].astype("object")
    label_series = label_series.map(
        lambda value: str(value).strip() if not pd.isna(value) else np.nan
    )
    frame[config.label_column] = label_series
    frame = frame[
        frame[config.label_column].notna()
        & (frame[config.label_column].astype(str) != "")
    ]

    frame = frame.copy()
    frame[config.label_column] = frame[config.label_column].astype(str)

    dropped_rows = original_rows - len(frame)
    if dropped_rows:
        logger.warning(
            "Dropped %d row(s) with missing/invalid targets from %s",
            dropped_rows,
            dataset_path,
        )

    if len(frame) < 2:
        raise DatasetValidationError(
            "Dataset must contain at least two usable rows with non-null "
            "initial_label and required target scores"
        )

    label_counts = frame[config.label_column].value_counts().sort_index()
    if len(label_counts) < 2:
        raise DatasetValidationError(
            "Dataset must contain at least two distinct initial_label classes"
        )

    summary = DatasetSummary(
        rows=int(len(frame)),
        dropped_rows=int(dropped_rows),
        label_distribution={
            str(label): int(count) for label, count in label_counts.items()
        },
        columns=[str(column) for column in frame.columns],
    )
    return frame, summary


def split_dataset(
    frame: pd.DataFrame,
    config: DatasetConfig,
    training_config: TrainingConfig,
) -> DatasetSplit:
    """Split into train/test, stratifying by initial label when feasible."""
    labels = frame[config.label_column]
    label_counts = labels.value_counts()
    class_count = len(label_counts)
    estimated_test_rows = int(round(len(frame) * training_config.test_size))

    stratified = (
        class_count >= 2
        and int(label_counts.min()) >= 2
        and estimated_test_rows >= class_count
    )

    split_kwargs: dict[str, Any] = {
        "test_size": training_config.test_size,
        "random_state": training_config.random_state,
        "shuffle": True,
    }
    if stratified:
        split_kwargs["stratify"] = labels

    try:
        train_frame, test_frame = train_test_split(frame, **split_kwargs)
    except ValueError as exc:
        if not stratified:
            raise DatasetValidationError(
                "Could not split the dataset into train and test sets"
            ) from exc
        logger.warning("Stratified split failed; retrying without stratification")
        split_kwargs.pop("stratify", None)
        train_frame, test_frame = train_test_split(frame, **split_kwargs)
        stratified = False

    if len(train_frame) == 0 or len(test_frame) == 0:
        raise DatasetValidationError("Train/test split produced an empty set")

    return DatasetSplit(
        train=train_frame.reset_index(drop=True),
        test=test_frame.reset_index(drop=True),
        stratified=stratified,
    )
