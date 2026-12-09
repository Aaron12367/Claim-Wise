"""Deterministic synthetic claim data for tests.

THIS IS SYNTHETIC DATA. It is not real claim data, not IRDAI data, and must not
be used to claim real-world model accuracy. It exists only to exercise the ML
pipeline deterministically.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LABELS = ("LOW_RISK", "HIGH_RISK")

_LOW_RISK_TEXT = (
    "routine follow up stable condition standard treatment no complications",
    "outpatient consultation minor diagnosis standard procedure low cost",
    "network hospital pre approved treatment uncomplicated recovery",
)
_HIGH_RISK_TEXT = (
    "repeat admission high cost duplicate documents out of network prolonged stay",
    "multiple claims same diagnosis conflicting documents high amount",
    "emergency admission complications unusual billing repeated procedure",
)
_DIAGNOSIS_CODES = ("A01.1", "E11.9", "I10", "J45.9", "M54.5", "K21.9", "N39.0")


def make_synthetic_claim_frame(
    n_rows: int = 240,
    random_state: int = 42,
) -> pd.DataFrame:
    """Create a labelled synthetic dataset matching the default schema."""
    if n_rows < 20:
        raise ValueError("n_rows must be at least 20 for a useful test split")

    rng = np.random.default_rng(random_state)

    network_status = rng.choice(
        ["in_network", "out_of_network"],
        size=n_rows,
        p=[0.65, 0.35],
    )
    claim_amount = np.round(rng.lognormal(mean=10.2, sigma=0.55, size=n_rows), 2)
    claim_history = rng.poisson(1.5, size=n_rows).astype(float)
    policy_tenure = rng.integers(1, 120, size=n_rows).astype(float)

    amount_norm = (claim_amount - claim_amount.min()) / (
        claim_amount.max() - claim_amount.min()
    )
    history_norm = claim_history / max(claim_history.max(), 1.0)

    risk_score = np.clip(
        0.10
        + 0.42 * amount_norm
        + 0.27 * (network_status == "out_of_network")
        + 0.16 * history_norm
        + rng.normal(0.0, 0.04, size=n_rows),
        0.0,
        1.0,
    )
    fraud_score = np.clip(
        0.05
        + 0.36 * (network_status == "out_of_network")
        + 0.24 * amount_norm
        + 0.22 * history_norm
        + rng.normal(0.0, 0.04, size=n_rows),
        0.0,
        1.0,
    )

    threshold = float(np.median(risk_score))
    labels = np.where(risk_score >= threshold, "HIGH_RISK", "LOW_RISK")

    claim_text: list[str] = []
    diagnosis_code: list[str | None] = []
    for label in labels:
        templates = _HIGH_RISK_TEXT if label == "HIGH_RISK" else _LOW_RISK_TEXT
        text = str(rng.choice(templates))
        # Add harmless variation so the test corpus is not only exact templates.
        text = f"{text} record {int(rng.integers(1, 50))}"
        claim_text.append(text)
        diagnosis_code.append(
            None if rng.random() < 0.03 else str(rng.choice(_DIAGNOSIS_CODES))
        )

    frame = pd.DataFrame(
        {
            "claim_text": claim_text,
            "diagnosis_code": diagnosis_code,
            "initial_label": labels,
            "claim_amount": claim_amount,
            "network_status": network_status,
            "claim_history": claim_history,
            "policy_tenure": policy_tenure,
            "risk_score": risk_score,
            "fraud_score": fraud_score,
        }
    )

    # Simulate realistic missing feature values; targets remain present.
    for column in ("claim_amount", "claim_history", "policy_tenure"):
        mask = rng.random(n_rows) < 0.05
        frame.loc[mask, column] = np.nan

    network_mask = rng.random(n_rows) < 0.03
    frame.loc[network_mask, "network_status"] = None

    text_mask = rng.random(n_rows) < 0.03
    frame.loc[text_mask, "claim_text"] = None

    return frame
