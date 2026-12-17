# AI Claim Fighter -- Backend (Phase 1)

## Google sign-in (optional)

1. In Google Cloud Console create an OAuth client of type **Web application**.
   Configure Google Auth Platform branding/audience and consent; add test users
   if the app's testing configuration requires them. No Google API key, client
   secret or redirect URI is needed for this Google Identity Services popup flow.
2. Add the exact frontend authorized JavaScript origins:
   `http://localhost:5173` and `http://127.0.0.1:5173`.
3. Set `CLAIM_GOOGLE_CLIENT_ID` in your shell before starting the backend,
   or in a local, ignored root `.env` containing `CLAIM_GOOGLE_CLIENT_ID=your-client-id`.
   Use your own client ID; never put credentials in source code.
4. Install `python -m pip install -r requirements.txt` from the repository root.
   Start backend on `localhost:8000` and frontend on `localhost:5173`.
   Keep the hostname consistent for cookie sessions. If using `127.0.0.1`,
   use it for **both**, with `VITE_API_BASE_URL=http://127.0.0.1:8000`.
5. Open Profile → Google's standard sign-in button. Google supplies name,
   verified email and picture; these are upserted into `users`.

The frontend obtains the public client ID from `/api/v1/auth/config`; it does
not require a second frontend OAuth setting. This ID is necessarily visible
in the browser. Google ID tokens are verified on the backend, not retained.
Revocable opaque session cookies are HttpOnly, SameSite=Lax, expire in 7 days,
and have only their hashes stored in `auth_sessions`. Set
`CLAIM_SESSION_COOKIE_SECURE=true` for HTTPS deployments. Deploy frontend and
backend on the same site; arbitrary cross-site cookie deployments are outside
this minimal setup. Allow only trusted frontend origins in `CLAIM_CORS_ORIGINS`.

Signed-in submissions use the session's `user_id` (never a client-provided owner).
Their dashboard/history loads from `GET /api/v1/claims/mine`, restricted to that
user. Assessment/review endpoints hide owned claims from other users.
Guest submissions still work; existing anonymous claims are not silently
assigned to whichever user logs in next. Guest history remains browser-local.
The former manually entered local profile is not imported into Google profiles.

Manual acceptance test: sign in with your Google account, check name/photo,
submit and assess a claim, refresh, restart backend, then confirm `/auth/me`
and `/claims/mine` still return your records. Sign out and sign in with a
different account to check isolation. The automated auth tests mock only the
Google verifier; they do not constitute a real-account Google login test.

If Google reports **"The given origin is not allowed for the given client ID"**,
edit that same Web client in Google Auth Platform → Clients and add the exact
page origin under **Authorized JavaScript origins** (not redirect URIs).
Save, allow time for Google's configuration to propagate, then refresh Profile.
The development server uses a strict port so it cannot silently move to 5174
and break the authorized origin. If `/api/v1/auth/config` returns 404, an older
backend is probably still using port 8000: stop it and run the current app from
the repository root with `python -m uvicorn backend.main:app --reload --port 8000`.

## Persistent storage

The API now stores claims, assessments and human reviews in SQLite using
Python's `sqlite3`. By default the file is `data/claim_fighter.db`; set
`CLAIM_DATABASE_PATH` to override it. Validated uploads and extracted PDF text
are kept on disk under `data/uploads/` (override with `CLAIM_UPLOADS_DIR`).
SQLite contains metadata, references and assessment/review audit JSON, not PDF
bytes. Uploads and extracted text files stay on disk; workflow audit JSON may
also contain document evidence. The data directory is ignored by Git.
Tables and lookup indexes are created automatically when the app starts.

The existing endpoints retain their response shapes. A new process can
assess a previously submitted claim and retrieve its review history.
Signed-in dashboard and history read user-scoped records from SQLite through
the API. Guest history still uses browser localStorage.

FastAPI backend for claim intake. This phase implements **only** the API
boundary described in `PROJECT CONTEXT.md` and `CONTRACTS.md`: claim metadata
validation, supporting-document validation, structured responses, CORS, and
centralised error handling.

> **Phase 1 does not run Naive Bayes, Decision Tree/XGBoost, RAG, or
> LangGraph.** It does not produce predictions, risk/fraud scores, compliance
> findings, or claim verdicts. Response assessment fields are `null` to mean
> "not calculated". The service layer contains a clear extension point for the
> future assessment workflow.

