# HTTP API Reference (`/api/v1`)

The backend exposes a versioned FastAPI HTTP API documented live via OpenAPI/Swagger at `http://localhost:8000/docs` when running. All task endpoints execute the exact same pure service modules used by the CLI.

- **Base URL (default):** `http://localhost:8000`
- **API Prefix:** `/api/v1`
- **Content Type:** `application/json`
- **Request Validation:** All request models inherit from `StrictRequest` (`extra="forbid"`), rejecting unknown fields.

## Stable Error Envelope

Domain errors (`AssessmentError`) and FastAPI request validation errors (`RequestValidationError`) return a consistent envelope:

```json
{
  "error": {
    "code": "unknown_model",
    "category": "validation",
    "message": "Unknown model 'bad-model'. Available models: gpt-4o-mini, gpt-4o, gpt-3.5-turbo.",
    "retryable": false,
    "details": {
      "model": "bad-model",
      "available_models": ["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"]
    }
  },
  "run_id": "2c8b2f80-1234-4e89-9a0b-000000000000"
}
```

### Error Categories & HTTP Status Codes

| Exception Class | `category` | HTTP Status | `retryable` | Example Codes |
| --- | --- | ---: | :---: | --- |
| `ValidationError` | `validation` | `422` | `false` | `invalid_encoding`, `unsupported_encoding`, `unknown_model`, `negative_token_count`, `negative_max_tokens`, `overlap_not_smaller_than_chunk_size` |
| `BudgetExceededError` | `budget` | `400` | `false` | `pre_call_budget_exceeded`, `max_chunks_exceeded`, `chunk_loop_limit_exceeded` |
| `ProviderNotConfiguredError` | `configuration` | `400` | `false` | `provider_not_configured` |
| `NotFoundError` | `not_found` | `404` | `false` | `not_found` |
| `ProviderAuthError` | `provider_auth` | `502` | `false` | `provider_auth_error` |
| `ProviderResponseQuarantinedError` | `provider_invalid_response` | `502` | `false` | `provider_response_quarantined` |
| `ProviderTransientError` | `provider_transient` | `502` | `true` | `provider_transient_error` |
| `ProviderTimeoutError` | `provider_transient` | `504` | `true` | `provider_timeout` |
| `EncodingUnavailableError` | `dependency` | `503` | `false` | `encoding_unavailable` |

> Domain failures that occur after a run record is created are persisted with `status="failed"` and return the created `run_id` in the error envelope so learners can inspect the failure trace.

---

## System & Submission Endpoints

### `GET /`

Basic service discovery returning `service`, `version`, `docs`, and `api_prefix`.

### `GET /api/v1/health`

Returns API health, database connectivity/dialect, whether `OPENAI_API_KEY` is configured (boolean only — never returns the key), and `persist_raw_text`.

```json
{
  "status": "ok",
  "version": "1.0.0",
  "environment": "development",
  "database": { "connected": true, "dialect": "sqlite" },
  "provider_configured": false,
  "persist_raw_text": false
}
```

### `GET /api/v1/meta`

Returns supported `encodings`, active runtime `limits`, validated `pricing` fixture table, and the 5-task catalog (`task_type`, `title`, `cli_command`, `test_ref`).

### `GET /api/v1/submission-status`

Inspects workspace files, `traces/` JSON artifacts, and persisted DB run counts across all 5 required tasks. Returns:

- `checklist[]`: `{ id, label, ok, detail, files? }` (7 items: `source_modules`, `automated_tests`, `run_evidence`, `pinned_dependencies`, `sanitized_traces`, `readme_reflection`, `migrations`)
- `completed_items`, `total_items`
- `tasks[]`: `{ task_type, succeeded_runs, failed_runs, latest_run_id, latest_status, latest_at }`
- `trace_files[]`

---

## Task Endpoints

Every task endpoint returns a `TaskRunResponse`:

```json
{
  "run_id": "<uuid>",
  "task_type": "<task_type>",
  "status": "succeeded",
  "result": { "...": "validated task output" },
  "traces": [
    {
      "sequence": 1,
      "timestamp": "2026-12-27T06:20:11.127497+00:00",
      "event_type": "run_started",
      "component": "services.orchestrator",
      "duration_ms": null,
      "retry_count": 0,
      "timeout_ms": null,
      "budget_metadata": {},
      "details": {}
    }
  ]
}
```

### `POST /api/v1/tasks/token-count` (Task 1)

