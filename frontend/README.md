# AI Claim Fighter — Frontend (Phase 5)

React + TypeScript single-page app for AI Claim Fighter. The frontend performs
**no** claim scoring or verdict logic: it submits data to the existing FastAPI
services and renders exactly what they return.

## Stack

- Vite 7 + React 19 + TypeScript 5.9
- React Router 7
- Vitest 3 + Testing Library + jsdom
- Plain CSS (no UI framework)

## Pages

| Route | Purpose |
| --- | --- |
| `/` | Dashboard: backend health, verdict counts, recent claims, workflow overview |
| `/claims/new` | Claim intake, document validation, then automatic assessment |
| `/claims/:claimId` | Assessment result: verdict, reasoning, model scores, IRDAI evidence, retry |
| `/history` | Searchable/filterable claim history from this browser |
| `/claims/:claimId/review` | Human review form and recorded review list |
| `*` | Not-found page |

The dashboard and history pages read **browser-local snapshots of real API
responses**. The backend currently exposes intake, assessment, and review
endpoints but no claim list/detail endpoint (see `CONTRACTS.md`). No claim rows,
verdicts, or scores are fabricated. Another browser or device will not see
these records, and clearing site data removes them.

## Run locally

Prerequisites: Node.js 20+ and npm. The backend must run from the repository
root so it can load `ml/artifacts/` and `rag/index/`.

```powershell
# Terminal 1 — backend
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. CORS for this origin is already configured in the
backend defaults.

### Environment

Create a local `frontend/.env.local` containing `VITE_API_BASE_URL=http://localhost:8000` if the backend is not on
`http://localhost:8000`:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

`VITE_API_BASE_URL` is a backend origin only — do not append `/api/v1`. Vite
restarts or reloads when env files change.

### Assessment prerequisites

`POST /claims` always works. `POST /claims/{id}/assessment` returns **503**
unless the backend can load:

- trained ML artifacts in `ml/artifacts/` (`naive_bayes.joblib`,
  `structured_model.joblib`), and
- the RAG index in `rag/index/`.

The default `WorkflowPolicy` has no thresholds, so every claim is assessed and
escalated unless an explicitly reviewed policy file is supplied through
`CLAIM_WORKFLOW_POLICY_PATH`. The UI displays the backend's 503/error message
and lets the user retry; it never substitutes a verdict.

The submit form collects assessment-only features (`network_status`,
`claim_history`, `policy_tenure`, optional `claim_text`) because the assessment
endpoint requires them. They are sent only to
`POST /claims/{id}/assessment`; the intake contract is unchanged.

## API integrations

All calls use the envelope from `CONTRACTS.md` Section 3.3:
`{status: "success", data, error: null}` or
`{status: "error", data: null, error: {code, message, details}}`.

| UI action | Endpoint |
| --- | --- |
| Backend health badge | `GET /health` |
| Submit claim + documents | `POST /api/v1/claims` (multipart/form-data) |
| Run assessment | `POST /api/v1/claims/{claim_id}/assessment` (JSON) |
| Submit human review | `POST /api/v1/claims/{claim_id}/reviews` (JSON) |
| Load review records | `GET /api/v1/claims/{claim_id}/reviews` |

Error handling:

- Network failures surface as `NETWORK_ERROR` with a backend-unavailable hint.
- 422 validation details are mapped onto matching form fields where possible.
- 503 responses explain that the assessment workflow may not be configured.
- 409 review responses explain that the current backend process has no stored
  AI decision for that claim.
- Unexpected success payloads are rejected instead of being half-rendered.
- Aborted requests (navigation/unmount) do not show errors.

## Human review rules

The review page is enabled only when the claim has an assessment result in this
browser. It enforces the contract client-side and still surfaces backend errors:

- `CONFIRM` requires the reviewer verdict to equal the AI verdict.
- `OVERRIDE` requires a different verdict.
- `reward_signal` is always `null`; no RL update or automatic retraining runs.
- Reviews are append-only and recorded by the backend.

## Verification

```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

The suite covers the API client, validation, storage, and the main page flows:
submit success, validation errors, upload rejection, 503 assessment failure,
retry, all three verdicts, missing compliance evidence, history filters,
dashboard health, review CONFIRM/OVERRIDE, 409 conflict, and recorded-review
rendering.

## Project structure

```
frontend/
├── src/
│   ├── components/
│   │   ├── claims/     # verdict/status badges, scores, documents, compliance
│   │   ├── layout/     # app shell, navigation, icons
│   │   ├── review/     # review form and review list
│   │   └── ui/         # button, card, alert, field, spinner, empty state
│   ├── context/        # claim history provider
│   ├── lib/            # API client, types, validation, formatting, storage
│   ├── pages/          # dashboard, submit, results, history, review, 404
│   ├── styles/         # global responsive CSS
│   └── tests/          # Vitest + Testing Library suite
└── vite.config.ts
```

## Limitations

- No backend claim list/detail endpoint, so history is browser-local.
- No authentication or role enforcement; review access is UI-level only.
- Model scores are shown as returned. Their scale is defined by the model
  configuration; the UI does not assume a 0–1 probability.
- Retrieved IRDAI passages are evidence context, not proof of fraud or an
  automatic rejection basis.
- Upload limits mirror current backend defaults (5 files, 10 MB each,
  PDF/JPEG/PNG) and remain authoritative on the server.
