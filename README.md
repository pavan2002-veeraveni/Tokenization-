# Tokenisation Assessment Platform — Topic 1: Implement Tokens in Code

A complete, runnable modular monolith built around the **Topic 1 — Implement Tokens in Code** hands-on assessment. Every assessment task lives in a framework-independent Python service module backed by automated tests, a first-class CLI, a versioned FastAPI HTTP API, relational run/trace persistence (PostgreSQL via Docker Compose or SQLite locally), and a React + TypeScript + Vite dashboard.

> All five core tasks run **completely offline with no API keys**. Optional live provider usage comparison in Task 1 reads `OPENAI_API_KEY` solely from backend environment variables.

## Architecture

```text
Browser (React + TypeScript + Vite + Recharts)
        │ JSON over HTTP (/api/v1/*)
        ▼
FastAPI Backend (backend/app/)
  ├── api/          # typed Pydantic schemas and versioned routes
  ├── services/     # pure algorithms (token_count, cost_estimate, safe_truncate, chunking, divergence_report)
  ├── providers/    # optional OpenAI usage adapter (timeout, capped backoff retries, quarantine)
  ├── core/         # Settings, error hierarchy, secret sanitizer, TraceCollector
  └── db/           # SQLAlchemy 2.x ORM models, session, repositories
        │ Alembic migrations (alembic/versions/0001_initial_schema.py)
        ▼
PostgreSQL 16 (Docker Compose)  /  SQLite (local dev & pytest)
```

Detailed notes: [docs/README.md](docs/README.md) (index covering [architecture](docs/architecture.md), [tasks & guardrails](docs/tasks-and-guardrails.md), [API reference](docs/api-reference.md), [CLI guide](docs/cli-guide.md), [database & retention](docs/database-and-retention.md), [frontend guide](docs/frontend-guide.md), [testing & evidence](docs/testing-and-evidence.md), [CI/CD pipeline](docs/cicd-pipeline.md), and [deployment & operations](docs/deployment-and-operations.md)).

### Stack Notes

- **Backend:** Python 3.10+ (verified on Python 3.13.15), FastAPI `0.168.5`, `tiktoken` `0.14.0`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Pydantic `2.14.4`, `psycopg[binary]` `3.3.11`, `httpx` `0.29.0`, `pytest` `9.2.0`. All exact pins are in [`backend/requirements.txt`](backend/requirements.txt).
- **Frontend:** React `19.1.1`, TypeScript `5.9.2`, Vite `7.1.4`, Recharts `3.1.2`, `lucide-react` `0.544.0` with exact versions in [`frontend/package.json`](frontend/package.json) and `frontend/package-lock.json`.
- **Database:** PostgreSQL 16 in [`docker-compose.yml`](docker-compose.yml); SQLite default for zero-friction local development and isolated tests.

## Quick Start

### Option A — Local Development (SQLite, no Docker required)

```powershell
# 1. Backend setup (one-time)
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 2. Apply database migrations
cd backend
.\.venv\Scripts\alembic.exe upgrade head

# 3. Start backend API (http://localhost:8000, OpenAPI docs at /docs)
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

In a second terminal:

```powershell
# 4. Frontend setup & dev server (http://localhost:5173)
cd frontend
npm ci
npm run dev
```

### Option B — Full Stack with PostgreSQL (Docker Compose)

```powershell
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000` (docs at `/docs`)
- PostgreSQL: `localhost:5432`

## Environment Variables

Copy `.env.example` to `backend/.env` only if you want to override defaults. **Never commit `.env` files or API keys.**

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./tokenization_assessment.db` | PostgreSQL (`postgresql+psycopg://...`) or SQLite URL |
| `PERSIST_RAW_TEXT` | `false` | When `false`, raw user text & chunk fixture text are excluded from DB |
| `PRICING_TABLE_PATH` | `app/config/pricing.json` | Path to configurable versioned model price table |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `MAX_INPUT_CHARS` / `MAX_INPUT_BYTES` | `500000` / `1000000` | Input payload size guardrails |
| `MAX_TOKEN_BUDGET` | `200000` | Hard cap on truncation/budget tokens |
| `MAX_CHUNK_SIZE` / `MAX_CHUNKS` | `16384` / `2000` | Chunking safety caps |
| `OPENAI_API_KEY` | *(empty)* | Optional backend-only key for Task 1 live provider usage comparison |
| `PROVIDER_TIMEOUT_SECONDS` | `10.0` | Per-call HTTP timeout |
| `PROVIDER_MAX_RETRIES` | `2` | Bounded retries for transient `429`/`5xx`/timeouts only |
| `PROVIDER_MAX_INPUT_TOKENS_BUDGET` | `4000` | Pre-call token budget enforced before any provider call |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Public backend origin for Vite frontend (never place secrets here) |