| Field | Type | Default | Constraints |
| --- | --- | --- | --- |
| `text` | `string` | `""` | Max `MAX_INPUT_CHARS` / `MAX_INPUT_BYTES` |
| `encoding_name` | `string` | `"o200k_base"` | `o200k_base`, `cl100k_base`, `p50k_base` |
| `include_all_encodings` | `bool` | `true` | Adds 3-encoding comparison table |
| `compare_with_provider` | `bool` | `false` | Requires backend `OPENAI_API_KEY`; enforces pre-call budget |
| `provider_model` | `string \| null` | `null` | Defaults to `OPENAI_DEFAULT_MODEL` |
| `max_input_tokens_budget` | `int \| null` | `null` | `>= 1`, `<= MAX_TOKEN_BUDGET`; defaults to `PROVIDER_MAX_INPUT_TOKENS_BUDGET` |

Result clearly marks `is_local_estimate: true` and keeps `provider_comparison.actual_usage` as `null` unless a real provider API call succeeded and passed validation.

### `POST /api/v1/tasks/cost-estimate` (Task 2)

| Field | Type | Default | Constraints |
| --- | --- | --- | --- |
| `model` | `string` | *(required)* | Must exist in configured pricing table |
| `input_tokens` | `int` (strict) | *(required)* | `>= 0`, `<= MAX_COST_TOKENS`; bool/float rejected |
| `output_tokens` | `int` (strict) | *(required)* | `>= 0`, `<= MAX_COST_TOKENS`; bool/float rejected |

Result sets `is_estimate: true`, `label: "Estimated USD (local calculation — not billed provider usage)"`, `rates` metadata (`price_type`, `source`, `as_of`), `estimated_input_usd`, `estimated_output_usd`, `estimated_total_usd`, `pricing_table_version`, and `disclaimer`.

### `POST /api/v1/tasks/safe-truncate` (Task 3)

| Field | Type | Default | Constraints |
| --- | --- | --- | --- |
| `text` | `string` | `""` | Max `MAX_INPUT_CHARS` / `MAX_INPUT_BYTES` |
| `max_tokens` | `int` (strict) | *(required)* | `>= 0`, `<= MAX_TOKEN_BUDGET`; negative rejected |
| `encoding_name` | `string` | `"o200k_base"` | `o200k_base`, `cl100k_base`, `p50k_base` |

Returns `truncated_text` in the HTTP response along with `within_budget`, `unicode_valid`, `was_truncated`, and `roundtrip_adjustment_steps`. When `PERSIST_RAW_TEXT=false`, the persisted `task_results.result_json` replaces `truncated_text` with a placeholder and keeps `truncated_text_length`.

### `POST /api/v1/tasks/chunk-text` (Task 4)

| Field | Type | Default | Constraints |
| --- | --- | --- | --- |
| `use_fixture_50k` | `bool` | `true` | Uses deterministic 50,000-word synthetic fixture |
| `text` | `string \| null` | `null` | Required when `use_fixture_50k=false` |
| `encoding_name` | `string` | `"o200k_base"` | `o200k_base`, `cl100k_base`, `p50k_base` |
| `chunk_size` | `int` (strict) | `512` | `1 <= chunk_size <= MAX_CHUNK_SIZE` |
| `overlap` | `int` (strict) | `64` | `0 <= overlap < chunk_size` |
| `include_chunk_previews` | `bool` | `false` | Optional 120-char previews for first 20 chunks |

Returns chunk statistics (`chunk_count`, `min_chunk_tokens`, `max_chunk_tokens`, `avg_chunk_tokens`, `all_within_cap`, `step_size`, `source_sha256_prefix`, `raw_text_persisted: false`) and up to 120 chunk entries (`chunks[:100] + chunks[-20:]` when larger) while verifying all chunks.

### `POST /api/v1/tasks/divergence-report` (Task 5)

| Field | Type | Default | Constraints |
| --- | --- | --- | --- |
| `encoding_name` | `string` | `"o200k_base"` | Primary encoding |
| `compare_all_encodings` | `bool` | `true` | Adds 9-row cross-encoding matrix |

Returns `measurements[]` (with verbatim `sample_text`), `chart_series[]`, `encoding_matrix[]`, dynamically computed `explanation`, and `sample_disclosure`.

---

## Run History, Traces & Retention Endpoints

### `GET /api/v1/runs`

Query parameters: `task_type` (optional), `status` (optional), `limit` (`1–200`, default `50`), `offset` (`>= 0`, default `0`). Returns `{ items, total, limit, offset }`.

### `GET /api/v1/runs/{run_id}`

Returns `{ run, result_json, config_snapshot, traces }`. Returns `404` if not found.

### `GET /api/v1/runs/{run_id}/traces`

Returns `{ run_id, traces }` ordered by `sequence ASC`. Returns `404` if not found.

### `DELETE /api/v1/runs/{run_id}`

Deletes one run and cascades to its `task_results` and `traces`. Returns `{ deleted: true, run_id, deleted_count: 1 }`.

### `DELETE /api/v1/runs?older_than_days={N}`

Deletes all runs with `created_at` older than `N` days (`0–3650`). Returns `{ deleted: true, run_id: null, deleted_count }`.
