"""Do not deploy unrelated/unverified models as Indian health-claim scorers."""
import json
import logging
from pathlib import Path

from ml.inference import ClaimAssessmentPipeline

logger = logging.getLogger(__name__)


class UnavailableHealthModel:
    def assess(self, claim):
        return {"naive_bayes_result": None, "structured_model_result": None}


def load_health_model(directory):
    path = Path(directory) / "metrics.json"
    if path.exists():
        metrics = json.loads(path.read_text(encoding="utf-8"))
        dataset = metrics.get("dataset", {})
        if (
            dataset.get("kind") == "real"
            and dataset.get("domain") == "indian_health_claims"
            and dataset.get("label_unit") == "claim"
            and dataset.get("source_url")
            and dataset.get("sha256")
        ):
            return ClaimAssessmentPipeline.load(directory)
    logger.warning("No documented Indian health claim model is configured; risk scores will be null.")
    return UnavailableHealthModel()
