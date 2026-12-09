# ML Layer (Phase 2)

This package implements the two machine-learning components from
`CONTRACTS.md`:

| Component | Kind | Contract output |
| --- | --- | --- |
| `NaiveBayesModel` | TF-IDF + Multinomial Naive Bayes | `{"model": "naive_bayes", "classification": ..., "confidence": ...}` |
| `StructuredScoreModel` | Decision Tree **or** XGBoost (separate risk and fraud regressors) | `{"model": ..., "risk_score": ..., "fraud_score": ...}` |

The ML layer only produces model outputs. It does **not** produce a final
claim verdict, routing decision, compliance conclusion, or apply any
approval/rejection threshold. Those belong to the Phase 3 LangGraph workflow.

## Layout

```
ml/
├── config.py                  # DatasetConfig + TrainingConfig (all names configurable)
├── contracts.py               # Typed inputs/outputs; LangGraph-ready payloads
├── evaluation.py              # Classification and regression metrics
├── inference.py               # ClaimAssessmentPipeline (load artifacts + assess)
├── models/
│   ├── naive_bayes.py         # TF-IDF + MultinomialNB, save/load
│   └── structured.py          # Preprocessor + risk/fraud regressors, save/load
├── pipelines/
│   ├── data.py                # CSV loading, validation, train/test split
│   ├── train.py               # Training CLI + metrics.json
│   ├── evaluate.py            # Evaluate saved artifacts on labelled CSV
│   └── predict.py             # Predict for one claim or a JSON list
├── preprocessing/
│   ├── text.py                # Combine text columns, skip missing values
│   └── structured.py          # Numeric imputation + one-hot encoding
└── tests/                     # pytest suite (synthetic data only)
```

## Dataset schema

Training reads a CSV with these default columns:

| Column | Role |
| --- | --- |
| `claim_text` | Text feature for Naive Bayes |
| `diagnosis_code` | Additional text feature |
| `claim_amount` | Numeric structured feature |
| `network_status` | Categorical structured feature (`in_network` / `out_of_network` / …) |
| `claim_history` | Numeric structured feature |
| `policy_tenure` | Numeric structured feature |
| `initial_label` | Naive Bayes class label |
| `risk_score` | Risk regression target |
| `fraud_score` | Fraud regression target |

Every column name, feature list, and target is configurable through
`DatasetConfig` and the CLI flags. No label names, score scales, or thresholds
are hard-coded.

Data handling rules:

- Rows with a missing/invalid `initial_label`, `risk_score`, or `fraud_score`
  are dropped and counted in `metrics.json` (`dataset.dropped_rows`).
- Missing structured feature values are imputed from the training split
  (median for numeric, most-frequent for categorical).
- Unknown categories at prediction time are encoded as zero rows.
- Missing/empty text is treated as an empty string; no text is invented.

## Usage

Install dependencies:

```powershell
python -m pip install -r ml/requirements.txt
```

Run the test suite (synthetic fixtures only):

```powershell
python -m pytest ml/tests -q
```

Train both model families from a labelled CSV:

```powershell
python -m ml.pipelines.train `
  --dataset path\to\claims.csv `
  --output-dir ml\artifacts `
  --dataset-kind real `
  --structured-model decision_tree `
  --test-size 0.2 `
  --random-state 42
```

Use `--structured-model xgboost` for the XGBoost backend. `--dataset-kind`
(`real`, `synthetic`, `unknown`) is written to `metrics.json` so provenance is
never ambiguous.

Artifacts written to `--output-dir`:

- `naive_bayes.joblib`
- `structured_model.joblib`
- `metrics.json` (dataset summary, split, metrics, config, library versions)

Evaluate saved artifacts on a labelled CSV (use a held-out dataset for an
unbiased estimate):

```powershell
python -m ml.pipelines.evaluate `
  --model-dir ml\artifacts `
  --dataset path\to\held_out.csv `
  --dataset-kind real