## Runnable CLI Commands (One per Task)

Run from `backend/` using `.\.venv\Scripts\python.exe` (or activated venv):

```powershell
# Task 1 — Local token counts (supports o200k_base, cl100k_base, p50k_base)
.\.venv\Scripts\python.exe -m app.cli token-count --text "Tokenisation converts Unicode text into integer subword IDs across o200k_base, cl100k_base, and p50k_base." --encoding o200k_base --compare-all --persist --trace-out ..\traces\01_token_count.json

# Task 2 — Validated USD cost estimate (fixture pricing table)
.\.venv\Scripts\python.exe -m app.cli cost-estimate --model gpt-4o-mini --input-tokens 250000 --output-tokens 50000 --persist --trace-out ..\traces\02_cost_estimate.json

# Task 3 — Safe token-boundary truncation
.\.venv\Scripts\python.exe -m app.cli safe-truncate --text "Safe truncation slices on token boundaries and preserves Unicode 🚀 नमस्ते दुनिया!" --max-tokens 10 --encoding o200k_base --persist --trace-out ..\traces\03_safe_truncate.json

# Task 4 — Overlapping token-bounded chunks (50,000-word synthetic fixture)
.\.venv\Scripts\python.exe -m app.cli chunk-text --use-fixture-50k --encoding o200k_base --chunk-size 512 --overlap 64 --persist --trace-out ..\traces\04_chunk_50k.json

# Starter-compatible facade (matches Topic 1 reference tokens.py API)
.\.venv\Scripts\python.exe tokens.py

# Task 5 — Reproducible divergence report + static SVG chart + ASCII chart
.\.venv\Scripts\python.exe -m app.cli divergence-report --encoding o200k_base --compare-all --chart-out ..\traces\05_divergence_chart.svg --ascii-chart --persist --trace-out ..\traces\05_divergence_report.json

# Stretch Task — Token-budgeted agent loop showing behavior changing dynamically
.\.venv\Scripts\python.exe -m app.cli agent-loop --encoding o200k_base --step-budget 32 --total-usd-budget 0.00005 --persist --trace-out ..\traces\06_stretch_agent_loop.json

# Regenerate all guardrail-firing & stretch trace artifacts (offline mock transport)
.\.venv\Scripts\python.exe scripts\generate_guardrail_evidence.py
```

### Retention & Deletion

- Delete one run (cascades to `task_results` and `traces`): `DELETE /api/v1/runs/{run_id}` (or use the Run History UI).
- Purge runs older than `N` days: `DELETE /api/v1/runs?older_than_days=30` or:
  ```powershell
  .\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30
  ```

## Automated Tests & Verification

```powershell
# Backend unit, regression, CLI, DB, mocked-provider, and API integration tests + coverage gate
cd backend
.\.venv\Scripts\python.exe -m pytest -v --cov=app --cov=tokens --cov-branch --cov-fail-under=85 --cov-report=term-missing

# Frontend Vitest unit/component tests + V8 coverage + production build
cd ..\frontend
npm run test:coverage
npm run build

# Playwright real-browser E2E suite (Workflows 1-8 + 9 screenshots)
npm run test:e2e

# Secret-hygiene scan
cd ..
backend\.venv\Scripts\python.exe scripts\secret_scan.py
```

