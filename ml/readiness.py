"""Model readiness for the claim workflow.

Only a model trained on a documented, real, claim-level Indian health
dataset may be loaded at runtime. No synthetic dataset is created or used
for live predictions; without a verified model the workflow receives null
ML outputs and routing/decision fall back to evidence checks only.
"""
import json
import logging
from pathlib import Path

from ml.inference import ClaimAssessmentPipeline

logger = logging.getLogger(__name__)


class UnavailableHealthModel:
    dataset_kind = "unavailable"

    def assess(self, claim):
        return {"naive_bayes_result": None, "structured_model_result": None}


def load_health_model(directory):
    path = Path(directory) / "metrics.json"
    try:
        metrics = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        metrics = {}
    dataset = metrics.get("dataset", {}) if isinstance(metrics, dict) else {}

    verified = (
        dataset.get("kind") == "real"
        and dataset.get("domain") == "indian_health_claims"
        and dataset.get("label_unit") == "claim"
        and dataset.get("source_url")
        and dataset.get("sha256")
    )
    if verified:
        pipeline = ClaimAssessmentPipeline.load(directory)
        pipeline.dataset_kind = "verified"  # type: ignore[attr-defined]
        return pipeline

    logger.warning("No documented Indian health claim model is configured; risk scores will be null.")
    return UnavailableHealthModel()
