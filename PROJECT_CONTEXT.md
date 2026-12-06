# Claim Fighter — Project Context & Build Spec

> This file is the single source of truth for this project. Read this fully before making any changes. If something here conflicts with code already in the repo, flag it instead of silently picking one.

> **BACKUP TRACK.** This repo is a private, solo, from-scratch build that exists as a fallback in case the team's main build is not finished in time. It is separate from the team repo. Do not assume any code exists here yet, and ignore any mention of teammates or other repos: build every component yourself in this repo, following this spec.

---

## 1. What this project is

An AI system that checks whether an insurance claim decision (approved or rejected) is actually fair and lawful under IRDAI regulations — and if not, helps build the case to appeal it. It is not just a claim-approval predictor; the differentiator is that every decision is grounded in real regulation text (via RAG), not just a model's probability score.

**One-line pitch:** "We built an AI that doesn't just predict if a claim should be approved — it checks that decision against actual insurance law, so nobody gets wrongly denied without a real reason."

---

## 2. Current status (update this section as things change)

| Component | Owner | Status |
|---|---|---|
| Frontend (minimal single-page UI calling the API) | Antigravity-assisted | 🔴 Not started |
| ML (risk scoring) | Antigravity-assisted | 🔴 Not started. Train on a public Kaggle insurance claim classification dataset (see Section 7) |
| RAG (retrieval) | Antigravity-assisted | 🔴 Not started. Source PDFs go in `rag/data/` |
| Agents (orchestration) | Antigravity-assisted | 🔴 Not started |
| Backend (FastAPI) | Antigravity-assisted | 🔴 Not started |
| RL | — | ❌ Cut from scope (see Section 6) |

**Deadline:** final evaluation is expected around Dec 10 to 12, 2026 (exact date unconfirmed). Scope is deliberately minimal so that an end-to-end working demo exists before it, rather than a feature-complete build that is unfinished. Decision point: around Dec 8 to 9, the owner decides whether this backup becomes the main submission.

---

## 3. Repo structure

```
(repo root)
├── ml/              # model training and risk scoring; dataset CSV in ml/data/
├── rag/             # PDF extraction, chunking, embeddings, retrieval; PDFs in rag/data/
├── agents/          # orchestration logic (simplified, see Section 6)
├── backend/         # FastAPI app, wires everything together
├── frontend/        # minimal single-page UI
├── CONTRACTS.md     # already exists: data shapes between components
└── PROJECT_CONTEXT.md   # this file
```

`rag/data/` and `ml/data/` already exist and contain the source IRDAI PDF and the dataset CSV. Create all other folders and files yourself.

Each component owns its own folder. Do not edit another component's folder unless explicitly asked to integrate — flag it instead and ask.

---

## 4. Data contracts (the shape everything agrees on)

```json
Claim input:   {"age": int, "sex": str, "bmi": float, "children": int, "smoker": str, "region": str, "description": str}
ML output:     {"risk_score": float}            // 0.0–1.0
RAG output:    {"clause_id": str, "clause_text": str}
Final output:  {"decision": str, "score": float, "clause": str, "reasoning": str}
```

The structured fields (`age` through `region`) mirror the columns of the ML dataset in `ml/data/`; `description` is the free-text claim situation or rejection reason, used only by RAG. **Check the real column names and types in the CSV before building ML. If they differ from the line above, update this section and `CONTRACTS.md` to match the dataset, never the other way round.**

If you change any of these shapes, update `CONTRACTS.md` in the same commit, and check whether `backend/` or `agents/` code consumes the old shape.

---

## 5. RAG pipeline — build order (this is the critical path right now)

1. **Extraction** — `pdfplumber`, pulls raw text from IRDAI PDFs in `rag/data/`.
2. **Hindi filtering** — many IRDAI circulars repeat content in English and Hindi. Filter to English-only using Unicode range detection (Devanagari: `\u0900-\u097F`) before chunking, not after — chunking first then filtering risks chunks with mixed/broken language content.
3. **Chunking** — split cleaned text into ~200–400 word pieces, ideally not mid-clause. Numbered regulation clauses should stay intact per chunk where possible.
4. **Embedding** — `sentence-transformers`, model `all-MiniLM-L6-v2` (English only — documented limitation, see Section 7).
5. **Vector storage** — FAISS, local, no external service needed.
6. **Retrieval** — given a claim's rejection reason as text, embed it, search FAISS, return top 2–3 matching chunks in the `RAG output` shape above.

**Definition of done for RAG:** a function `retrieve_clause(rejection_reason: str) -> dict` that returns a real, correct IRDAI clause for at least 5 manually-tested realistic rejection reasons.

---

## 5a. Tool interfaces (exact function signatures)

Each component exposes ONE clean entry-point function. The agent/orchestration layer calls these and nothing else. Do not rename these or change their return shape without updating `CONTRACTS.md`.

```python
# ml/score.py
def run_ml_score(claim: dict) -> dict:
    """Input: Claim input dict (Section 4). Returns {"risk_score": float}."""

# rag/retrieval.py
def retrieve_clause(rejection_reason: str) -> dict:
    """Input: plain-English rejection reason or claim description.
    Returns {"clause_id": str, "clause_text": str} for the best-matching IRDAI chunk."""

# agents/pipeline.py
def decide(claim: dict) -> dict:
    """Runs the full chain: run_ml_score -> retrieve_clause -> combine.
    Returns the Final output dict (Section 4)."""
```

