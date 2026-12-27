# CLI Guide (`python -m app.cli`)

The CLI (`backend/app/cli.py`) is a first-class deliverable that invokes the exact same reusable service modules as the FastAPI HTTP API. Run commands from `backend/` using the virtual environment interpreter (`.\.venv\Scripts\python.exe` on Windows PowerShell, or `.venv/bin/python` on macOS/Linux).

## Exit Codes

- `0` — Command succeeded and printed JSON output to `stdout`.
- `2` — Structured `AssessmentError` (validation, budget, provider, or encoding error); sanitized error JSON printed to `stderr`.
- `1` — Argument/unexpected failure.

## Common Persistence & Trace Flags

Supported on all five task subcommands:

- `--persist` — Writes the run, sanitized `input_summary`, validated `task_results`, and ordered `traces` to the configured `DATABASE_URL` (initializes tables automatically if running against a fresh SQLite file).
- `--trace-out <path>` — Writes a sanitized JSON trace bundle (`run_id`, `task_type`, `result_summary`, `traces`) to `<path>`, creating parent directories if needed. Large text fields (`truncated_text`, `measurements`, `encoding_matrix`, `chunks`) are excluded from `result_summary` in trace files.

---

## Subcommands

### 1. `token-count` (Task 1)

```powershell
.\.venv\Scripts\python.exe -m app.cli token-count `
  --text "Tokenisation converts Unicode text into integer subword IDs across o200k_base, cl100k_base, and p50k_base." `
  --encoding o200k_base `
  --compare-all `
  --persist `
  --trace-out ..\traces\01_token_count.json
```

Flags:
- `--text` *(required)* — Input string to tokenize.
- `--encoding` *(default: `o200k_base`)* — One of `o200k_base`, `cl100k_base`, `p50k_base`.
- `--compare-all` — Also measure across all three supported encodings.
- `--compare-with-provider` — Optional live call to `OPENAI_BASE_URL/chat/completions` (requires backend `OPENAI_API_KEY`).
- `--provider-model` — Optional model ID override (defaults to `OPENAI_DEFAULT_MODEL`).
- `--max-budget` — Pre-call input token budget limit.

### 2. `cost-estimate` (Task 2)

```powershell
.\.venv\Scripts\python.exe -m app.cli cost-estimate `
  --model gpt-4o-mini `
  --input-tokens 250000 `
  --output-tokens 50000 `
  --persist `
  --trace-out ..\traces\02_cost_estimate.json
```

Flags:
- `--model` *(required)* — Model ID in `PRICING_TABLE_PATH`.
- `--input-tokens` *(required, int ≥ 0)* — Estimated input token count.
- `--output-tokens` *(required, int ≥ 0)* — Estimated output token count.

### 3. `safe-truncate` (Task 3)

```powershell
.\.venv\Scripts\python.exe -m app.cli safe-truncate `
  --text "Safe truncation slices on token boundaries and preserves Unicode 🚀 नमस्ते दुनिया!" `
  --max-tokens 10 `
  --encoding o200k_base `
  --persist `
  --trace-out ..\traces\03_safe_truncate.json
```

Flags:
- `--text` *(required)* — Input string.
- `--max-tokens` *(required, int ≥ 0)* — Budget (`0` returns `""`; negative values fail with exit code `2`).
- `--encoding` *(default: `o200k_base`)*.

### 4. `chunk-text` (Task 4)

```powershell
.\.venv\Scripts\python.exe -m app.cli chunk-text `
  --use-fixture-50k `
  --encoding o200k_base `
  --chunk-size 512 `
  --overlap 64 `
  --persist `
  --trace-out ..\traces\04_chunk_50k.json
```

Flags:
- `--use-fixture-50k` — Uses the deterministic 50,000-word synthetic fixture (also used automatically if `--text` is omitted).
- `--text` — Custom input text instead of the fixture.
- `--encoding` *(default: `o200k_base`)*.
- `--chunk-size` *(default: `512`)* — Positive token cap per chunk.
- `--overlap` *(default: `64`)* — Non-negative overlap strictly smaller than `--chunk-size`.

### 5. `divergence-report` (Task 5)

```powershell
.\.venv\Scripts\python.exe -m app.cli divergence-report `
  --encoding o200k_base `
  --compare-all `
  --persist `
  --trace-out ..\traces\05_divergence_report.json
```

Flags:
- `--encoding` *(default: `o200k_base`)*.
- `--compare-all` — Includes the 9-row cross-encoding matrix alongside the primary encoding report.

### 6. `purge-runs` (Retention Maintenance)

```powershell
.\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30
```

Deletes persisted `runs` (and cascades to `task_results` and `traces`) older than the specified number of days and prints `{ "deleted_runs": <count>, "older_than_days": <N> }`.
