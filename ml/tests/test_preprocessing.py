"""Preprocessing tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.preprocessing.structured import StructuredFeaturePreprocessor
from ml.preprocessing.text import TextFeatureBuilder


def test_text_builder_combines_columns_and_skips_missing_values():
    builder = TextFeatureBuilder(["claim_text", "diagnosis_code"])
    record = {
        "claim_text": "  repeat   admission ",
        "diagnosis_code": "A01.1",
    }

    assert builder.build_one(record) == "repeat admission A01.1"
    assert builder.build_one({"claim_text": None, "diagnosis_code": "I10"}) == "I10"
    assert builder.build_one({"claim_text": np.nan, "diagnosis_code": None}) == ""
    assert builder.build_one({"claim_text": pd.NA, "diagnosis_code": "I10"}) == "I10"


def test_text_builder_builds_series_for_frame():
    frame = pd.DataFrame(
        {
            "claim_text": ["duplicate claim", None, ""],
            "diagnosis_code": ["A01.1", "I10", None],
        }
    )
    builder = TextFeatureBuilder(["claim_text", "diagnosis_code"])

    result = builder.build_many(frame)

    assert result.tolist() == ["duplicate claim A01.1", "I10", ""]


def test_structured_preprocessor_handles_missing_and_unknown_values():
    frame = pd.DataFrame(
        {
            "claim_amount": [10000.0, np.nan, 30000.0, 40000.0],
            "claim_history": [0.0, 2.0, np.nan, 4.0],
            "policy_tenure": [12.0, 24.0, 36.0, np.nan],
            "network_status": ["in_network", None, "out_of_network", "in_network"],
        }
    )
    preprocessor = StructuredFeaturePreprocessor(
        numeric_features=("claim_amount", "claim_history", "policy_tenure"),
        categorical_features=("network_status",),
    ).fit(frame)

    transformed = preprocessor.transform(
        pd.DataFrame(
            {
                "claim_amount": [np.nan],
                "claim_history": [np.nan],
                "policy_tenure": [np.nan],
                "network_status": ["unseen_network"],
            }
        )
    )

    assert transformed.shape[0] == 1
    assert np.all(np.isfinite(transformed))
    assert preprocessor.get_feature_names_out()
    assert preprocessor.to_config()["feature_names_out"]


def test_structured_preprocessor_rejects_missing_columns():
    preprocessor = StructuredFeaturePreprocessor(
        numeric_features=("claim_amount",),
        categorical_features=("network_status",),
    )
    with pytest.raises(ValueError, match="missing structured feature"):
        preprocessor.fit(pd.DataFrame({"claim_amount": [1.0]}))
