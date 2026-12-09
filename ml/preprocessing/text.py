"""Text preprocessing for the Naive Bayes fast filter."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd

_WHITESPACE_RE = re.compile(r"\s+")


class TextFeatureBuilder:
    """Combine one or more claim text columns into a single text field.

    Missing values are skipped rather than fabricated. The vectorizer later
    lowercases and tokenises the combined text.
    """

    def __init__(self, text_columns: Sequence[str]) -> None:
        self.text_columns = tuple(text_columns)
        if not self.text_columns:
            raise ValueError("At least one text column is required")

    def build_one(self, record: Mapping[str, Any]) -> str:
        parts: list[str] = []
        for column in self.text_columns:
            value = record.get(column)
            if value is None:
                continue
            try:
                if pd.isna(value):
                    continue
            except (TypeError, ValueError):
                # Non-scalar values are unusual here; fall through to str().
                pass
            text = str(value).strip()
            if text and text.lower() not in {"nan", "<na>"}:
                parts.append(text)
        return _WHITESPACE_RE.sub(" ", " ".join(parts)).strip()

    def build_many(self, frame: pd.DataFrame) -> pd.Series:
        missing = [column for column in self.text_columns if column not in frame.columns]
        if missing:
            raise ValueError(
                "Dataset is missing text column(s): " + ", ".join(missing)
            )

        combined = pd.Series("", index=frame.index, dtype="object")
        for column in self.text_columns:
            values = (
                frame[column]
                .astype("object")
                .where(frame[column].notna(), "")
                .map(lambda value: str(value).strip())
            )
            values = values.mask(values.str.lower() == "nan", "")
            combined = combined.str.cat(values, sep=" ")

        return (
            combined.str.replace(_WHITESPACE_RE, " ", regex=True)
            .str.strip()
        )