**Default decision logic for `decide()`** (simple, explainable, adjustable; this is a starting point, not a verified rule):
- Low risk score (e.g. below 0.3): decision = "approve", clause = retrieved clause for reference.
- Medium/high risk score: decision = "flag for review", reasoning cites the retrieved clause text so a human can check whether the rejection ground is valid under the regulation.
- If retrieval returns nothing relevant: say so in `reasoning`; never invent a clause.

Threshold values are placeholders. Tune them against the ML model's actual score distribution once it is finished.

---

## 5b. Backend endpoint spec (FastAPI)

```
POST /submit-claim
  Request body:  Claim input (Section 4)
  Response body: Final output (Section 4)

GET /health
  Response: {"status": "ok"}
```

- `backend/main.py` imports `decide` from `agents/pipeline.py` and returns its result. No business logic lives in the backend itself.
- Validate the request body with a Pydantic model matching the Claim input shape; return a clear 422 on missing or wrong-typed fields.
- Enable CORS for the frontend's origin so the frontend can call the API.
- Build and test with a hardcoded response first, then swap in the real `decide()` once it exists.

---

## 5c. Test cases (how to verify RAG is actually correct)

A passing run is not "code executes without errors." RAG is correct only if retrieval returns the right clause. Check each case below by hand against the real IRDAI PDF and record the actual `clause_id` once confirmed.

| # | Input rejection reason | The retrieved clause should be about | Verified clause_id |
|---|---|---|---|
| 1 | "Claim rejected because patient did not disclose a pre-existing condition" | Non-disclosure, pre-existing disease, moratorium period | _fill in after checking_ |
| 2 | "Claim rejected due to missing documents" | Claims not to be rejected for want of documents | _fill in_ |
| 3 | "Claim rejected based on assumption that the treatment was not needed" | No repudiation on presumptions and conjecture; reasons must cite the policy | _fill in_ |
| 4 | "Claim rejected because of a delay in intimating the insurer" | Technical grounds such as delay in intimation | _fill in_ |
| 5 | "Cashless request not answered for several hours" | Cashless claim decision timelines | _fill in_ |

These topics are expectations written without reading the PDF. If the source document genuinely does not contain a topic, say so and replace that case with a topic the PDF does cover; do not force a bad match. Print the top 3 retrieved chunks per case, not only the top 1.

If a case fails, fix chunking or retrieval before moving on. Do not weaken the test. Never fill in a `clause_id` without opening the source PDF and confirming it.

---

## 6. Deliberate scope cuts (do not re-expand these without asking)

Given the compressed timeline, the following were cut. An agentic tool should NOT silently add these back in because they seem "more complete" — they were cut on purpose:

- **RL feedback loop** — fully cut. No reward logging, no policy update. If asked about it in eval: "logging infrastructure is a natural next step; the live learning loop was out of scope for this timeline."
- **Complex LangGraph branching** — cut. Agents is implemented as a straight-line function chain, NOT a full LangGraph graph with conditional routing:
  ```python
  score = run_ml(claim)
  clause = retrieve_clause(claim["description"])
  decision = combine(score, clause)
  ```
  This is an honest, explainable scope decision for a student timeline — not a shortcut to hide.
- **Multilingual embeddings** — not used. RAG currently processes English-only content from bilingual PDFs. Documented limitation, not a bug.

---

## 7. Known constraints and honest caveats (for the report/eval, not to silently "fix")

- No public, real, row-level dataset of actual approved/rejected claims with reasons exists (insurer data is confidential). ML model is trained on a public proxy classification dataset (e.g. Kaggle insurance claim datasets), not IRDAI-linked claim-decision data. RAG uses real IRDAI regulation text. These two data sources are intentionally separate — say this plainly if asked, it's a legitimate and defensible constraint every project in this space hits.
- Dataset labels: the common Kaggle insurance datasets are either (a) real medical-cost data with a `charges` column and no claim label, or (b) a derived variant where a claim label was layered on top of that data. If the CSV has no real claim label, derive a binary high-risk label (for example `charges` above the 75th percentile), say so in a code comment and in the report, and never describe it as real claim-decision data. The features are real; the label is derived.
- RAG accuracy on legal/regulatory text is the highest-risk, most-scrutinized part of the system. Any agentic tool working on this repo should prioritize retrieval correctness over speed or feature breadth here.

---

## 8. Git workflow

- Private repo, single owner, no collaborators. Work directly on `main`; no per-component branches or PRs are needed.
- Commit small, working increments — not one giant commit at the end. Commit message should describe the one thing that changed.
- Push regularly to `origin main`.
- Build order: RAG first (it is the highest-risk piece), then ML, then `agents/pipeline.py`, then the backend, then the frontend, then end-to-end testing.

---

## 9. Instructions for an agentic coding tool working on this repo

1. Read this file and `CONTRACTS.md` fully before writing code. Build components in the order given in Section 8, one per request, and stop after each so the owner can review.
2. Work inside one component folder at a time; don't touch others without being asked.
3. Do not silently re-add cut scope (Section 6) even if it seems like an improvement — ask first.
4. Prefer small, testable, committed increments over large unexplained rewrites.
5. If a function's input/output shape needs to change, update `CONTRACTS.md` in the same change and flag which other components consume it.
6. If stuck on a real constraint (Section 7), say so plainly rather than quietly fabricating a workaround (e.g. do not invent fake claim-decision data and present it as real).
7. When generating code, prefer readable, well-commented code over clever one-liners — the project owner needs to be able to explain every part of this in a live evaluation.