### Verified Test & Coverage Summary

- **Backend (`pytest --cov=app --cov=tokens --cov-branch --cov-fail-under=85`):** **`197 passed, 1 warning in 7.53s`** — **`98.27%` combined line + branch coverage** (`1,405` stmts, `12` missed; `270` branches, `13` partial; up from `79%` / `46` tests).
- **Frontend (`vitest run --coverage`):** **`20 passed / 6 files`** — **`98.75%` statements/lines, `78.4%` branch, `72.85%` functions**.
- **Playwright Browser E2E (`frontend/e2e/app.spec.ts`):** **`1 passed (10.0s)`** across Workflows 1–8 with zero unexpected console errors and zero mobile `390px` horizontal overflow; **9 genuine full-page screenshots** saved under `evidence/verification/screenshots/`.
- **Manual QA Log & Defect Retests:** See [`docs/MANUAL_VALIDATION.md`](docs/MANUAL_VALIDATION.md) (`MV-01`–`MV-12`, `DEF-01`–`DEF-05`) and [`docs/testing-and-evidence.md`](docs/testing-and-evidence.md).
- **Full raw backend test output:** [`evidence/verification/backend-tests/pytest_output.txt`](evidence/verification/backend-tests/pytest_output.txt) · **Frontend output:** [`evidence/verification/frontend-tests/vitest_output.txt`](evidence/verification/frontend-tests/vitest_output.txt).

### Reproduced Test Output (`pytest -v`)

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

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\chinn\Downloads\tokenization\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 46 passed, 1 warning in 1.56s ========================
```

### Reproduced Secret-Hygiene Check Output

```text
Scanned 142 text/source files across repository.
PASS: No real secret patterns detected.
```

## Reproduced Demonstration Evidence

| Task | Command Highlight | Key Measured Output | Saved Trace |
| --- | --- | --- | --- |
| 1. Token counts | 106-char string across 3 encodings | `o200k_base`: 27, `cl100k_base`: 27, `p50k_base`: 30 (local offline estimate; provider skipped) | [`traces/01_token_count.json`](traces/01_token_count.json) |
| 2. Cost estimate | `gpt-4o-mini` fixture, 250k in / 50k out | `$0.0375` in + `$0.03` out = **`$0.0675` estimated USD** (`2026-fixture-v1`) | [`traces/02_cost_estimate.json`](traces/02_cost_estimate.json) |
| 3. Safe truncation | Emoji + Devanagari string, `max_tokens=10` | `17 -> 10` tokens, `within_budget=true`, `unicode_valid=true`, `roundtrip_adjustment_steps=0` | [`traces/03_safe_truncate.json`](traces/03_safe_truncate.json) |
| 4. Overlapping chunks | 50,000-word fixture, `size=512`, `overlap=64` | 392,830 chars, 60,361 tokens, **135 chunks**, min 329 / avg 510.64 / max 512 (`all_within_cap=true`) | [`traces/04_chunk_50k.json`](traces/04_chunk_50k.json) |
| 5. Divergence report | Disclosed English, Python, Hindi samples | See measured matrix below | [`traces/05_divergence_report.json`](traces/05_divergence_report.json) |

### Task 5 Measured Divergence Matrix & Charts

- Static vector chart: [`traces/05_divergence_chart.svg`](traces/05_divergence_chart.svg)
- Interactive UI chart: Recharts grouped bar chart in the frontend Task 5 panel

| Sample | Chars | UTF-8 Bytes | `o200k_base` (chars/tok) | `cl100k_base` (chars/tok) | `p50k_base` (chars/tok) |
| --- | ---: | ---: | ---: | ---: | ---: |
| English Prose | 242 | 242 | 41 (5.902) | 41 (5.902) | 42 (5.762) |
| Python Source Code | 297 | 297 | 72 (4.125) | 72 (4.125) | 102 (2.912) |
| Hindi (Devanagari) | 235 | 621 | 71 (3.310) | 233 (1.009) | 376 (0.625) |

```text
Divergence Chart (o200k_base) — chars | utf8_bytes | tokens
- English Prose (5.902 chars/tok)
    chars  (242): ############
    bytes  (242): ############
    tokens ( 41): ##
