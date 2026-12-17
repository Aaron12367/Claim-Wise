# `ml/data`

`insurance.csv` in this directory is the public Kaggle **medical cost**
dataset (`age, sex, bmi, children, smoker, region, charges`).

It is **not** a claim dataset and is **not** used by the Phase 2 ML models. It
has none of the required features (`claim_amount`, `network_status`,
`claim_history`, `policy_tenure`), no `initial_label`, and no `risk_score` /
`fraud_score` targets.

The training pipeline requires an explicit `--dataset` path; no default
dataset is assumed. If a real claim dataset becomes available, point
`python -m ml.pipelines.train --dataset <path>` at it and pass
`--dataset-kind real`. Use `--text-columns`, `--numeric-features`,
`--categorical-features`, `--label-column`, `--risk-column`, and
`--fraud-column` if its column names differ from the defaults.

No synthetic dataset files are created or used for live predictions. Small
in-memory fixtures generated in code under `ml/tests/` exist only to exercise
training/inference functions in unit tests and are never treated as real
claim data or loaded at runtime.