## Project structure

```text
backend/
|-- main.py                     # FastAPI application factory and app instance
|-- api/
|   |-- router.py               # Aggregates versioned routes
|   |-- dependencies.py         # Settings and service dependencies
|   `-- routes/
|       |-- claims.py           # POST /api/v1/claims
|       `-- health.py           # GET /health
|-- core/
|   |-- config.py               # Environment-driven settings
|   |-- exceptions.py           # Domain/API exceptions
|   `-- error_handlers.py       # Centralised error envelope handlers
|-- domain/
|   `-- claim.py                # Framework-independent claim domain models
|-- repositories/
|   `-- claim_repository.py     # Repository protocol + in-memory implementation
|-- schemas/
|   |-- claim.py                # Claim request/response schemas
|   |-- common.py               # Success/error envelopes
|   `-- health.py               # Health response schema
|-- services/
|   `-- claim_service.py        # Intake validation and business logic
|-- tests/
|   |-- conftest.py
|   |-- test_health.py
|   `-- test_claims.py
|-- pytest.ini
`-- requirements.txt
```

## Requirements

- Python 3.11+
- Dependencies in `backend/requirements.txt`

## Install and run

Run these commands from the repository root (the folder containing
`backend/`, `ml/`, and `rag/`).

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Once running:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>
- Health check: <http://127.0.0.1:8000/health>

## API

### `GET /health`

Returns the standard success envelope. It does not call ML, RAG, or workflow
components.

```json
{
  "status": "success",
  "data": {
    "status": "ok",
    "service": "AI Claim Fighter API",
    "version": "0.1.0",
    "environment": "development",
    "timestamp": "2026-01-01T00:00:00Z"
  },
  "error": null
}
```

### `POST /api/v1/claims`

Accepts `multipart/form-data`:

| Form field | Type | Required | Notes |
| --- | --- | --- | --- |
| `claim_amount` | number | yes | Greater than zero, at most 2 decimal places, at most 12 significant digits. |
| `diagnosis_code` | string | yes | 1-32 characters, starts alphanumeric; letters, digits, `.`, `_`, `-` allowed (for example `A01.1`). |
| `policy_id` | string | yes | 1-64 characters, starts alphanumeric; letters, digits, `.`, `_`, `/`, `-` allowed. |
| `supporting_documents` | file(s) | yes (Phase 1 rule) | 1-5 files by default; PDF, JPEG, or PNG; 10 MB per file by default. |

Validation choices above are Phase 1 implementation decisions. `CONTRACTS.md`
marks the final upload formats, file types, and size limits as pending.

Successful response: **`201 Created`**

```json
{
  "status": "success",
  "data": {
    "claim_id": "claim-0123456789abcdef0123456789abcdef",
    "processing_status": "RECEIVED",
    "claim_amount": 25000.0,
    "diagnosis_code": "A01.1",
    "policy_id": "POLICY-EXAMPLE-001",
    "supporting_documents": [
      {
        "filename": "discharge_summary.pdf",
        "content_type": "application/pdf",
        "size_bytes": 48213
      }
    ],
    "submitted_at": "2026-01-01T00:00:00Z",
    "verdict": null,
    "reasoning": null,
    "assessment": {
      "initial_classification": null,
      "risk_score": null,
      "fraud_score": null,
      "compliance": null
    }
  },
  "error": null
}
```

`processing_status: "RECEIVED"` means the claim was validated and recorded. A
`null` verdict means no assessment has run; it is **not** an implicit approval
or rejection.

Example request (Windows PowerShell uses `curl.exe`):

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/claims" `
  -F "claim_amount=25000.00" `
  -F "diagnosis_code=A01.1" `
  -F "policy_id=POLICY-EXAMPLE-001" `
  -F "supporting_documents=@C:\path\to\discharge_summary.pdf"
```

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/claims" \
  -F "claim_amount=25000.00" \
  -F "diagnosis_code=A01.1" \
  -F "policy_id=POLICY-EXAMPLE-001" \
  -F "supporting_documents=@/path/to/discharge_summary.pdf"
