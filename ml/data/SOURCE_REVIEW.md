# Health-claim training data review

Reviewed 17 December 2026. Supervised **Indian claim-fraud** training has **not** been completed (no verified real Indian claim-level fraud dataset with documented labels was obtained).

**Completed (real, health-only):** trained a health-insurance cost-risk model on Kaggle Medical Cost Personal dataset (`ml/data/insurance.csv`, 1338 real rows, 0 synthetic rows, no vehicle fields). Labels/targets are deterministically derived from real charges (median split + normalized charges). `fraud_score` is null (no real fraud label). Metrics: `ml/artifacts/metrics.json`. This is a risk signal only — not fraud adjudication and not an Indian claim-fraud model.

| Source | Finding | Training decision |
| --- | --- | --- |
| [IndiaClaimGuard / ClaimCourt](https://github.com/AniketAslaliya/claimcourt-dataset) | Author README explicitly says synthetic and includes generation scripts. | Excluded. |
| [NHIS claims](https://www.kaggle.com/datasets/bonifacechosen/nhis-healthcare-claims-and-fraud-dataset) | Data card describes a combination of real and simulated records; a verified real-only partition was not established. | Excluded under the no-synthetic requirement. |
| [Indian Health Insurance Claims Analysis](https://www.kaggle.com/datasets/shubham001official/indian-health-insurance-claims-analysis) | Advertised target is total claim amount; source insurer and independently verified fraud labels were not established. | Not a verified fraud-training source. |
| [Healthcare Provider Fraud Detection Analysis](https://www.kaggle.com/datasets/rohitrox/healthcare-provider-fraud-detection-analysis) | Target is potentially fraudulent providers, not individual fraudulent claims; original data/label provenance not established. | Do not relabel providers as fraudulent individual claims. |
| [CAS health-insurance fraud research](https://variancejournal.org/article/136853) / [author repository](https://github.com/RohanYashraj/CAS-Project-Health-Insurance-Fraud-Detection) | Research reports 109,193 claims with fraud labels. Repository README states proprietary and requests permission from authors. | Strong lead; obtain authorized dataset access before training. |
| [Health Insurance Claims, Zenodo](https://zenodo.org/records/13289814) | Public spreadsheet, CC BY 4.0; metadata does not establish real insurer origin, geography, or how labels were obtained. | Provenance unresolved; not certified real merely because downloadable. |
| [OIG LEIE](https://oig.hhs.gov/exclusions/exclusions_list.asp) with CMS billing | Official real US healthcare sources. LEIE lists excluded individuals/entities; it is not a claim-level fraud target. | Suitable for a separately scoped US provider-exclusion study, not the current Indian claim scorer. |

## Existing ML implementation

- `ml/pipelines/train.py` implements training and joblib serialization.
- `ml/inference.py` implements loading and prediction.
- `ml/readiness.py` returns unavailable outputs until documented real Indian
  claim-level artifacts are configured.
- `ml/data/insurance.csv` is medical-cost data, not labelled claim fraud data.
- The existing training interface expects classification plus risk/fraud targets.
  A real binary fraud dataset needs a classifier/probability-based adaptation;
  separate numeric risk targets must not be invented to satisfy this interface.

## Required to unblock

Obtain authorized, de-identified health-claim records with documented fraud
outcomes and pre-decision features, including source and reuse permission.
Then adapt the feature/target mapping, split by patient/provider where
identifiers permit, train without synthetic oversampling, report held-out
precision/recall and PR-AUC, serialize, reload, and verify actual endpoint
predictions. No accuracy or prediction claim is made by this review.
