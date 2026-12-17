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

Synthetic fixtures for tests live in `ml/tests/synthetic.py` and are never
treated as real claim data.

## `indian_health_synthetic_demo.csv` (synthetic demo only)

This 400-row CSV (copied from the previously generated local synthetic
training file) exists only to exercise the training/inference pipeline
end-to-end: Naive Bayes text classification and Decision Tree structured
risk/fraud regression. Its `initial_label`, `risk_score`, and `fraud_score`
targets are formula-generated demo targets — they are **not** adjudicated
Indian health-claim outcomes and must not be reported as real-world accuracy.

It is intentionally **not** loaded by the runtime workflow:
`ml/readiness.py` only loads artifacts whose `metrics.json` documents a real,
claim-level Indian health dataset. Train a demo into a scratch directory with:

```powershell
python -m ml.pipelines.train --dataset ml/data/indian_health_synthetic_demo.csv --dataset-kind synthetic --output-dir <scratch-dir>
```
