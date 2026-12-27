# Database Schema, Migrations & Retention

Persistence is managed with SQLAlchemy 2.x (`backend/app/db/`) and Alembic (`backend/alembic/`). The schema is intentionally minimal and stores only evidence metadata, validated results, and sanitized traces — never secrets or raw user text by default.

## Supported Engines

| Mode | Driver / URL Example | Notes |
| --- | --- | --- |
| Local dev / tests | `sqlite:///./tokenization_assessment.db` | Foreign keys enforced via `PRAGMA foreign_keys=ON` connect hook |
| Docker / production | `postgresql+psycopg://user:pass@host:5432/db` | Uses `psycopg[binary]` (`3.3.11`) and `pool_pre_ping=True` |

## Tables

### `runs`

| Column | Type | Nullable | Description |
| --- | --- | :---: | --- |
| `id` | `VARCHAR(36)` PK | No | UUID string |
| `task_type` | `VARCHAR(64)` | No | `token_count`, `cost_estimate`, `safe_truncate`, `chunk_text`, `divergence_report` |
| `status` | `VARCHAR(24)` | No | `queued`, `running`, `succeeded`, `failed` |
| `started_at` | `DATETIME(tz)` | No | UTC start timestamp |
| `finished_at` | `DATETIME(tz)` | Yes | UTC finish timestamp |
| `duration_ms` | `FLOAT` | Yes | End-to-end run duration |
| `input_summary` | `JSON` | No | Sanitized metadata only (char/byte/word counts, 16-char SHA-256 prefix, params) |
| `implementation_version` | `VARCHAR(32)` | No | Backend version (`1.0.0`) |
| `encoding_name` | `VARCHAR(64)` | Yes | Encoding used (nullable for `cost_estimate`) |
| `error_category` | `VARCHAR(64)` | Yes | Category for failed runs (`validation`, `budget`, `provider_transient`, etc.) |
| `error_message` | `TEXT` | Yes | Sanitized error string (max 500 chars) |
| `created_at` | `DATETIME(tz)` | No | UTC creation timestamp |

Indexes: `ix_runs_task_type_created_at`, `ix_runs_status`, `ix_runs_created_at`.

### `task_results`

| Column | Type | Nullable | Description |
| --- | --- | :---: | --- |
| `id` | `INTEGER` PK | No | Auto-increment ID |
| `run_id` | `VARCHAR(36)` FK → `runs.id` | No | Unique, `ON DELETE CASCADE` |
| `result_json` | `JSON` | No | Validated, sanitized task output |
| `token_count` | `INTEGER` | Yes | Summary token count (`token_count`, `output_token_count`, or `total_tokens`) |
| `character_count` | `INTEGER` | Yes | Summary character count |
| `duration_ms` | `FLOAT` | Yes | Run duration |
| `estimated_cost_usd` | `FLOAT` | Yes | Populated for `cost_estimate` only |
| `config_snapshot` | `JSON` | No | Sanitized config/limits/pricing version snapshot |
| `created_at` | `DATETIME(tz)` | No | UTC timestamp |

Index: `ix_task_results_run_id`.

### `traces`

| Column | Type | Nullable | Description |
| --- | --- | :---: | --- |
| `id` | `INTEGER` PK | No | Auto-increment ID |
| `run_id` | `VARCHAR(36)` FK → `runs.id` | No | `ON DELETE CASCADE` |
| `sequence` | `INTEGER` | No | 1-based monotonic order within run |
| `timestamp` | `DATETIME(tz)` | No | UTC event timestamp |
| `event_type` | `VARCHAR(64)` | No | e.g. `run_started`, `local_token_count`, `provider_retry_scheduled`, `provider_response_quarantined` |
| `component` | `VARCHAR(128)` | No | Source module (`services.orchestrator`, `providers.openai_adapter`, etc.) |
| `duration_ms` | `FLOAT` | Yes | Event duration |
| `retry_count` | `INTEGER` | No | Retry attempt index (0 on initial attempt) |
| `timeout_ms` | `INTEGER` | Yes | Configured per-call network timeout when applicable |
| `budget_metadata` | `JSON` | No | Budget caps, observed tokens, `within_budget` flags |
| `details` | `JSON` | No | Sanitized structured event details |

Constraints & index: `UNIQUE(run_id, sequence)` (`uq_traces_run_id_sequence`), `ix_traces_run_id_sequence`.

## Privacy & Non-Persistence Policy

- `PERSIST_RAW_TEXT` defaults to `false`.
- Input text is summarized with `summarize_text_safely()` (`char_count`, `byte_count`, `word_count`, `sha256_prefix`, `raw_text_persisted: false`).
- Task 3 (`safe_truncate`) returns `truncated_text` in the HTTP/CLI response, but stores `"[not persisted by default — PERSIST_RAW_TEXT=false]"` plus `truncated_text_length` in `task_results.result_json`.
- Task 4 (`chunk_text`) never persists the 50,000-word synthetic fixture or raw chunk text.
- `app/core/sanitization.py` redacts secret keys (`api_key`, `authorization`, `bearer`, `cookie`, `secret`, `password`, etc.) and token-like substrings before persistence, while preserving legitimate numeric fields (`token_count`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `max_tokens`).

## Alembic Migrations

From `backend/`:

```powershell
# Apply all migrations
.\.venv\Scripts\alembic.exe upgrade head

# Check current revision
.\.venv\Scripts\alembic.exe current

# Roll back initial migration (destructive — verify backup first)
.\.venv\Scripts\alembic.exe downgrade base
```

`backend/alembic/env.py` reads `DATABASE_URL` dynamically from `app.core.config.get_settings()` and uses `render_as_batch=True` so migrations work identically on SQLite and PostgreSQL.

## Retention & Deletion

- **Single run:** `DELETE /api/v1/runs/{run_id}` (also available in the Run History UI). Cascades to `task_results` and `traces`.
- **Age-based purge (HTTP):** `DELETE /api/v1/runs?older_than_days=30`.
- **Age-based purge (CLI):** `.\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30`.
- Default configured retention setting: `default_retention_days = 30`.