```

The evaluation CLI enforces a Naive Bayes accuracy gate of **0.88** by default
and exits with code 1 if the supplied dataset scores below it. Adjust it with
`--min-accuracy` or disable it with `--min-accuracy 0`. Passing the gate only
shows that the model met the target *on that dataset*; it is not proof of
real-world accuracy. There is no gate for the structured models because they
are regressors (R²/MAE), not classifiers.

Predict for one claim:

```powershell
python -m ml.pipelines.predict `
  --model-dir ml\artifacts `
  --input-file claim.json
```

`claim.json`:

```json
{
  "claim_amount": 25000.0,
  "network_status": "out_of_network",
  "claim_history": 3,
  "policy_tenure": 18,
  "claim_text": "repeat admission high cost duplicate documents",
  "diagnosis_code": "A01.1"
}
```

The output contains only:

```json
{
  "naive_bayes": {"model": "naive_bayes", "classification": "...", "confidence": 0.0},
  "structured": {"model": "decision_tree", "risk_score": 0.0, "fraud_score": 0.0}
}
```

## LangGraph integration

`ClaimAssessmentPipeline` is the intended Phase 3 entry point:

```python
from ml.inference import ClaimAssessmentPipeline

pipeline = ClaimAssessmentPipeline.load("ml/artifacts")
assessment = pipeline.assess(claim_dict)

state_update = assessment.to_workflow_state_fields()
# {
#   "naive_bayes_result": {...},
#   "structured_model_result": {...},
# }
```

Load the pipeline once at application startup; both models and their
preprocessors are persisted in the joblib bundles.

## Measured results (synthetic data only)

These numbers come from a deterministic **synthetic** dataset generated by
`ml/tests/synthetic.py` (400 rows, 300/100 train/test split, seed 42). They
verify the pipeline works; they are **not** evidence of real-world accuracy and
must not be quoted as such.

| Component | Metric | Value |
| --- | --- | --- |
| Naive Bayes | accuracy | 0.99 |
| Naive Bayes | macro F1 | 0.99 |
| Naive Bayes | log loss | 0.0145 |
| Decision Tree (depth 5) | risk MAE / RMSE / R² | 0.0477 / 0.0659 / 0.806 |
| Decision Tree (depth 5) | fraud MAE / RMSE / R² | 0.0411 / 0.0614 / 0.877 |
| XGBoost (60 trees, depth 3) | risk MAE / RMSE / R² | 0.0419 / 0.0575 / 0.852 |
| XGBoost (60 trees, depth 3) | fraud MAE / RMSE / R² | 0.0389 / 0.0517 / 0.912 |

The synthetic text templates are highly separable, so the Naive Bayes scores
are inflated by construction. A sanity check replacing the label-revealing
words with neutral text drops accuracy to ~0.58, and shuffling the structured
training targets pushes R² below zero. Treat the numbers as pipeline
verification only.

The evaluation CLI's default 0.88 accuracy gate is an acceptance guardrail for
real held-out data; it does not turn synthetic results into real-world
evidence.

## Dataset availability

No suitable row-level claim dataset was found locally or publicly. The IRDAI
sample-data page publishes aggregate claim tables and transaction-level formats
(F15A/F15B/F15C) but no ready dataset with the four contract features plus
initial-class, risk, and fraud targets. `ml/data/insurance.csv` is the Kaggle
medical-cost dataset and cannot train these models.

Because of that, the training pipeline requires an explicit `--dataset`; there
is no built-in real dataset and no synthetic fallback in production code.
Synthetic data exists only in `ml/tests/synthetic.py` and is labelled
`synthetic` in every artifact/metadata file.

## Limitations and pending contract decisions

- Class labels, score scale, and routing thresholds are still pending in
  `CONTRACTS.md`. The code is label/scale agnostic; do not assume a 0–1 scale
  for a future dataset.
- Risk and fraud targets are required for supervised training. If the business
  only has binary fraud labels, targets must be derived outside this layer
  using a documented, approved rule — not invented here.
- Metrics are only valid for the dataset supplied; training-set evaluation is
  optimistic.
- No model calibration, drift monitoring, or fairness analysis is implemented
  in Phase 2.
- The structured models are regressors; their outputs are model scores, not
  probabilities, unless the training targets happen to be probabilities.
