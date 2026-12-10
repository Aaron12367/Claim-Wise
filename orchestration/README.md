# Orchestration (Phase 4)

LangGraph workflow that connects the existing Phase 2 ML models and Phase 3
IRDAI RAG pipeline into the claim decision flow described in `PROJECT
CONTEXT.md` / `CONTRACTS.md`.

This package is an integration layer only. It does not train models, build the
regulation index, scrape regulations, or reimplement ML/RAG logic.

## Workflow

```
START
  -> validate_input
       (valid)   -> run_ml -> route_claim
       (invalid) -------------------------> decide
  route_claim
       (rag_required=True)  -> run_rag -> decide
       (rag_required=False) ------------> decide
  decide -> END
```

| Node | Responsibility |
| --- | --- |
| `validate_input` | Checks `claim_id`, `claim_amount`, `diagnosis_code`, `policy_id`. |
| `run_ml` | Calls `ml.inference.ClaimAssessmentPipeline.assess`. |
| `route_claim` | Applies `WorkflowPolicy` to decide whether RAG is required. |
| `run_rag` | Calls `rag.pipeline.RagPipeline.assess` for flagged/uncertain claims. |
| `decide` | Produces `APPROVE`, `REJECT`, or `ESCALATE_FOR_APPEAL` plus reasoning. |

Conditional edges are implemented in `orchestration/nodes.py` and wired in
`orchestration/graph.py`. The shared state schema is
`orchestration/state.py::ClaimWorkflowState`.

## No invented thresholds

`CONTRACTS.md` leaves confidence thresholds, fraud thresholds, class labels, and
score scales **Pending**. Therefore `WorkflowPolicy()` has no numeric thresholds
and no labels. With the default policy:

- every claim is treated as uncertain and routed through RAG;
- the decision agent escalates rather than inventing an approve/reject rule.

A deployment must provide an explicitly reviewed policy, for example a JSON file
passed via `Settings.workflow_policy_path`:

```json
{
  "approval_labels": ["LOW_RISK"],
  "rejection_labels": ["HIGH_RISK"],
  "min_classification_confidence": 0.0,
  "max_risk_score_for_approval": 0.0,
  "max_fraud_score_for_approval": 0.0,
  "min_rejection_confidence": 0.0,
  "min_risk_score_for_rejection": 0.0,
  "min_fraud_score_for_rejection": 0.0
}
```

The values above are placeholders showing the shape only; they are **not**
approved policy. `WorkflowPolicy.from_mapping` rejects unknown keys and
overlapping approval/rejection labels so a typo cannot silently change routing.

Thresholds in `orchestration/tests` are test-only fixtures, not production
policy.

## Failure handling

- **Invalid input:** validation records `INVALID_CLAIM_INPUT`, skips ML/RAG, and
  escalates.
- **ML failure:** `run_ml` catches the exception, records
  `ML_ASSESSMENT_FAILED`, treats the claim as uncertain, and still runs RAG for
  context; the final verdict is escalation.
- **RAG failure:** `run_rag` records `RAG_RETRIEVAL_FAILED` and the final verdict
  is escalation.
- **No relevant information / `INSUFFICIENT_EVIDENCE`:** escalation. Retrieved
  passages are regulatory context, never proof of fraud or an automatic
  rejection.
- **Graph crash:** `ClaimWorkflowService` catches the exception, records
  `WORKFLOW_EXECUTION_FAILED`, and returns `ESCALATE_FOR_APPEAL`.

Reasoning strings cite the actual model outputs (classification, confidence,
risk score, fraud score) and, when RAG ran, retrieval/compliance status plus a
few source citations. `ClaimDecision.state` retains the full LangGraph state for
audit but is not returned by the API.

## API endpoints (additive)

The Phase 1 intake endpoint `POST /api/v1/claims` is unchanged and still performs
no assessment.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/claims/{claim_id}/assessment` | Run the workflow; returns the contract decision envelope. |
| `POST` | `/api/v1/claims/{claim_id}/reviews` | Record a human confirmation/override. |
| `GET` | `/api/v1/claims/{claim_id}/reviews` | List stored feedback for a claim. |

The intake schema does not collect `network_status`, `claim_history`, or
`policy_tenure`, which the existing ML models require. The assessment request
supplies them explicitly instead of changing the intake contract.

If ML artifacts or the RAG index are unavailable, the app still starts and the
assessment endpoint returns `503 SERVICE_UNAVAILABLE` rather than fabricating
scores.

## Human-review feedback

`orchestration/review.py` stores append-only records containing:

- original AI verdict and reasoning/assessment;
- reviewer action (`CONFIRM` / `OVERRIDE`) and verdict;
- whether the AI decision was overturned;
- optional notes and timestamp;
- `reward_signal = None` (no reward function has been approved).

`JsonlHumanReviewStore` persists to `orchestration/data/human_reviews.jsonl`
(gitignored). This data is intended for a future, separately approved routing
policy improvement process. **No RL algorithm, reward function, automatic
retraining, or policy update is implemented.**

## Running against real components

```powershell
python -m pip install -r orchestration/requirements.txt
python -m pip install -r ml/requirements.txt
python -m pip install -r rag/requirements.txt

# 1. Train Phase 2 models -> ml/artifacts/
# 2. Build the Phase 3 index -> rag/index/
# 3. Start the API; it loads both at startup.
python -m uvicorn backend.main:app --reload
```

Set `workflow_policy_path` to an approved policy file when one exists.

## Tests

```powershell
python -m pytest orchestration/tests -q
```

Coverage includes confident (skip RAG), flagged (RAG + reject), uncertain (RAG +
escalate), no-evidence, ML failure, RAG failure, invalid input, missing
features, default no-threshold policy, graph structure, human-review
persistence, and FastAPI integration.

## Known limitations

- Decisions are held in process memory; durable decision history is not
  implemented. Review feedback can be persisted via JSONL.
- The orchestration layer does not decide which thresholds are correct; that
  remains a contract/policy decision.
- RAG evidence is context, not a regulatory finding.