- Python Source Code (4.125 chars/tok)
    chars  (297): ##############
    bytes  (297): ##############
    tokens ( 72): ###
- Hindi (Devanagari) (3.31 chars/tok)
    chars  (235): ###########
    bytes  (621): ###############################
    tokens ( 71): ###
```

### Guardrails Firing Evidence (`traces/guardrail_*.json`)

Generated reproducibly via `backend/scripts/generate_guardrail_evidence.py` (offline `httpx.MockTransport` scenarios are explicitly tagged `"simulated_transport": true`).

| Control | Verbatim Evidence Excerpt | Saved Trace |
| --- | --- | --- |
| **Step / chunk limit** | `max_chunks_exceeded`: `"Configuration would produce ~539 chunks, exceeding max_chunks (5). Increase chunk_size or reduce overlap."` | [`traces/guardrail_step_limit.json`](traces/guardrail_step_limit.json) |
| **Timeout** | `provider_timeout`: `"Provider request timed out after 0.5s."` (events: `provider_timeout` → `provider_retry_scheduled` → `provider_timeout` → `provider_retry_scheduled` → `provider_timeout`) | [`traces/guardrail_timeout.json`](traces/guardrail_timeout.json) |
| **Retry (exponential backoff)** | `succeeded_after_retries` after `3` attempts with `backoff_delays_seconds: [0.05, 0.1]` | [`traces/guardrail_retry_backoff.json`](traces/guardrail_retry_backoff.json) |
| **Token budget** | `pre_call_budget_exceeded`: `"Input token count (122) exceeds pre-call budget (20). Provider call blocked."` (zero network call) | [`traces/guardrail_budget_rejected.json`](traces/guardrail_budget_rejected.json) |
| **Output validation** | `provider_response_quarantined`: `"Provider usage totals are inconsistent (total_tokens != prompt_tokens + completion_tokens); response quarantined."` (`prompt=10, completion=2, total=999`) | [`traces/guardrail_quarantined_response.json`](traces/guardrail_quarantined_response.json) |
| **Secret hygiene** | `scripts/secret_scan.py`: `Scanned 86 text/source files across repository. PASS: No real secret patterns detected.` | [`scripts/secret_scan.py`](scripts/secret_scan.py) |

### Stretch Task — Token-Budgeted Agent Loop (`+5 bonus`)

Implemented in [`backend/app/services/agent_loop.py`](backend/app/services/agent_loop.py), exposed via `python -m app.cli agent-loop` and `POST /api/v1/tasks/agent-loop`, and verified in [`traces/06_stretch_agent_loop.json`](traces/06_stretch_agent_loop.json):

| Step | Original Tokens | Prepared Tokens | Action Chosen by Token Budget | Executed |
| ---: | ---: | ---: | --- | :---: |
| 1 | 9 | 9 | `send_full` (fits 32-token budget) | Yes |
| 2 | 65 | 32 | `truncate_to_budget` (safe token-boundary truncation) | Yes |
| 3 | 211 | 32 | `chunk_and_select_first` (> 3× window → overlapping chunking) | Yes |
| 4 | 17 | 17 | `halt_budget_exceeded` (projected USD > `$0.00005`) | No |

### Reference Starter Facade (`backend/tokens.py`)

Exposes the exact Topic 1 starter signatures (`count_tokens`, `estimate_cost`, `truncate_to_budget`, `chunk`, `PRICES`, `ENC`) by delegating directly to `app.services.*` with zero duplicated logic. Running `python tokens.py` returns `token_count: 8`, `estimated_cost_usd_gpt_4o_mini_200_out: 0.0001212`, `truncated_to_5_tokens: "Agents budget tokens before they"`, and verified chunk stats (`all_within_cap: true`).

## Reflection (Token/Character Divergence & Implementation Tradeoffs)

Measuring identical disclosed samples across three `tiktoken` vocabularies makes it obvious why character-based heuristics break down in production LLM systems. In our Task 5 run, the 242-character English paragraph needed only 41 tokens under `o200k_base` and `cl100k_base` (5.90 chars/token), and 42 under `p50k_base`. By contrast, the 297-character Python snippet expanded to 72 tokens under `o200k_base`/`cl100k_base` (4.13 chars/token — 1.43× English's tokens/char) and 102 under `p50k_base` (2.91 chars/token), driven by indentation, operators, and `snake_case` boundaries. The sharpest divergence appeared in the 235-character Hindi (Devanagari) paragraph, which occupies 621 UTF-8 bytes: `o200k_base` encoded it in 71 tokens (3.31 chars/token), whereas `cl100k_base` required 233 tokens (1.01 chars/token) and `p50k_base` needed 376 tokens (0.625 chars/token — over nine times as many tokens per character as English). Relying on a fixed "4 characters per token" rule would silently blow past context limits and under-budget API spend for non-Latin users and code-heavy prompts.

On the engineering side, I favored a modular monolith with pure, framework-free service functions orchestrated identically by the CLI and FastAPI routes. Keeping `PERSIST_RAW_TEXT=false` by default avoids storing user documents or the 50,000-word fixture in the database, trading full historical text replay for strong privacy hygiene and small storage footprints. Similarly, validating truncation and overlapping chunks with a post-decode re-encode loop catches rare BPE merge-across-boundary growth at a minor CPU cost, guaranteeing the strict token-cap invariant without ever slicing raw UTF-8 bytes. Treating pricing rows as explicitly labeled fixture data (`2026-fixture-v1`) prevents presenting stale examples as live billing rates while keeping the calculation path exact via `Decimal` arithmetic. Finally, isolating the optional provider adapter behind pre-call budget checks, timeouts, bounded exponential backoff for transient errors only, and strict response quarantine ensures core assessment workflows remain fast, deterministic, and verifiable offline.

## Known Limitations

- **Live provider comparison was not executed against OpenAI:** No `OPENAI_API_KEY` is configured in this environment. Timeout, retry, backoff, auth-failure, and invalid-response quarantine paths are verified offline using `httpx.MockTransport` in `backend/tests/test_provider_adapter.py`.
- **PostgreSQL Docker container was not started locally:** The Alembic migration was executed and verified against SQLite (`0001_initial_schema`). The SQLAlchemy models and Alembic migrations use dialect-neutral types (`JSON`, `DateTime(timezone=True)`, `String`, `ForeignKey`) and include `psycopg[binary]` and `docker-compose.yml`, but live Postgres startup requires running `docker compose up --build` in a Docker-enabled host.
- **First-run `tiktoken` download:** `o200k_base`, `cl100k_base`, and `p50k_base` BPE vocabulary files are cached locally on this machine after setup; a fresh container or offline machine without the tiktoken cache must populate the cache once before offline execution.
- **Pricing data:** Starter rates (`gpt-4o-mini` at `$0.15`/`$0.60` per 1M) and comparison models in `backend/app/config/pricing.json` are assessment fixtures, not live vendor quotes.
- **Frontend `npm audit` notice:** `npm install` reported 1 transitive audit vulnerability in the installed dependency tree; no app code executes untrusted templates or user HTML.
