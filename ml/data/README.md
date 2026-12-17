# `ml/data`

- `insurance.csv` — real Kaggle medical cost personal dataset (`age, sex, bmi, children, smoker, region, charges`). Source: https://www.kaggle.com/datasets/mirichoi0218/insurance. Health-insurance related (medical costs), no vehicle fields.
- `insurance_ml_training.csv` — training file derived **only** from `insurance.csv` (no synthetic rows). Adds deterministic fields: `initial_label` (high/standard by real median charges), `risk_score` (charges/max(charges), real-derived), and text fields for the NB input. No fraud label is fabricated (`fraud_score` is not present).

## Trained model (real data)

Artifacts: `ml/artifacts/naive_bayes.joblib`, `ml/artifacts/structured_model.joblib`, `ml/artifacts/metrics.json`.

- Task: health-insurance cost-risk signal (not claim fraud, not Indian claim adjudication).
- Data: 1338 real rows, 0 synthetic rows. Stratified 80/20 split.
- Metrics (held-out test, real data): NB accuracy 0.892, macro F1 0.892; risk regressor MAE 0.0008 / R2 0.9999 (risk target is normalized charges; charges is an input feature — this measures fit to that real-derived target, not fraud detection).
- `fraud_score` is `null` because no real fraud label exists in this dataset.
- Limitation: this is **not** a verified Indian health-claim fraud model. The runtime wrapper maps `claim_amount -> charges` as a best-effort proxy; missing demographic fields are imputed. Use outputs as a risk signal only; IRDAI evidence + human review decide the claim.

Reproduce:
```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPATH='.'; python ml/scripts_train_real.py
```

No synthetic dataset files are used for live predictions. Small in-memory fixtures in `ml/tests/` are unit-test-only.
