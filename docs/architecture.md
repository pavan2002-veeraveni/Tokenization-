# Architecture & API Notes

## Overview

The **Tokenisation Assessment Platform** uses a **modular monolith** architecture split cleanly into three separately maintained parts:

1. **Frontend (`frontend/`)** — React 19, TypeScript, Vite, and Recharts. Presents forms for all five assessment tasks, live backend health and guardrails, run history, a structured trace viewer, interactive token-vs-character charts, and a live submission checklist. Never holds provider secrets or writes secrets to browser storage.
2. **Backend (`backend/`)** — Python 3.13 (3.10+ compatible), FastAPI, `tiktoken`, Pydantic v2, and SQLAlchemy 2.x. Pure task algorithms live in `backend/app/services/` with zero dependency on HTTP or database code. The same service functions power both the versioned HTTP API (`/api/v1/...`) and the first-class CLI (`python -m app.cli`).
3. **Database** — PostgreSQL 16 (via `docker-compose.yml` and `psycopg`) for deployable environments, with seamless SQLite support for lightweight local runs and isolated `pytest` suites. Schema changes are managed via Alembic (`backend/alembic/versions/0001_initial_schema.py`).

## Relational Data Model

- `runs` — execution ID (UUID), task type, status (`queued`, `running`, `succeeded`, `failed`), timestamps, duration, sanitized `input_summary` JSON, implementation version, encoding name, and sanitized error category/message.
- `task_results` — one-to-one with `runs` (`ON DELETE CASCADE`), storing validated `result_json`, token count, character count, duration, estimated cost USD, and sanitized `config_snapshot`.
- `traces` — ordered (`UNIQUE(run_id, sequence)`) sanitized trace events (`ON DELETE CASCADE`), recording event type, component, duration, retry count, timeout, `budget_metadata`, and sanitized `details`.

Indexes: `ix_runs_task_type_created_at`, `ix_runs_status`, `ix_runs_created_at`, `ix_task_results_run_id`, `ix_traces_run_id_sequence`.

## Privacy & Security Controls

- `PERSIST_RAW_TEXT` defaults to `false`. Input texts and the 50,000-word synthetic fixture are never stored verbatim in the database; only length, byte count, word count, and a 16-char SHA-256 prefix are recorded.
- `app/core/sanitization.py` recursively redacts keys matching sensitive patterns (`api_key`, `authorization`, `bearer`, `cookie`, `secret`, `password`, etc.) and scrubs bearer/token substrings before writing traces or errors.
- Optional provider calls (`compare_with_provider=true`) enforce a pre-call token budget before any network I/O, apply per-call timeouts, retry ONLY transient errors (`429`, `5xx`, timeouts, connection errors) with capped exponential backoff, and quarantine invalid/inconsistent response payloads instead of returning them as success.
- Deterministic validation, authentication (`401`/`403`), and budget failures are never retried.

## HTTP Endpoints (`/api/v1`)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Health, DB dialect/connectivity, provider-configured flag |
| `GET` | `/api/v1/meta` | Encodings, limits, pricing fixture table, task CLI catalog |
| `POST` | `/api/v1/tasks/token-count` | Task 1 — local token counting + optional provider usage comparison |
| `POST` | `/api/v1/tasks/cost-estimate` | Task 2 — validated USD estimate from fixture price table |
| `POST` | `/api/v1/tasks/safe-truncate` | Task 3 — token-boundary truncation with Unicode & budget validation |
| `POST` | `/api/v1/tasks/chunk-text` | Task 4 — overlapping token-bounded chunking (50k-word fixture default) |
| `POST` | `/api/v1/tasks/divergence-report` | Task 5 — reproducible English, code, and Hindi measurements |
| `GET` | `/api/v1/runs` | Filterable paginated run history |
| `GET` | `/api/v1/runs/{run_id}` | Full run detail, result JSON, and traces |
| `GET` | `/api/v1/runs/{run_id}/traces` | Ordered sanitized trace events |
| `DELETE` | `/api/v1/runs/{run_id}` | Delete one run (cascades to result and traces) |
| `DELETE` | `/api/v1/runs?older_than_days=N` | Retention purge of runs older than `N` days |
| `GET` | `/api/v1/submission-status` | Live deliverable checklist and DB evidence summary |
