"""Shared ML test fixtures."""

from __future__ import annotations

import pytest

from ml.config import DatasetConfig, TrainingConfig
from ml.tests.synthetic import make_synthetic_claim_frame


@pytest.fixture()
def dataset_config() -> DatasetConfig:
    return DatasetConfig()


@pytest.fixture()
def training_config() -> TrainingConfig:
    return TrainingConfig(
        test_size=0.25,
        random_state=7,
        naive_bayes_alpha=0.5,
        naive_bayes_max_features=2000,
        ngram_range=(1, 2),
        structured_model="decision_tree",
        decision_tree_max_depth=4,
    )


@pytest.fixture()
def synthetic_df():
    return make_synthetic_claim_frame(n_rows=240, random_state=7)