```

## Error responses

All errors use the contract envelope:

```json
{
  "status": "error",
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Claim request validation failed.",
    "details": {
      "claim_amount": "Input should be greater than 0"
    }
  }
}
```

Implemented mappings:

| HTTP status | Error code | Meaning |
| --- | --- | --- |
| `400` | `INVALID_DOCUMENT` | Empty or otherwise invalid document. |
| `400` | `TOO_MANY_DOCUMENTS` | More than the configured maximum. |
| `400` | `FILE_UPLOAD_ERROR` | Upload could not be read. |
| `404` | `NOT_FOUND` | Unknown route. |
| `405` | `METHOD_NOT_ALLOWED` | Wrong HTTP method. |
| `413` | `DOCUMENT_TOO_LARGE` | Per-file size limit exceeded. |
| `415` | `UNSUPPORTED_DOCUMENT_TYPE` | Extension, MIME type, or magic bytes do not match an accepted type. |
| `422` | `VALIDATION_ERROR` | Missing or invalid claim/form data. |
| `500` | `INTERNAL_ERROR` | Unexpected server failure (details are not leaked). |

## Configuration

Settings are read from environment variables with the `CLAIM_` prefix. An
optional `.env` file in the current working directory is also read. List values
use JSON syntax.

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `CLAIM_APP_NAME` | `AI Claim Fighter API` | Swagger/OpenAPI title. |
| `CLAIM_APP_VERSION` | `0.1.0` | API version. |
| `CLAIM_ENVIRONMENT` | `development` | `development`, `test`, or `production`. |
| `CLAIM_DEBUG` | `false` | FastAPI debug mode. Keep `false` outside local development. |
| `CLAIM_API_V1_PREFIX` | `/api/v1` | Versioned route prefix. |
| `CLAIM_CORS_ORIGINS` | `["http://localhost:3000","http://localhost:5173"]` | Allowed browser origins; use `["*"]` only for local development. |
| `CLAIM_MAX_UPLOAD_SIZE_BYTES` | `10485760` | Per-document size limit (10 MiB). |
| `CLAIM_MIN_SUPPORTING_DOCUMENTS` | `1` | Minimum documents per claim. |
| `CLAIM_MAX_SUPPORTING_DOCUMENTS` | `5` | Maximum documents per claim. |
| `CLAIM_ALLOWED_UPLOAD_CONTENT_TYPES` | `["application/pdf","image/jpeg","image/png"]` | Accepted MIME types. |
| `CLAIM_ALLOWED_UPLOAD_EXTENSIONS` | `[".pdf",".jpg",".jpeg",".png"]` | Accepted filename extensions. |

Example:

```powershell
$env:CLAIM_CORS_ORIGINS='["http://localhost:3000","https://app.example.com"]'
$env:CLAIM_MAX_UPLOAD_SIZE_BYTES="5242880"
python -m uvicorn backend.main:app --reload
```

## Tests

```powershell
python -m pytest backend\tests -v
```

or, from inside `backend/`:

```powershell
cd backend
python -m pytest -v
```

The suite covers the health endpoint, Swagger/OpenAPI availability, CORS
preflight, successful claim submission, all required-field and format
validation, multi-file uploads, filename sanitisation, extension/MIME/magic-byte
checks, empty files, size limits, document-count limits, 404/405 handling, and
the internal-error envelope.

## Phase 1 limitations

- Claim records are stored **in memory** and are lost on restart. No database
  is configured.
- Uploaded document bytes are validated but **not persisted**; only metadata
  (filename, content type, size) is retained, plus bounded text extracted from
  PDFs (no OCR for images) so the assessment workflow can use what uploaded
  documents say. Durable file storage is still required for downloads.
- No ML models, RAG retrieval, LangGraph workflow, or final verdict is
  implemented. `verdict`, `reasoning`, and all assessment fields remain `null`.
- No authentication, authorisation, rate limiting, audit trail, or request-level
  total-size limit.
- Magic-byte checks are a basic type check, not malware scanning.
- Score scales, routing thresholds, compliance statuses, and decision rules
  remain pending as documented in `CONTRACTS.md`.

## Future integration points

- `backend/services/claim_service.py` -- `ClaimService.submit_claim()` is async
  and contains the extension point where the ML/RAG/LangGraph assessment can be
  invoked after intake validation.
- `backend/repositories/claim_repository.py` -- the `ClaimRepository` protocol
  can be backed by a database without changing the service or routes.
- `backend/domain/claim.py` -- extend `ClaimRecord` with real assessment results
  when those stages are implemented.
- `backend/schemas/claim.py` -- `ClaimAssessment` already reserves the contract
  fields (`initial_classification`, `risk_score`, `fraud_score`, `compliance`)
  for real values in a later phase.
