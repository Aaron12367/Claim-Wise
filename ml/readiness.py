"""Model readiness for the claim workflow.

Loads only a model trained on a documented real health-insurance dataset.
No synthetic data is used for live predictions. If no verified model is
available, the workflow receives null ML outputs and falls back to evidence
checks only.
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


class _MappedHealthModel:
    """Adapts real health-insurance model inputs to runtime claim fields."""

    def __init__(self, pipeline, note=""):
        self._pipeline = pipeline
        self.dataset_kind = pipeline.dataset_kind
        self.dataset_note = note

    def assess(self, claim):
        mapped = dict(claim)
        # Real model was trained on Kaggle insurance cost fields; map common claim amount.
        amount = mapped.get("claim_amount")
        if mapped.get("charges") is None and amount is not None:
            mapped["charges"] = amount
        if not mapped.get("claim_text"):
            parts = [str(mapped.get(k, "")) for k in ("diagnosis_code", "procedure_name", "rejection_reason")]
            mapped["claim_text"] = " ".join(p for p in parts if p and p != "None")
        if not mapped.get("diagnosis_code"):
            mapped["diagnosis_code"] = "UNKNOWN"
        result = self._pipeline.assess(mapped)
        fields = result.to_workflow_state_fields()
        fields["ml_model_note"] = self.dataset_note
        return fields


def load_health_model(directory):
    path = Path(directory) / "metrics.json"
    try:
        metrics = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError):
        metrics = {}
    dataset = metrics.get("dataset", {}) if isinstance(metrics, dict) else {}

    verified = (
        dataset.get("kind") == "real"
        and dataset.get("domain") in {"indian_health_claims", "health_insurance_cost"}
        and dataset.get("source_url")
        and dataset.get("sha256")
        and dataset.get("synthetic_rows", 0) == 0
    )
    if verified:
        pipeline = ClaimAssessmentPipeline.load(directory)
        pipeline.dataset_kind = str(dataset.get("domain") or "verified")
        return _MappedHealthModel(pipeline, note=str(dataset.get("note") or ""))

    logger.warning("No documented real health-insurance ML model is configured; ML outputs will be null.")
    return UnavailableHealthModel()
