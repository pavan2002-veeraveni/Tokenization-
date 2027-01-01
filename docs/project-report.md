# Tokenisation Assessment Platform — Complete Project Report

**Project:** Topic 1 — Implement Tokens in Code (Hands-On Assessment)  
**Repository:** [pavan2002-veeraveni/Tokenization-](https://github.com/pavan2002-veeraveni/Tokenization-) (`main` @ `5784ecd`)  
**Production Deployment:** [https://tokenization-blush.vercel.app](https://tokenization-blush.vercel.app) *(Vercel Services — Beta on all plans)*  
**Latest Verified GitHub Actions Run:** [Run #52077743811](https://github.com/pavan2002-veeraveni/Tokenization-/actions/runs/52077743811) *(10/10 jobs passed on `c4527f6`)*  
**Latest GitHub Release:** `build-21-c4527f6`  
**Report Date:** 2026-12-28

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Planning & Requirements Analysis](#2-planning--requirements-analysis)
3. [Architecture & System Design](#3-architecture--system-design)
4. [Implementation Details](#4-implementation-details)
5. [Execution Guide](#5-execution-guide)
6. [Testing & Verification Strategy](#6-testing--verification-strategy)
7. [Results & Reproduced Evidence](#7-results--reproduced-evidence)
8. [Rubric & Submission Checklist](#8-rubric--submission-checklist)
9. [Reflection, Known Limitations & Next Steps](#9-reflection-known-limitations--next-steps)

---

## 1. Executive Summary

The **Tokenisation Assessment Platform** is a full-stack modular monolith built to satisfy every requirement of the **Topic 1 — Implement Tokens in Code** hands-on assessment (`100` core marks + `5` bonus marks for the Stretch Task). It treats tokens as the unit of currency for every LLM request: counting them locally across three BPE encodings before any call, estimating USD cost via exact `Decimal` arithmetic against a versioned fixture price table, truncating safely on token boundaries with strict Unicode validation, splitting a deterministic 50,000-word fixture into overlapping token-bounded chunks, and quantifying character-vs-token divergence across English, Python source code, and Hindi (Devanagari).

Every core algorithm lives in a framework-independent Python service module (`backend/app/services/`) shared identically by:
- A starter-compatible facade ([`backend/tokens.py`](../backend/tokens.py))
- A first-class CLI (`python -m app.cli`)
- A versioned FastAPI HTTP API (`/api/v1/*`)
- A React 19 + TypeScript + Vite + Recharts dashboard (`frontend/`)
- An automated offline `pytest` suite (`46 passed, 1 warning`)

All five core tasks and the Stretch Task run **100% offline with zero API keys**. Optional live provider usage comparison reads `OPENAI_API_KEY` exclusively from backend environment variables and enforces pre-call budgets, per-call timeouts, capped exponential backoff retries on transient errors only, and strict response quarantine.

---

## 2. Planning & Requirements Analysis

### 2.1 Assessment Scope & Evaluation Rubric

| Criterion | Focus | Marks | How This System Addresses It |
| --- | --- | ---: | --- |
| Working code | End-to-end runnable scripts; reproducible outputs | 25 | Single-command CLI, starter `tokens.py`, FastAPI API, React UI, Docker Compose, live Vercel deploy |
| Correctness of core technique | Real `tiktoken` mechanism, not simulated/stubbed | 20 | Real BPE encode/decode across `o200k_base`, `cl100k_base`, `p50k_base`; `Decimal` pricing; round-trip boundary verification |
| Testing and evidence | Automated tests plus saved/pasted outputs | 15 | 46 offline pytest tests, verbatim output in README/docs, 12 artifacts in `traces/` |
| Robustness | Retries, timeouts, limits, invalid input handling | 15 | Typed error hierarchy, hard limits, timeouts, capped backoff for transient failures only, quarantine |
| Measurement | Numbers, not opinions | 10 | Token counts, chars/token, UTF-8 byte ratios, USD breakdowns, chunk stats, latency (`duration_ms`) |
| Traceability | Structured logs/traces of every model/tool call | 10 | Sanitized `TraceCollector` events stored in `traces` DB table and exported as JSON |
| Code quality | Clear naming, small functions, type hints, no secrets | 5 | Modular monolith, Pydantic v2 + strict TS, `scripts/secret_scan.py`, zero keys in source |
| **Stretch Task (bonus)** | Token-budgeted agent loop altering behavior | **+5** | `backend/app/services/agent_loop.py` + `traces/06_stretch_agent_loop.json` |

### 2.2 Core Functional Tasks

| Task | Marks | Core Requirement | Key Invariants |
| --- | ---: | --- | --- |
| **Task 1 — Count tokens locally** | 15 | `count_tokens()` with `tiktoken` for 3 encodings + optional API usage comparison | `o200k_base`, `cl100k_base`, `p50k_base`; pre-call budget enforced before any provider call |
| **Task 2 — Cost estimator** | 20 | USD estimate from input/output tokens and price table | Exact `Decimal` math; reject unknown models, negatives, bools, floats; labeled fixture prices |
| **Task 3 — Safe truncation** | 20 | Truncate on token boundaries, never mid-word bytes | `output_tokens <= max_tokens`; strict UTF-8 validity; round-trip trim loop |
| **Task 4 — Chunking** | 25 | Split 50k-word text into overlapping token-bounded chunks | `0 <= overlap < chunk_size`; fail fast above `max_chunks`; **every chunk `<= chunk_size`** |
| **Task 5 — Report** | 20 | Chart tokens vs chars for English, code, and non-Latin script; explain divergence | Fixed disclosed samples; interactive Recharts + static SVG + ASCII charts; 3-encoding matrix |

### 2.3 Mandatory Guardrails Planned Across Every Task

| Control | Design Requirement | Concrete Implementation |
| --- | --- | --- |
| **Step / loop limit** | Hard cap on iterations or chunk generation | `max_chunks=2000`, `max_loop_iterations=5000`, `max_steps` cap in `agent_loop.py` |
| **Timeout** | Per-call timeout preventing hung requests | `PROVIDER_TIMEOUT_SECONDS=10.0` passed to `httpx.Client(timeout=...)` |
| **Retry** | Capped exponential backoff on transient errors only | `min(base * 2**attempt, max_backoff)`, `PROVIDER_MAX_RETRIES=2`; only `429`/`5xx`/timeout/connection errors |
| **Token budget** | Refuse or truncate requests exceeding budget | `PROVIDER_MAX_INPUT_TOKENS_BUDGET=4000`, `MAX_TOKEN_BUDGET=200000`, `MAX_COST_TOKENS=100_000_000` |
| **Output validation** | Never return unvalidated model output | Strict JSON/int/non-bool/non-negative checks + `total_tokens == prompt_tokens + completion_tokens` quarantine |
| **Secret hygiene** | Keys from backend env vars only; never logged/persisted | `app/core/sanitization.py` redaction, `PERSIST_RAW_TEXT=false`, `scripts/secret_scan.py` in CI |

### 2.4 Key Architectural Decisions & Trade-offs

1. **Modular monolith over microservices:** Pure algorithms in `backend/app/services/` have zero HTTP/DB imports, enabling reuse across CLI, `tokens.py`, FastAPI, and `pytest` without network hops or duplicate code.
2. **Privacy by default (`PERSIST_RAW_TEXT=false`):** Only structural metadata (length, byte count, word count, 16-char SHA-256 prefix) is saved in the database. Raw documents and the 50,000-word fixture are never stored verbatim — trading full historical text replay for strong privacy hygiene and compact storage.
3. **Round-trip re-encode verification:** Both `safe_truncate.py` and `chunking.py` re-encode decoded text and trim if rare BPE boundary merges grow token counts. This costs minor CPU time and strictly guarantees token-cap invariants without ever slicing UTF-8 bytes.
4. **Explicitly labeled pricing fixtures (`2026-fixture-v1`):** `backend/app/config/pricing.json` clearly tags starter and comparison rates as fixtures (not live vendor billing quotes) and supports overrides via `PRICING_TABLE_PATH`.
5. **Single unified CI/CD workflow:** All CI verification, GHCR container publishing, staging/production webhook hooks, and GitHub Release packaging live in one readable file ([`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml)) gated by a single branch-protection check (`CI Status Gate`).
6. **Vercel Services for combined hosting:** Both the Vite SPA and FastAPI Python API deploy atomically in one Vercel project via [`vercel.json`](../vercel.json), keeping frontend API calls same-origin (`""`) in production without hardcoding backend hostnames.

---

## 3. Architecture & System Design

### 3.1 System Context Diagram

```mermaid
flowchart TB
  User["User / Assessor Browser"] -->|"HTTPS / JSON"| Frontend["React 19 + TypeScript + Vite SPA<br/>(Recharts, lucide-react)"]
  Frontend -->|"/api/v1/* (same-origin on Vercel)"| API["FastAPI Backend<br/>(backend/app/main.py)"]
  CLI["CLI Runner<br/>(python -m app.cli)"] --> Services
  Facade["Starter Facade<br/>(backend/tokens.py)"] --> Services

  subgraph Backend["Backend Modular Monolith (backend/app/)"]
    API --> Routes["api/routes.py + api/schemas.py"]
    Routes --> Orch["services/orchestrator.py"]
    Orch --> Services["Pure Task Services<br/>token_count · cost_estimate · safe_truncate<br/>chunking · divergence_report · agent_loop"]
    Services --> Core["core/<br/>config · errors · sanitization · tracing"]
    Services --> Provider["providers/openai_adapter.py<br/>(optional, timeout + backoff + quarantine)"]
    Orch --> DBRepo["db/repositories.py + SQLAlchemy 2.x"]
  end

  Provider -.->|"Only if OPENAI_API_KEY set<br/>& pre-call budget passes"| OpenAI["OpenAI Chat API"]
  DBRepo -->|"Alembic 0001_initial_schema"| DB["PostgreSQL 16 (Docker / CI)<br/>SQLite (local / Vercel /tmp)"]
```

### 3.2 Relational Data Model

Managed via Alembic ([`backend/alembic/versions/0001_initial_schema.py`](../backend/alembic/versions/0001_initial_schema.py)) using dialect-neutral SQLAlchemy 2.x column types:

```mermaid
erDiagram
  RUNS ||--o| TASK_RESULTS : "has one (CASCADE)"
  RUNS ||--o{ TRACES : "has ordered (CASCADE)"

  RUNS {
    string(36) id PK "UUID"
    string(64) task_type
    string(24) status "queued | running | succeeded | failed"
    datetime started_at
    datetime finished_at
    float duration_ms
    json input_summary "Sanitized metadata only"
    string(32) implementation_version
    string(64) encoding_name
    string(64) error_category
    text error_message
    datetime created_at
  }

  TASK_RESULTS {
    int id PK
    string(36) run_id FK, UK
    json result_json
    int token_count
    int character_count
    float duration_ms
    float estimated_cost_usd
    json config_snapshot
    datetime created_at
  }

  TRACES {
    int id PK
    string(36) run_id FK
    int sequence "UNIQUE(run_id, sequence)"
    datetime timestamp
    string(64) event_type
    string(128) component
    float duration_ms
    int retry_count
    int timeout_ms
    json budget_metadata
    json details "Recursively redacted"
  }
```

**Indexes:**
- `ix_runs_task_type_created_at` (`task_type`, `created_at`)
- `ix_runs_status` (`status`)
- `ix_runs_created_at` (`created_at`)
- `ix_task_results_run_id` (`run_id`)
- `ix_traces_run_id_sequence` (`run_id`, `sequence`) + unique constraint `uq_traces_run_id_sequence`

### 3.3 Request Lifecycle & API Surface (`/api/v1`)

Every task execution flows through `services/orchestrator.py`: creates a `runs` row (`running`), initializes a `TraceCollector`, invokes the pure task service, sanitizes all outputs and trace payloads via `core/sanitization.py`, writes `task_results` (on success) or `error_category`/`error_message` (on failure), commits `traces`, and returns a typed response or stable error envelope `{ "error": { "code", "category", "message", "retryable", "details" }, "run_id" }`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Root service metadata |
| `GET` | `/api/v1/health` | Status, DB connectivity & dialect, `provider_configured`, `persist_raw_text` |
| `GET` | `/api/v1/meta` | Supported encodings, hard limits, fixture pricing table, task CLI catalog |
| `POST` | `/api/v1/tasks/token-count` | Task 1 — local counts across up to 3 encodings + optional provider usage |
| `POST` | `/api/v1/tasks/cost-estimate` | Task 2 — validated USD estimate from fixture price table |
| `POST` | `/api/v1/tasks/safe-truncate` | Task 3 — token-boundary truncation + Unicode verification |
| `POST` | `/api/v1/tasks/chunk-text` | Task 4 — overlapping chunks (50,000-word fixture or custom text) |
| `POST` | `/api/v1/tasks/divergence-report` | Task 5 — reproducible measurements + cross-encoding matrix |
| `POST` | `/api/v1/tasks/agent-loop` | Stretch Task — token- and USD-budgeted agent loop |
| `GET` | `/api/v1/runs` | Paginated, filterable run history (`task_type`, `status`, `limit`, `offset`) |
| `GET` | `/api/v1/runs/{run_id}` | Full run detail, `result_json`, `config_snapshot`, ordered `traces` |
| `GET` | `/api/v1/runs/{run_id}/traces` | Ordered sanitized trace events for one run |
| `DELETE` | `/api/v1/runs/{run_id}` | Delete single run (cascades to `task_results` & `traces`) |
| `DELETE` | `/api/v1/runs?older_than_days=N` | Retention purge of runs older than `N` days |
| `GET` | `/api/v1/submission-status` | Live 7-item deliverable checklist + DB evidence counts + saved trace files |

---

## 4. Implementation Details

### 4.1 Technology Stack & Exact Pinned Dependencies

- **Backend ([`backend/requirements.txt`](../backend/requirements.txt)):** Python 3.10+ (verified locally on **3.13.15**, Vercel on **3.12**, CI on **3.13**), `fastapi==0.168.5`, `uvicorn==0.58.0`, `tiktoken==0.14.0`, `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `psycopg==3.3.11`, `psycopg-binary==3.3.11`, `httpx==0.29.0`, `pytest==9.2.0`.
- **Frontend ([`frontend/package.json`](../frontend/package.json) + `package-lock.json`):** React `19.1.1`, TypeScript `5.9.2`, Vite `7.1.4`, Recharts `3.1.2`, `lucide-react` `0.544.0`.
- **Database:** PostgreSQL 16 (`postgres:16-alpine` in Docker Compose & CI) and SQLite (zero-friction local dev, `pytest`, and ephemeral `/tmp` fallback on Vercel).

### 4.2 Repository Structure

```text
tokenization/
├── .github/
│   ├── dependabot.yml                 # Weekly pip, npm, docker, actions updates
│   └── workflows/ci-cd.yml            # Single unified 10-job CI/CD & Release pipeline
├── backend/
│   ├── alembic/versions/0001_initial_schema.py
│   ├── app/
│   │   ├── api/ (routes.py, schemas.py)
│   │   ├── config/pricing.json        # Versioned fixture table (2026-fixture-v1)
│   │   ├── core/ (config.py, errors.py, sanitization.py, tracing.py)
│   │   ├── db/ (base.py, models.py, repositories.py, session.py)
│   │   ├── providers/openai_adapter.py
│   │   ├── services/ (tokenizer, token_count, pricing, cost_estimate,
│   │   │              safe_truncate, chunking, divergence_report,
│   │   │              agent_loop, orchestrator)
│   │   ├── cli.py                     # First-class CLI (all tasks + purge-runs)
│   │   └── main.py                    # FastAPI app, lifespan init, CORS, error handlers
│   ├── scripts/generate_guardrail_evidence.py
│   ├── tests/                         # 9 pytest modules (46 tests)
│   ├── Dockerfile                     # Non-root Python 3.13 + pre-cached tiktoken
│   ├── requirements.txt               # Exact pins
│   └── tokens.py                      # Starter-compatible facade delegating to services
├── frontend/
│   ├── src/
│   │   ├── api/client.ts              # Typed fetch wrapper (same-origin in PROD)
│   │   ├── types/api.ts               # Mirrors backend Pydantic schemas
│   │   ├── components/                # OverviewChecklist, TaskPanels, RunHistory, TraceViewer
│   │   └── App.tsx                    # Sidebar nav, health bar, state management
│   ├── Dockerfile                     # Multi-stage Node 24 -> Nginx 1.27
│   ├── nginx.conf                     # SPA fallback + security headers
│   └── package.json                   # Exact pins
├── docs/                              # Architecture, API, CLI, DB, CI/CD, ops, this report
├── scripts/secret_scan.py             # Repository-wide secret-hygiene scanner
├── traces/                            # 12 saved sanitized JSON traces & SVG chart
├── docker-compose.yml                 # postgres + backend + frontend
├── vercel.json                        # Vercel Services (frontend Vite + backend FastAPI)
├── .vercelignore                      # Clean upload exclusions
├── .env.example                       # Safe config template (no real keys)
└── README.md                          # Setup, commands, verbatim pytest output, reflection
```

### 4.3 Core Infrastructure Modules

- **Configuration ([`backend/app/core/config.py`](../backend/app/core/config.py)):** Loads settings from environment variables via `pydantic-settings`. Hard limits default to `max_input_chars=500_000`, `max_input_bytes=1_000_000`, `max_token_budget=200_000`, `max_cost_tokens=100_000_000`, `max_chunk_size=16_384`, `max_chunks=2_000`, `max_loop_iterations=5_000`, `max_fixture_words=50_000`. Automatically detects `VERCEL` env var to set `TIKTOKEN_CACHE_DIR=/tmp/tiktoken-cache` and default SQLite to `sqlite:////tmp/tokenization_assessment.db`.
- **Error Hierarchy ([`backend/app/core/errors.py`](../backend/app/core/errors.py)):** Structured exceptions with HTTP status, stable `code`, `category`, and `retryable` flag: `ValidationError` (422, non-retryable), `BudgetExceededError` (400, non-retryable), `EncodingUnavailableError` (503, non-retryable), `ProviderNotConfiguredError` (400, non-retryable), `ProviderAuthError` (502, non-retryable), `ProviderResponseQuarantinedError` (502, non-retryable), `ProviderTransientError` (502, retryable), `ProviderTimeoutError` (504, retryable), and `NotFoundError` (404, non-retryable).
- **Sanitization ([`backend/app/core/sanitization.py`](../backend/app/core/sanitization.py)):** Recursively redacts keys matching sensitive substrings (`api_key`, `authorization`, `bearer`, `cookie`, `credential`, `password`, `secret`, `x-api-key`, `access_token`, `refresh_token`, `private_key`) — while explicitly exempting safe token-metric keys (`token_count`, `input_tokens`, `output_tokens`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `max_tokens`, `tokens`). Scrubs regex patterns (`sk-...`, `Bearer ...`, `gh[pousr]_...`, `AKIA...`, `api_key=...`) and provides `summarize_text_safely()` returning only counts + 16-char SHA-256 prefix.
- **Tracing (`backend/app/core/tracing.py`):** In-memory `TraceCollector` recording sequenced events (`sequence`, `timestamp`, `event_type`, `component`, `duration_ms`, `retry_count`, `timeout_ms`, `budget_metadata`, sanitized `details`).

### 4.4 Assessment Services & Starter Facade

- **Tokenizer (`tokenizer.py`):** Supports `o200k_base` (default), `cl100k_base`, and `p50k_base` using `tiktoken.get_encoding(...)` with `disallowed_special=()`. Rejects unknown encodings immediately with `ValidationError`.
- **Task 1 (`token_count.py`):** Computes local counts, char/byte/word ratios, up to 64 preview token IDs, and optional 3-encoding comparison. Checks `local_token_count <= max_input_tokens_budget` before invoking `openai_adapter.py`.
- **Task 2 (`pricing.py`, `cost_estimate.py`):** Validates the JSON pricing table schema and rates (no bool/negative/non-finite values). Calculates `(tokens * rate_per_1m) / 1_000_000` with Python `Decimal`, rounded to 8 decimal places. Labels every result `is_estimate: true`.
- **Task 3 (`safe_truncate.py`):** Slices `tokens[:max_tokens]`, decodes with `tiktoken`, validates UTF-8 round-trip, and trims one token at a time (bounded by `max_loop_iterations`) if re-encoding ever exceeds `max_tokens`.
- **Task 4 (`chunking.py`):** Generates a deterministic 50,000-word synthetic prose fixture (`sha256` prefix `607ab5ed79181192`), checks `1 <= chunk_size <= max_chunk_size` and `0 <= overlap < chunk_size`, rejects estimated chunk counts exceeding `max_chunks`, and verifies every decoded chunk re-encodes to `<= chunk_size`.
- **Task 5 (`divergence_report.py`):** Measures three fixed, disclosed sample constants (English prose, Python source code, Hindi Devanagari) across all three encodings. Generates structured JSON, static SVG grouped bar chart (`render_divergence_svg`), and ASCII bar chart (`render_divergence_ascii`).
- **Stretch Task (`agent_loop.py`):** Wires token counting, cost estimation, safe truncation, and overlapping chunking into a step-limited agent loop that dynamically chooses `send_full`, `truncate_to_budget`, `chunk_and_select_first` (when input exceeds 3× the step window), or `halt_budget_exceeded` (when projected USD exceeds the cap).
- **Starter Facade ([`backend/tokens.py`](../backend/tokens.py)):** Exposes `ENC`, `PRICES`, `count_tokens`, `estimate_cost`, `truncate_to_budget`, and `chunk` matching the assessment brief signatures by delegating directly to `app.services.*`.

### 4.5 Frontend Dashboard (`frontend/`)

Built with React 19, TypeScript (strict, scoped `typeRoots`), Vite 7, and Recharts 3:
- **Overview & Checklist** — Live `/api/v1/health` KPIs, DB dialect, `PERSIST_RAW_TEXT` posture, provider status, 7-item live deliverable checklist, guardrail limits, and trace file inventory.
- **5 Task Panels** — Interactive forms for Tasks 1–5 with explicit empty, loading, succeeded, and failed (`ApiClientError`) states, CLI command banners, test file references, and Recharts bar charts (chunk token distribution in Task 4; grouped chars/UTF-8 bytes/tokens chart in Task 5).
- **Run History & Trace Viewer** — Filterable history by `task_type` and `status`, inspection drawer for sanitized `input_summary`/`result_json`/ordered trace badges, and run deletion.
- **API Client ([`frontend/src/api/client.ts`](../frontend/src/api/client.ts))** — Uses `VITE_API_BASE_URL` when set, defaults to `""` (same-origin) in production builds (`import.meta.env.PROD`), and falls back to `http://localhost:8000` in local dev. Never stores or touches secrets or browser storage.

### 4.6 Unified CI/CD Pipeline ([`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml))

```mermaid
flowchart LR
  Trigger["Push / PR / Tag / Dispatch"] --> S["secret-scan"]
  Trigger --> BT["backend-test<br/>(SQLite + pytest + 5 CLI tasks)"]
  Trigger --> BP["backend-postgres<br/>(PostgreSQL 16 + Alembic + HTTP smoke)"]
  Trigger --> FC["frontend-ci<br/>(tsc + vite build)"]
  S --> D["docker-build<br/>(compose validate + Buildx)"]
  BT --> D
  BP --> D
  FC --> D
  D --> G["ci-summary<br/>(CI Status Gate)"]
  G -->|"main / v* tag / dispatch"| P["publish-images (GHCR)"]
  P -->|"main / staging"| DS["deploy-staging"]
  P -->|"main / v* tag / production"| DP["deploy-production"]
  P -->|"main / v* tag / dispatch"| R["release-bundle<br/>(GitHub Release)"]
```

Key CI/CD hardening details:
- Uses `TIKTOKEN_CACHE_DIR=/tmp/tiktoken-cache` with Actions caching across runs.
- Invokes `python -m pytest -v` so `backend/` is always on `sys.path`.
- Lowercases repository owner and strips trailing `-`/`_` when naming GHCR images (avoiding OCI rejection from `Tokenization-`).
- Packages `README.md`, `docs/`, `traces/`, `docker-compose.yml`, and `.env.example` into `tokenization-evidence-<tag>.tar.gz` and attaches it to each GitHub Release.
- Deploys safely skip webhook POSTs with an explicit log line when `STAGING_DEPLOY_WEBHOOK_URL` / `PROD_DEPLOY_WEBHOOK_URL` are unset rather than faking deployment.

### 4.7 Vercel Services Deployment ([`vercel.json`](../vercel.json))

**Vercel Services** (in Beta on all plans) composes both components in one project (`pavanresonira-6509s-projects/tokenization`):
- `frontend` service: `root: "frontend"`, `framework: "vite"`, `buildCommand: "npm run build"`, `outputDirectory: "dist"`, SPA catch-all rewrite to `/index.html`.
- `backend` service: `root: "backend"`, `entrypoint: "app.main:app"` (Python 3.12 serverless lambda, `36.17MB` in `iad1`).
- Top-level rewrites route `/api/(.*)`, `/docs`, `/docs/(.*)`, and `/openapi.json` → `backend`, and `/(.*)` → `frontend`.
- [`.vercelignore`](../.vercelignore) excludes `.git`, `.venv`, `node_modules`, `dist`, `*.db`, and `.env*`.

---

## 5. Execution Guide

### 5.1 Option A — Local Development (SQLite, No Docker)

```powershell
# 1. Backend setup (one-time)
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 2. Apply Alembic migration
cd backend
.\.venv\Scripts\alembic.exe upgrade head

# 3. Run API (http://localhost:8000, Swagger docs at /docs)
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

In a second terminal:

```powershell
# 4. Frontend setup & dev server (http://localhost:5173)
cd frontend
npm ci
npm run dev
```

### 5.2 Option B — Docker Compose (PostgreSQL 16)

```powershell
docker compose up --build
```
- Frontend: `http://localhost:5173` (Nginx serving built SPA)
- Backend API: `http://localhost:8000` (docs at `/docs`)
- PostgreSQL 16: `localhost:5432` (persistent `pgdata` volume)

### 5.3 Single-Command CLI Execution for Every Task

Run from `backend/`:

```powershell
# Task 1 — Count tokens locally across 3 encodings
.\.venv\Scripts\python.exe -m app.cli token-count --text "Tokenisation converts Unicode text into integer subword IDs across o200k_base, cl100k_base, and p50k_base." --encoding o200k_base --compare-all --persist --trace-out ..\traces\01_token_count.json

# Task 2 — Validated USD cost estimate
.\.venv\Scripts\python.exe -m app.cli cost-estimate --model gpt-4o-mini --input-tokens 250000 --output-tokens 50000 --persist --trace-out ..\traces\02_cost_estimate.json

# Task 3 — Safe token-boundary truncation
.\.venv\Scripts\python.exe -m app.cli safe-truncate --text "Safe truncation slices on token boundaries and preserves Unicode 🚀 नमस्ते दुनिया!" --max-tokens 10 --encoding o200k_base --persist --trace-out ..\traces\03_safe_truncate.json

# Task 4 — Overlapping token-bounded chunks (50,000-word fixture)
.\.venv\Scripts\python.exe -m app.cli chunk-text --use-fixture-50k --encoding o200k_base --chunk-size 512 --overlap 64 --persist --trace-out ..\traces\04_chunk_50k.json

# Task 5 — Divergence report + static SVG + ASCII chart
.\.venv\Scripts\python.exe -m app.cli divergence-report --encoding o200k_base --compare-all --chart-out ..\traces\05_divergence_chart.svg --ascii-chart --persist --trace-out ..\traces\05_divergence_report.json

# Stretch Task — Token-budgeted agent loop
.\.venv\Scripts\python.exe -m app.cli agent-loop --encoding o200k_base --step-budget 32 --total-usd-budget 0.00005 --persist --trace-out ..\traces\06_stretch_agent_loop.json

# Starter-compatible facade
.\.venv\Scripts\python.exe tokens.py

# Regenerate all guardrail-firing traces (uses offline httpx.MockTransport for network scenarios)
.\.venv\Scripts\python.exe scripts\generate_guardrail_evidence.py

# Retention purge
.\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30
```

### 5.4 Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./tokenization_assessment.db` *(Vercel: `sqlite:////tmp/...`)* | PostgreSQL or SQLite connection string |
| `PERSIST_RAW_TEXT` | `false` | Exclude raw user & fixture text from DB |
| `PRICING_TABLE_PATH` | `app/config/pricing.json` | Configurable JSON pricing fixture path |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `OPENAI_API_KEY` | *(empty)* | Optional backend-only key for Task 1 provider comparison |
| `PROVIDER_TIMEOUT_SECONDS` | `10.0` | Per-call HTTP timeout |
| `PROVIDER_MAX_RETRIES` | `2` | Bounded retries for transient errors only |
| `PROVIDER_MAX_INPUT_TOKENS_BUDGET` | `4000` | Pre-call input token budget |
| `VITE_API_BASE_URL` | `""` in prod / `http://localhost:8000` in dev | Public backend URL (never put secrets here) |

---

## 6. Testing & Verification Strategy

All automated tests run **completely offline without API keys or external network access**.

### 6.1 Backend Test Suite Inventory (9 Files, 46 Tests)

| Test File | Tests | Coverage |
| --- | ---: | --- |
| `backend/tests/test_token_count.py` | 6 | `o200k_base`, `cl100k_base`, `p50k_base`; empty input; compare-all; invalid encoding; pre-call budget block |
| `backend/tests/test_cost_estimate.py` | 8 | `gpt-4o-mini` starter fixture; zero tokens; unknown model; negative/bool/float rejection; negative pricing rate |
| `backend/tests/test_safe_truncate.py` | 5 | Emoji + Devanagari truncation; `max_tokens=0`; empty input; negative budget; invalid encoding |
| `backend/tests/test_chunking.py` | 8 | Exact deterministic 50,000-word fixture; all chunks `<= 512`; invalid size/overlap pairs; `max_chunks` guardrail |
| `backend/tests/test_divergence_report.py` | 2 | All 3 disclosed samples & 9-row matrix; invalid encoding |
| `backend/tests/test_provider_adapter.py` | 9 | Unconfigured error; transient `503` backoff retry; timeout exhaustion; non-retryable `401`; 4 quarantine cases; secret redaction |
| `backend/tests/test_api.py` | 3 | `/health` & `/meta`; all 5 task endpoints + trace history + non-persistence of raw text + delete cascade; failed-run persistence |
| `backend/tests/test_agent_loop.py` | 3 | All 4 dynamic budget actions; step limit enforcement; empty goal rejection |
| `backend/tests/test_tokens_facade.py` | 2 | Starter `tokens.py` delegation functions; unknown model rejection |

### 6.2 Additional Verification Layers

1. **Frontend typecheck & production build:** `npm run build` (`tsc --noEmit && vite build`) verifies strict TypeScript compatibility and bundles production assets cleanly (`dist/index.html`, `index-BQ4qBq1y.css`, `index-asS5y8vE.js`).
2. **Secret-hygiene scan:** `backend\.venv\Scripts\python.exe scripts\secret_scan.py` scans repository text/source files for real API key/token patterns (allowlisting only the intentional fake unit-test strings in `test_provider_adapter.py`).
3. **Database migration round-trips:** `alembic upgrade head → downgrade base → upgrade head` verified locally on SQLite and in CI against live `postgres:16-alpine`.
4. **Live production smoke tests:** Direct HTTP probes against `https://tokenization-blush.vercel.app` covering SPA root, SPA deep-link rewrite (`/runs`), FastAPI Swagger (`/docs`), `/api/v1/health`, all 5 tasks, Stretch `agent-loop`, run persistence, and zero runtime error log scan.

---

## 7. Results & Reproduced Evidence

### 7.1 Automated Test Run (`pytest -v`, Latest Local Run)

```text
============================= test session starts =============================
platform win32 -- Python 3.13.15, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\chinn\Downloads\tokenization\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\chinn\Downloads\tokenization\backend
plugins: anyio-4.16.0
collecting ... collected 46 items

tests/test_agent_loop.py::test_agent_loop_changes_behavior_from_tokens_and_usd_budget PASSED [  2%]
tests/test_agent_loop.py::test_agent_loop_enforces_step_limit PASSED     [  4%]
tests/test_agent_loop.py::test_agent_loop_rejects_empty_goal PASSED      [  6%]
tests/test_api.py::test_health_and_meta_endpoints PASSED                 [  8%]
tests/test_api.py::test_all_five_task_endpoints_and_trace_history PASSED [ 10%]
tests/test_api.py::test_api_records_failed_run_on_invalid_domain_input PASSED [ 13%]
tests/test_chunking.py::test_50k_fixture_word_count_is_exact_and_deterministic PASSED [ 15%]
tests/test_chunking.py::test_chunk_50k_fixture_all_chunks_within_cap PASSED [ 17%]
tests/test_chunking.py::test_chunk_rejects_invalid_size_or_overlap[0-0] PASSED [ 19%]
tests/test_chunking.py::test_chunk_rejects_invalid_size_or_overlap[-10-0] PASSED [ 21%]
tests/test_chunking.py::test_chunk_rejects_invalid_size_or_overlap[100--1] PASSED [ 23%]
tests/test_chunking.py::test_chunk_rejects_invalid_size_or_overlap[100-100] PASSED [ 26%]
tests/test_chunking.py::test_chunk_rejects_invalid_size_or_overlap[100-150] PASSED [ 28%]
tests/test_chunking.py::test_chunk_enforces_max_chunks_guardrail PASSED  [ 30%]
tests/test_cost_estimate.py::test_cost_estimate_starter_fixture PASSED   [ 32%]
tests/test_cost_estimate.py::test_cost_estimate_zero_tokens_allowed PASSED [ 34%]
tests/test_cost_estimate.py::test_cost_estimate_rejects_unknown_model PASSED [ 36%]
tests/test_cost_estimate.py::test_cost_estimate_rejects_invalid_values[-1-10] PASSED [ 39%]
tests/test_cost_estimate.py::test_cost_estimate_rejects_invalid_values[10--5] PASSED [ 41%]
tests/test_cost_estimate.py::test_cost_estimate_rejects_invalid_values[True-10] PASSED [ 43%]
tests/test_cost_estimate.py::test_cost_estimate_rejects_invalid_values[10-1.5] PASSED [ 45%]
tests/test_cost_estimate.py::test_pricing_table_rejects_negative_rate PASSED [ 47%]
tests/test_divergence_report.py::test_divergence_report_measures_all_three_samples PASSED [ 50%]
tests/test_divergence_report.py::test_divergence_report_rejects_invalid_encoding PASSED [ 52%]
tests/test_provider_adapter.py::test_provider_not_configured_fails_without_network PASSED [ 54%]
tests/test_provider_adapter.py::test_provider_retries_transient_503_then_succeeds PASSED [ 56%]
tests/test_provider_adapter.py::test_provider_timeout_exhausts_bounded_retries PASSED [ 58%]
tests/test_provider_adapter.py::test_provider_auth_error_is_not_retried PASSED [ 60%]
tests/test_provider_adapter.py::test_provider_invalid_response_is_quarantined[bad_body0] PASSED [ 63%]
tests/test_provider_adapter.py::test_provider_invalid_response_is_quarantined[bad_body1] PASSED [ 65%]
tests/test_provider_adapter.py::test_provider_invalid_response_is_quarantined[bad_body2] PASSED [ 67%]
tests/test_provider_adapter.py::test_provider_invalid_response_is_quarantined[bad_body3] PASSED [ 69%]
tests/test_provider_adapter.py::test_sanitizer_redacts_secrets_and_auth_headers PASSED [ 71%]
tests/test_safe_truncate.py::test_safe_truncate_respects_budget_and_unicode PASSED [ 73%]
tests/test_safe_truncate.py::test_safe_truncate_zero_budget PASSED       [ 76%]
tests/test_safe_truncate.py::test_safe_truncate_empty_input PASSED       [ 78%]
tests/test_safe_truncate.py::test_safe_truncate_rejects_negative_budget PASSED [ 80%]
tests/test_safe_truncate.py::test_safe_truncate_rejects_invalid_encoding PASSED [ 82%]
tests/test_token_count.py::test_token_count_supports_three_encodings[o200k_base] PASSED [ 84%]
tests/test_token_count.py::test_token_count_supports_three_encodings[cl100k_base] PASSED [ 86%]
tests/test_token_count.py::test_token_count_supports_three_encodings[p50k_base] PASSED [ 89%]
tests/test_token_count.py::test_token_count_empty_and_compare_all PASSED [ 91%]
tests/test_token_count.py::test_token_count_rejects_invalid_encoding PASSED [ 93%]
tests/test_token_count.py::test_token_count_blocks_pre_call_budget_exceeded PASSED [ 95%]
tests/test_tokens_facade.py::test_tokens_facade_starter_functions PASSED [ 97%]
tests/test_tokens_facade.py::test_tokens_facade_rejects_unknown_model PASSED [100%]

======================== 46 passed, 1 warning in 1.54s ========================
```

### 7.2 Frontend Build & Secret Hygiene Scan

- **Frontend build (`npm run build`):** `2215 modules transformed`, `dist/index.html` (`0.74 kB`), `dist/assets/index-BQ4qBq1y.css` (`8.03 kB`), `dist/assets/index-asS5y8vE.js` (`580.54 kB`).
- **Secret scan (`scripts/secret_scan.py`):**
  ```text
  Scanned 87 text/source files across repository.
  PASS: No real secret patterns detected.
  ```

### 7.3 Core Task Measured Outputs (`traces/01_*.json` – `05_*.json`)

| Task | Run ID | Key Measured Results | Latency | Artifact |
| --- | --- | --- | ---: | --- |
| **1. Token Counts** | `98098d42-…` | 106 chars / 106 bytes / 13 words → **`o200k_base`: 27**, **`cl100k_base`: 27**, **`p50k_base`: 30**; `network_call_made: false`; provider comparison skipped | 922.06 ms | [`01_token_count.json`](../traces/01_token_count.json) |
| **2. Cost Estimate** | `352ce6d3-…` | `gpt-4o-mini` (`2026-fixture-v1`), 250,000 in / 50,000 out → `$0.0375` in + `$0.03` out = **`$0.0675` estimated USD** | 0.065 ms | [`02_cost_estimate.json`](../traces/02_cost_estimate.json) |
| **3. Safe Truncation** | `20f6d5fa-…` | 81 chars / 17 tokens → 64 chars / **10 tokens** (`max_tokens=10`), `unicode_valid: true`, `within_budget: true`, `roundtrip_adjustment_steps: 0` | 608.05 ms | [`03_safe_truncate.json`](../traces/03_safe_truncate.json) |
| **4. Overlapping Chunks** | `8ed95b7d-…` | 50,000 words (`sha256` `607ab5ed79181192`), 392,830 chars, 60,361 tokens → **135 chunks** (`size=512`, `overlap=64`, `step=448`), min **329** / avg **510.64** / max **512**, `roundtrip_trims: 0`, `all_within_cap: true`, `raw_text_persisted: false` | 689.44 ms | [`04_chunk_50k.json`](../traces/04_chunk_50k.json) |
| **5. Divergence Report** | `21677a16-…` | Disclosed English, Python code, Hindi samples across 3 encodings (table below) | 990.80 ms | [`05_divergence_report.json`](../traces/05_divergence_report.json) |

### 7.4 Task 5 Cross-Encoding Divergence Matrix & Visualization

Static vector chart: [`traces/05_divergence_chart.svg`](../traces/05_divergence_chart.svg)

| Sample | Chars | UTF-8 Bytes | `o200k_base` (chars/tok) | `cl100k_base` (chars/tok) | `p50k_base` (chars/tok) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **English Prose** | 242 | 242 | 41 (5.902) | 41 (5.902) | 42 (5.762) |
| **Python Source Code** | 297 | 297 | 72 (4.125) | 72 (4.125) | 102 (2.912) |
| **Hindi (Devanagari)** | 235 | 621 | 71 (3.310) | 233 (1.009) | 376 (0.625) |

Key ratios vs English:
- Under `o200k_base`, Python uses **1.43×** more tokens/char than English; Hindi uses **1.78×** more tokens/char.
- Under `cl100k_base`, Hindi jumps to **233 tokens** (`1.009` chars/tok).
- Under `p50k_base`, Hindi explodes to **376 tokens** (`0.625` chars/tok — over **9×** English's tokens/char).

### 7.5 Stretch Task Results — Token-Budgeted Agent Loop (`+5` Bonus)

Saved trace: [`traces/06_stretch_agent_loop.json`](../traces/06_stretch_agent_loop.json) (`offline_simulation: true`, `o200k_base`, `gpt-4o-mini`, `per_step_token_budget=32`, `total_usd_budget=$0.00005`, `max_steps=5`):

| Step | Original Tokens | Prepared Tokens | Action Taken | Chunks | Est. Step USD | Executed |
| ---: | ---: | ---: | --- | ---: | ---: | :---: |
| 1 | 9 | 9 | `send_full` | 1 | `$0.00001335` | Yes |
| 2 | 65 | 32 | `truncate_to_budget` | 1 | `$0.00001680` | Yes |
| 3 | 211 | 32 | `chunk_and_select_first` | 9 | `$0.00001680` | Yes |
| 4 | 17 | 17 | `halt_budget_exceeded` *(projected `$0.00006150 > $0.00005000`)* | 1 | `$0.00001455` | No |

Summary: `steps_executed=3`, `cumulative_tokens_sent=73`, `cumulative_estimated_usd=$0.00004695`, `behavior_changed_count=3`, total duration `3.271 ms`.

### 7.6 Guardrails Firing Evidence (`traces/guardrail_*.json`)

| Guardrail | Simulated Transport? | Outcome / Code | Verbatim Evidence | Artifact |
| --- | :---: | --- | --- | --- |
| **Step / chunk limit** | No | `halted_safely` (`max_chunks_exceeded`) | `"Configuration would produce ~539 chunks, exceeding max_chunks (5). Increase chunk_size or reduce overlap."` | [`guardrail_step_limit.json`](../traces/guardrail_step_limit.json) |
| **Timeout** | Yes (`MockTransport`) | `timed_out_after_bounded_retries` (`provider_timeout`) | `"Provider request timed out after 0.5s."` across 3 attempts with backoff `[0.05, 0.1]` s | [`guardrail_timeout.json`](../traces/guardrail_timeout.json) |
| **Retry (backoff)** | Yes (`MockTransport`) | `succeeded_after_retries` (`3` attempts) | HTTP `503` ×2 → backoff `[0.05, 0.1]` s → HTTP `200` (`prompt=9, completion=1, total=10`, delta `+5` framing) | [`guardrail_retry_backoff.json`](../traces/guardrail_retry_backoff.json) |
| **Token budget** | No | `rejected_before_network_call` (`pre_call_budget_exceeded`) | `"Input token count (122) exceeds pre-call budget (20). Provider call blocked."` (`network_call_made: false`) | [`guardrail_budget_rejected.json`](../traces/guardrail_budget_rejected.json) |
| **Output validation** | Yes (`MockTransport`) | `quarantined_invalid_payload` (`provider_response_quarantined`) | `"Provider usage totals are inconsistent (total_tokens != prompt_tokens + completion_tokens); response quarantined."` (`10 + 2 != 999`) | [`guardrail_quarantined_response.json`](../traces/guardrail_quarantined_response.json) |

### 7.7 CI/CD Pipeline & GitHub Release Results

Latest completed GitHub Actions run (`52077743811`, commit `c4527f6`): **10/10 jobs succeeded**, publishing release **`build-21-c4527f6`**:
- `Secret Hygiene Scan`, `Backend Tests, Migrations & CLI`, `PostgreSQL Integration & Smoke Test`, `Frontend Typecheck & Build`, `Docker Build & Compose Validation`, `CI Status Gate`, `Build & Push Images (GHCR)`, `Deploy to Staging`, `Deploy to Production`, `Publish GitHub Release & Evidence Bundle`.
*(Subsequent commit `5784ecd` added Vercel Services deployment config.)*

### 7.8 Live Vercel Production Deployment & Smoke Test Results

- **URL:** [https://tokenization-blush.vercel.app](https://tokenization-blush.vercel.app) (`5784ecd`, build duration `26s`, runtime `Python 3.12` lambda `36.17MB` in `iad1`)
- **Observability:** `0` runtime errors (`vercel logs -q level:error --since 30m`)

| Endpoint Probe | HTTP Status | Content-Type | Outcome |
| --- | ---: | --- | --- |
| `GET /` | 200 | `text/html` | Vite SPA served (741 bytes) |
| `GET /runs` | 200 | `text/html` | SPA deep-link rewrite works (741 bytes) |
| `GET /docs` | 200 | `text/html` | FastAPI Swagger UI served (1,035 bytes) |
| `GET /api/v1/health` | 200 | `application/json` | `status: "ok"`, SQLite connected, `provider_configured: false` |
| `POST /api/v1/tasks/token-count` | 200 | `application/json` | `succeeded` (all 3 encodings cached in `/tmp/tiktoken-cache`) |
| `POST /api/v1/tasks/cost-estimate` | 200 | `application/json` | `succeeded` |
| `POST /api/v1/tasks/safe-truncate` | 200 | `application/json` | `succeeded` |
| `POST /api/v1/tasks/chunk-text` | 200 | `application/json` | `succeeded` (50,000-word fixture) |
| `POST /api/v1/tasks/divergence-report` | 200 | `application/json` | `succeeded` (all encodings) |
| `POST /api/v1/tasks/agent-loop` | 200 | `application/json` | `succeeded` |
| `GET /api/v1/runs?limit=5` | 200 | `application/json` | `7` total runs persisted in warm instance |

---

## 8. Rubric & Submission Checklist

- [x] Project folder with all source files (`backend/tokens.py`, `backend/app/services/*`, `backend/app/cli.py`, `backend/app/main.py`, `frontend/src/*`)
- [x] Exact pinned dependencies (`backend/requirements.txt`, `frontend/package.json`, `frontend/package-lock.json`)
- [x] `traces/` folder with **12** artifacts (far exceeding the 3-trace minimum): 5 core task traces, 1 SVG chart, 1 stretch agent-loop trace, 5 guardrail traces
- [x] `tests/` folder with **46 passing tests** and verbatim `pytest -v` output pasted into [`README.md`](../README.md) and this report
- [x] [`README.md`](../README.md) with setup commands, runnable commands per task, and a ~300-word reflection
- [x] Zero API keys, tokens, or personal data anywhere in the repository (`scripts/secret_scan.py` PASS across 87 files)
- [x] Working CI/CD pipeline (`.github/workflows/ci-cd.yml`) and live cloud deployment (`https://tokenization-blush.vercel.app`)

---

## 9. Reflection, Known Limitations & Next Steps

### 9.1 Key Engineering Takeaways

Measuring English, Python code, and Hindi Devanagari side-by-side demonstrates why a naive "4 chars/token" rule fails in production. Under `p50k_base`, Hindi consumes over **9×** as many tokens per character as English (`0.625` vs `5.762` chars/token); even under modern `o200k_base`, Python consumes **1.43×** and Hindi consumes **1.78×** as many tokens/char as English. Treating tokenization as a first-class, tested, pre-call budget step — backed by exact `Decimal` cost math, round-trip boundary verification, sanitized traces, and non-retryable deterministic error handling — prevents silent context overflows, cost under-budgeting, and leaked credentials.

### 9.2 Known Limitations

1. **No live OpenAI API comparison executed:** No `OPENAI_API_KEY` is configured in local, CI, or Vercel environments. Provider timeout, backoff retry, auth failure, and invalid-response quarantine paths are verified offline using `httpx.MockTransport`.
2. **Ephemeral SQLite on Vercel:** On Vercel serverless, `/tmp/tokenization_assessment.db` does not survive cold starts or horizontal scaling across instances. (CI verifies PostgreSQL 16 integration on every push.)
3. **Docker Compose not started locally on this host:** Verified via `docker compose config --quiet` and full image builds + PostgreSQL 16 service container tests in GitHub Actions.
4. **Pricing data is fixture data:** Rates in `backend/app/config/pricing.json` (`2026-fixture-v1`) are explicitly labeled assessment fixtures, not live vendor billing quotes.
5. **Frontend `npm audit` advisory:** `npm install` reported 1 transitive audit vulnerability in the frontend dependency tree; the app renders no untrusted HTML or templates.
6. **First-run `tiktoken` vocabulary fetch:** Fresh environments without `/tmp/tiktoken-cache` require one-time network access to download `o200k_base`, `cl100k_base`, and `p50k_base` BPE files.

### 9.3 Optional Next Steps

- Attach managed PostgreSQL (e.g., Neon via Vercel Marketplace) and set `DATABASE_URL` for durable production run/trace history on Vercel.
- Add `OPENAI_API_KEY` as a backend-only encrypted Environment Variable on Vercel if live API usage comparison is desired.
- Configure Vercel log drains / error monitoring and GitHub branch protection requiring **`CI Status Gate`**.
- Pin a `backend/.python-version` file (e.g., `3.12` or `3.13`) to match Vercel and CI explicitly.
