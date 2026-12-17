# Health-insurance pipeline — implementation and audit (2026-12-17)

## Direction

Health insurance only, following `handover .md`. The handover's
auto-insurance training recommendation is superseded: vehicle features were
not converted into health features, and the old synthetic model artifacts are
**not** loaded as Indian health-claim scorers.

## What is implemented now

- **LangGraph pipeline** (`orchestration/graph.py`):
  validation → ML (optional) → routing → conditional RAG → decision.
- **Evidence-first health policy** (`orchestration/health_policy.py`) is the
  default runtime policy. For four supported rejection reasons it retrieves
  IRDAI passages and escalates only when a retrieved chunk contains the
  required rule **and** the supplied facts satisfy it:
  - `NON_DISCLOSURE` — 60-month moratorium / established fraud facts required.
  - `MISSING_DOCUMENTS` — insurer/TPA must collect hospital documents.
  - `NON_NETWORK` — reimbursement route for non-network hospitals.
  - `NO_POLICY_REFERENCE` — denial must cite specific policy terms.
  Anything else, missing facts, pre-October-2024 rejections, future dates, or
  missing evidence returns `INSUFFICIENT_INFO`. The default health policy never
  asserts `APPROVE` or `REJECT`; a model score alone never establishes fraud
  or lawfulness.
- **Fourth verdict everywhere:** `INSUFFICIENT_INFO` was added across backend
  enums/schemas, orchestration contracts, review validation, frontend types,
  labels/tones, dashboard/history/review-queue counts, and tests.
- **Frontend submission** now collects the rejection reason, rejection date,
  and conditional facts (continuous coverage months, established fraud,
  policy terms cited) instead of the old generic model-feature inputs.
  Legacy stored browser claims with old feature fields still render.
- **Action guidance:** the Decision Report now includes a verdict-tailored
  “What to do next” panel (`NextStepsPanel.tsx`). For an escalated wrongful-
  rejection ground it tells the policyholder to (1) seek reconsideration in
  writing from the insurer/TPA quoting the cited clause (with a reason-specific
  step), (2) lodge a grievance with the insurer’s Grievance Redressal Officer
  with a dated acknowledgement (circular paras 17/19), (3) escalate to the
  Insurance Ombudsman (CIO) after rejection/no reply in one month/unsatisfactory
  reply, within one year, or alternatively to IRDAI via Bima Bharosa, and
  (4) preserve all correspondence. For `INSUFFICIENT_INFO` it lists the missing
  facts to supply and the same written-request route. This is guidance only —
  nothing is filed automatically.
- **Reviewer feedback / narrow RL:** confirm/override now stores a reward
  (+1/−1). `ClaimWorkflowService` feeds it to a contextual UCB bandit
  (`orchestration/routing_feedback.py`) that chooses only the retrieval query
  strategy (focused vs expanded). It never updates verdicts or ML models, and
  repeated reviews of the same claim cannot amplify the reward. Bandit stats
  are in-memory; review records persist to JSONL.
- **ML readiness gate** (`ml/readiness.py`): the existing artifacts in
  `ml/artifacts` were trained on a local synthetic CSV whose targets are
  formula-generated. They are therefore not loaded at runtime; risk/fraud
  scores are `null` unless `metrics.json` documents a real, claim-level
  Indian health dataset (kind, domain, label unit, source URL, SHA-256).
  The ML training/inference code itself is retained and tested for a future
  verified dataset.

## Dataset search outcome (GitHub / Indian sources checked)

No publicly verified, claim-level Indian health dataset with adjudicated
fraud/appeal labels was found:

- GitHub `happyinsurance/india-health-insurance-claims` — insurer-level
  settlement/complaint aggregates (IRDAI filings), not claim-level labels.
- data.gov.in PMJAY resources — state-level non-admissible claim counts,
  not claim-level training rows with features/labels.
- GitHub health-fraud projects checked use the Kaggle provider dataset or
  payment-transfer fields; labels are provider-level or unrelated.
- Kaggle healthcare-provider fraud data — **potential provider fraud**, not
  individual claim fraud; original provenance is not established on its card
  (noted in IEEE 10223204). Not used.
- Better-documented alternative is US CMS provider data joined to OIG LEIE
  exclusions: a **US provider-level exclusion proxy**, not Indian claim
  legality. Not substituted into this Indian claim workflow.

The only training data in the repo is synthetic demo data (400 rows),
available at `ml/data/indian_health_synthetic_demo.csv` (originally generated
as `ml/artifacts/local_synthetic_training.csv`), used by ML tests to exercise
Naive Bayes + Decision Tree/XGBoost code. It is for pipeline testing only and
is **not** evidence of Indian claim accuracy. No real dataset was fabricated
or mislabelled.

## Verification (executed)

- Python: `pytest backend/tests ml/tests rag/tests orchestration/tests -q`
  — **142 passed**.
- Frontend: `npm test` — **45 passed**; `npm run build` — succeeds.
  User-facing views no longer show algorithm/model internals: the AI Analysis
  page, score cards, verdict codes, citation chunk IDs/match scores, reward
  notes, and error codes were removed; decision reasoning is sanitized to
  plain language.
  The “What to do next” panel was also verified live in the browser on the
  previously submitted claim (`claim-a49fecd9…`).
- ML demo training on `ml/data/indian_health_synthetic_demo.csv`
  (80/20 split, synthetic targets only): Naive Bayes accuracy 0.9875 /
  macro-F1 0.9875; Decision Tree risk R² 0.773 (MAE 0.053), fraud R² 0.894
  (MAE 0.047). These numbers describe the synthetic generator only.
- Live TestClient smoke test against the real IRDAI index
  (`rag/data/irdaihealth.pdf`, index `rag/index`): intake → assessment →
  citations → review all returned HTTP success:
  - `MISSING_DOCUMENTS` → `ESCALATE_FOR_APPEAL`, first chunk PDF page 24.
  - `NON_DISCLOSURE` (72 months, no established fraud) →
    `ESCALATE_FOR_APPEAL`, PDF page 23.
  - `NON_DISCLOSURE` (facts missing) → `INSUFFICIENT_INFO`, PDF page 23.
  - `OTHER` vague text → `INSUFFICIENT_INFO`.
  - `NO_POLICY_REFERENCE` (terms not cited) → `ESCALATE_FOR_APPEAL`, page 24.
  - `NON_NETWORK` → `ESCALATE_FOR_APPEAL`, PDF page 26.
  - ML scores were `null` in all cases (readiness gate).
  - A confirming review returned `reward_signal: 1.0` and updated the
    retrieval bandit snapshot (`MISSING_DOCUMENTS/focused`, mean reward 1.0).

Retrieval grounding was also checked directly: for each focused query, at
least one retrieved chunk contains the exact rule phrases the policy requires
before escalating.

## Remaining limitations / next steps

1. Supply a verified claim-level Indian health dataset (or explicitly approve
   a separate US provider-level research module) before enabling ML scores.
2. Persist/rebuild bandit statistics from the JSONL review log on restart.
3. Add claim list/detail APIs if browser-local history should be replaced;
   currently claims/repositories are in-memory/backend-local by design.
4. The bounded rule policy covers four rejection reasons against one IRDAI
   circular; broader policy wording, exclusions, waiting periods, and
   pre-October-2024 rules need additional sources and human legal review.
5. `CONTRACTS.md` and `PROJECT_CONTEXT.md` were already deleted in the working
   tree before this work and were left untouched.
