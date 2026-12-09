"""High-level inference interface for future LangGraph integration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ml.contracts import ClaimAssessment
from ml.models.naive_bayes import NaiveBayesModel
from ml.models.structured import StructuredScoreModel
from ml.preprocessing.text import TextFeatureBuilder

NAIVE_BAYES_ARTIFACT = "naive_bayes.joblib"
STRUCTURED_ARTIFACT = "structured_model.joblib"


class ClaimAssessmentPipeline:
    """Load both trained model families and assess a claim.

    Typical usage::

        pipeline = ClaimAssessmentPipeline.load("ml/artifacts")
        result = pipeline.assess(
            {
                "claim_amount": 25000.0,
                "network_status": "out_of_network",
                "claim_history": 3,
                "policy_tenure": 18,
                "claim_text": "...",
                "diagnosis_code": "A01.1",
            }
        )
        payload = result.to_dict()

    The returned payload contains model outputs only. It contains no final
    verdict, routing decision, or compliance conclusion.
    """

    def __init__(
        self,
        naive_bayes: NaiveBayesModel,
        structured: StructuredScoreModel,
        text_builder: TextFeatureBuilder,
    ) -> None:
        self.naive_bayes = naive_bayes
        self.structured = structured
        self._text_builder = text_builder

    @classmethod
    def load(cls, model_dir: str | Path) -> "ClaimAssessmentPipeline":
        directory = Path(model_dir)
        naive_bayes = NaiveBayesModel.load(directory / NAIVE_BAYES_ARTIFACT)
        structured = StructuredScoreModel.load(directory / STRUCTURED_ARTIFACT)
        text_builder = TextFeatureBuilder(naive_bayes.text_columns)
        return cls(
            naive_bayes=naive_bayes,
            structured=structured,
            text_builder=text_builder,
        )

    def assess(self, claim: Mapping[str, Any]) -> ClaimAssessment:
        text = self._text_builder.build_one(claim)
        return ClaimAssessment(
            naive_bayes=self.naive_bayes.predict_one(text),
            structured=self.structured.predict_one(claim),
        )

    def assess_many(
        self,
        claims: Sequence[Mapping[str, Any]],
    ) -> list[ClaimAssessment]:
        return [self.assess(claim) for claim in claims]
