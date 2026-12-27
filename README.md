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

# Task 5 — Reproducible divergence report (English, Python code, Hindi Devanagari)
.\.venv\Scripts\python.exe -m app.cli divergence-report --encoding o200k_base --compare-all --persist --trace-out ..\traces\05_divergence_report.json
```

### Retention & Deletion

- Delete one run (cascades to `task_results` and `traces`): `DELETE /api/v1/runs/{run_id}` (or use the Run History UI).
- Purge runs older than `N` days: `DELETE /api/v1/runs?older_than_days=30` or:
  ```powershell
  .\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30
  ```

## Automated Tests & Verification

```powershell
# Backend unit, boundary, mocked-provider, and API integration tests (offline, no API key needed)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend typecheck & production build
cd ..\frontend
npm run build

# Secret-hygiene scan
cd ..
backend\.venv\Scripts\python.exe scripts\secret_scan.py
```

### Reproduced Test Output

- `pytest -v`: **`41 passed, 1 warning in 2.37s`** (warning is upstream `starlette.testclient` deprecation notice about `httpx`).
- Covers every task with both success and invalid/boundary tests:
  - `test_token_count.py`: 3 named encodings, empty input, compare-all, invalid encoding, pre-call budget block
  - `test_cost_estimate.py`: `gpt-4o-mini` starter fixture (`$0.15`/`$0.60` per 1M), zero tokens, unknown model, negative/bool/float rejection, malformed pricing table rejection
  - `test_safe_truncate.py`: multi-byte Unicode + emoji + Devanagari preservation, `max_tokens=0`, empty input, negative budget, invalid encoding
  - `test_chunking.py`: exact & deterministic 50,000-word fixture, all 135 chunks `<= 512`, invalid size/overlap pairs, `max_chunks` guardrail
  - `test_divergence_report.py`: English/code/Hindi measurements, 9-row cross-encoding matrix, invalid encoding
  - `test_provider_adapter.py`: unconfigured error, transient `503` retry with capped exponential backoff, timeout retry exhaustion, non-retryable `401`, invalid/inconsistent response quarantine, secret/auth sanitizer
  - `test_api.py`: health/meta, all 5 task endpoints, run history, non-persistence of raw `truncated_text`, submission status, cascade delete, failed-run recording

### Reproduced Secret-Hygiene Check Output

```text
Scanned 75 text/source files across repository.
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

### Task 5 Measured Divergence Matrix

| Sample | Chars | UTF-8 Bytes | `o200k_base` (chars/tok) | `cl100k_base` (chars/tok) | `p50k_base` (chars/tok) |
| --- | ---: | ---: | ---: | ---: | ---: |
| English Prose | 242 | 242 | 41 (5.902) | 41 (5.902) | 42 (5.762) |
| Python Source Code | 297 | 297 | 72 (4.125) | 72 (4.125) | 102 (2.912) |
| Hindi (Devanagari) | 235 | 621 | 71 (3.310) | 233 (1.009) | 376 (0.625) |

## Reflection (Token/Character Divergence & Implementation Tradeoffs)

Measuring identical disclosed samples across three `tiktoken` vocabularies makes it obvious why character-based heuristics break down in production LLM systems. In our Task 5 run, the 242-character English paragraph needed only 41 tokens under `o200k_base` and `cl100k_base` (5.90 chars/token), and 42 under `p50k_base`. By contrast, the 297-character Python snippet expanded to 72 tokens under `o200k_base`/`cl100k_base` (4.13 chars/token — 1.43× English's tokens/char) and 102 under `p50k_base` (2.91 chars/token), driven by indentation, operators, and `snake_case` boundaries. The sharpest divergence appeared in the 235-character Hindi (Devanagari) paragraph, which occupies 621 UTF-8 bytes: `o200k_base` encoded it in 71 tokens (3.31 chars/token), whereas `cl100k_base` required 233 tokens (1.01 chars/token) and `p50k_base` needed 376 tokens (0.625 chars/token — over nine times as many tokens per character as English). Relying on a fixed "4 characters per token" rule would silently blow past context limits and under-budget API spend for non-Latin users and code-heavy prompts.

On the engineering side, I favored a modular monolith with pure, framework-free service functions orchestrated identically by the CLI and FastAPI routes. Keeping `PERSIST_RAW_TEXT=false` by default avoids storing user documents or the 50,000-word fixture in the database, trading full historical text replay for strong privacy hygiene and small storage footprints. Similarly, validating truncation and overlapping chunks with a post-decode re-encode loop catches rare BPE merge-across-boundary growth at a minor CPU cost, guaranteeing the strict token-cap invariant without ever slicing raw UTF-8 bytes. Treating pricing rows as explicitly labeled fixture data (`2026-fixture-v1`) prevents presenting stale examples as live billing rates while keeping the calculation path exact via `Decimal` arithmetic. Finally, isolating the optional provider adapter behind pre-call budget checks, timeouts, bounded exponential backoff for transient errors only, and strict response quarantine ensures core assessment workflows remain fast, deterministic, and verifiable offline.

## Known Limitations

- **Live provider comparison was not executed against OpenAI:** No `OPENAI_API_KEY` is configured in this environment. Timeout, retry, backoff, auth-failure, and invalid-response quarantine paths are verified offline using `httpx.MockTransport` in `backend/tests/test_provider_adapter.py`.
- **PostgreSQL Docker container was not started locally:** The Alembic migration was executed and verified against SQLite (`0001_initial_schema`). The SQLAlchemy models and Alembic migrations use dialect-neutral types (`JSON`, `DateTime(timezone=True)`, `String`, `ForeignKey`) and include `psycopg[binary]` and `docker-compose.yml`, but live Postgres startup requires running `docker compose up --build` in a Docker-enabled host.
- **First-run `tiktoken` download:** `o200k_base`, `cl100k_base`, and `p50k_base` BPE vocabulary files are cached locally on this machine after setup; a fresh container or offline machine without the tiktoken cache must populate the cache once before offline execution.
- **Pricing data:** Starter rates (`gpt-4o-mini` at `$0.15`/`$0.60` per 1M) and comparison models in `backend/app/config/pricing.json` are assessment fixtures, not live vendor quotes.
- **Frontend `npm audit` notice:** `npm install` reported 1 transitive audit vulnerability in the installed dependency tree; no app code executes untrusted templates or user HTML.
