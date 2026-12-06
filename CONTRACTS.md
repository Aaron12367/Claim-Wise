# CONTRACTS — data shapes between components

Every component accepts and returns exactly these shapes. If a shape changes, update this file in the same commit and check every caller.

## Claim input (frontend -> backend -> agents)

```json
{
  "age": 45,
  "sex": "female",
  "bmi": 27.5,
  "children": 2,
  "smoker": "no",
  "region": "southwest",
  "description": "Claim rejected because the patient did not disclose a pre-existing condition"
}
```

- `age` to `region` mirror the columns of the dataset in `ml/data/`. Check the real column names and types in the CSV; if they differ, update this file and PROJECT_CONTEXT.md Section 4 to match the dataset.
- `description` is free text, used only by RAG.

## ML output (`run_ml_score` in `ml/score.py`)

```json
{"risk_score": 0.0}
```
A float from 0.0 (low risk) to 1.0 (high risk).

## RAG output (`retrieve_clause` in `rag/retrieval.py`)

```json
{"clause_id": "string", "clause_text": "string"}
```
`clause_id` must come from the real source document, never invented. If the source has no usable id, use the chunk number and say so.

## Final output (`decide` in `agents/pipeline.py`, returned by `POST /submit-claim`)

```json
{"decision": "approve | flag for review", "score": 0.0, "clause": "string", "reasoning": "string"}
```
