# Tasks, Algorithms & Guardrails

Every assessment task is implemented as a pure, testable Python module in `backend/app/services/`, independent of FastAPI and SQLAlchemy.

## Supported Encodings (`tokenizer.py`)

| Encoding | Description | Reference Model Families |
| --- | --- | --- |
| `o200k_base` *(default)* | 200k-token BPE vocabulary | `gpt-4o`, `gpt-4o-mini` (reference) |
| `cl100k_base` | 100k-token BPE vocabulary | `gpt-4`, `gpt-3.5-turbo` (reference) |
| `p50k_base` | 50k-token BPE vocabulary | `code-davinci-002`, `text-davinci-003` (reference) |

Invalid encoding names are rejected immediately with `ValidationError` (`unsupported_encoding`, non-retryable). If a vocabulary file cannot be loaded offline, `EncodingUnavailableError` (`503`) is raised.

---

## Task 1 — Token Counts (`token_count.py`)

- Always computes local offline counts via `tiktoken` (`disallowed_special=()`).
- Returns character count, UTF-8 byte count, word count, token count, `chars_per_token`, `tokens_per_char`, up to 64 preview token IDs, and an optional 3-encoding comparison.
- Explicitly labels output `measurement_label: "Local estimate (tiktoken offline BPE count)"` and `is_local_estimate: true`.
- Optional provider comparison (`compare_with_provider=true`):
  - **Enforces pre-call budget first:** if `local_token_count > max_input_tokens_budget`, raises `BudgetExceededError` without touching the network or retrying.
  - Only populates `provider_comparison.actual_usage` when a configured provider call succeeds and passes strict JSON/integer/sum validation (`total_tokens == prompt_tokens + completion_tokens`).
  - Notes that chat API `prompt_tokens` includes provider-side message framing tokens.

## Task 2 — Cost Estimate (`pricing.py`, `cost_estimate.py`)

- Loads and validates a versioned JSON pricing table (`backend/app/config/pricing.json`, overridable via `PRICING_TABLE_PATH`).
- Rejects malformed JSON, missing `models`, non-numeric/bool/negative/non-finite rates, unknown models, negative/bool/float token counts, and counts exceeding `MAX_COST_TOKENS`.
- Uses `Decimal` arithmetic: `(tokens * rate_per_1m) / 1_000_000`, rounded to 8 decimal places.
- Always marks output `is_estimate: true` and `label: "Estimated USD (local calculation — not billed provider usage)"`.

### Configured Pricing Fixture (`2026-fixture-v1`)

| Model ID | Input USD / 1M | Output USD / 1M | Default Encoding | `price_type` |
| --- | ---: | ---: | --- | --- |
| `gpt-4o-mini` | `$0.15` | `$0.60` | `o200k_base` | `assessment_fixture` (Topic 1 brief starter example) |
| `gpt-4o` | `$2.50` | `$10.00` | `o200k_base` | `illustrative_fixture` |
| `gpt-3.5-turbo` | `$0.50` | `$1.50` | `cl100k_base` | `illustrative_fixture` |

> All rows are explicitly labeled fixtures — not claims about current live vendor pricing.

## Task 3 — Safe Truncation (`safe_truncate.py`)

- Never slices raw UTF-8 bytes. Encodes text to token IDs, slices `tokens[:max_tokens]`, and decodes with `tiktoken`.
- Re-encodes decoded text and trims one token at a time (bounded by `min(slice_len, max_loop_iterations)`) if a rare BPE boundary causes re-encoded count to exceed `max_tokens`.
- Verifies strict UTF-8 round-trip (`unicode_valid: true`) and `output_token_count <= max_tokens`.
- Explicit edge-case contract:
  - `max_tokens < 0` → `ValidationError` (`negative_max_tokens`)
  - `max_tokens == 0` → `""`, `output_token_count=0`, `was_truncated=(original_tokens > 0)`
  - Empty input `""` → `""`, `original_token_count=0`, `output_token_count=0`, `was_truncated=false`
  - Invalid encoding → `ValidationError` (`unsupported_encoding`)
- Does not promise word-boundary alignment; guarantees valid Unicode within the token budget.

## Task 4 — Overlapping Chunks (`chunking.py`)

- `generate_50k_fixture(50_000)` produces a deterministic, reproducible 50,000-word synthetic prose fixture in memory (`sha256` prefix: `607ab5ed79181192`).
- Requires `1 <= chunk_size <= MAX_CHUNK_SIZE` and `0 <= overlap < chunk_size`.
- Computes `step_size = chunk_size - overlap` and fails fast with `BudgetExceededError` if estimated chunks exceed `MAX_CHUNKS` (`2000`) or `max_loop_iterations` (`5000`).
- Re-encodes every decoded chunk and trims back if needed so **every single chunk satisfies `token_count <= chunk_size`**.
- **Measured 50,000-word fixture run** (`o200k_base`, `chunk_size=512`, `overlap=64`): `392,830` chars, `60,361` tokens, `135` chunks, min `329`, avg `510.64`, max `512`, `roundtrip_trims=0`, `all_within_cap=true`.

## Task 5 — Divergence Report (`divergence_report.py`)

Uses three fixed, versioned, fully disclosed sample constants in `REPORT_SAMPLES` (returned verbatim in `measurements[].sample_text`):

1. **English Prose** (`english`) — 242 chars, 242 UTF-8 bytes
2. **Python Source Code** (`source_code`) — 297 chars, 297 UTF-8 bytes
3. **Hindi (Devanagari)** (`non_latin`) — 235 chars, **621 UTF-8 bytes**

### Measured Cross-Encoding Results

| Sample | `o200k_base` (chars/tok) | `cl100k_base` (chars/tok) | `p50k_base` (chars/tok) |
| --- | ---: | ---: | ---: |
| English Prose | 41 (5.902) | 41 (5.902) | 42 (5.762) |
| Python Source Code | 72 (4.125) | 72 (4.125) | 102 (2.912) |
| Hindi (Devanagari) | 71 (3.310) | 233 (1.009) | 376 (0.625) |

---

## Guardrails & Optional Provider Policy (`providers/openai_adapter.py`)

- **Hard limits (`Settings`):** `max_input_chars=500_000`, `max_input_bytes=1_000_000`, `max_token_budget=200_000`, `max_cost_tokens=100_000_000`, `max_chunk_size=16_384`, `max_chunks=2_000`, `max_loop_iterations=5_000`.
- **Network timeout:** `provider_timeout_seconds=10.0` per HTTP attempt (`httpx.Client(timeout=...)`).
- **Capped exponential backoff retries:** `min(base * 2**attempt, max_backoff)` with `provider_max_retries=2`, `base=0.5s`, `max=4.0s` — **only** for `httpx.TimeoutException`, `httpx.RequestError`, and HTTP `{429, 500, 502, 503, 504}`.
- **Never retried:** Validation failures, budget failures, `401`/`403` auth errors, `4xx` non-429 client errors, and invalid/quarantined provider payloads.
- **Response quarantine:** Non-JSON responses, missing `usage`, non-integer/bool/negative token fields, or `total_tokens != prompt_tokens + completion_tokens` emit a sanitized `provider_response_quarantined` trace event and raise `ProviderResponseQuarantinedError`.

---

## Reference Starter Facade (`backend/tokens.py`) & Stretch Task (`agent_loop.py`)

- **`backend/tokens.py`** exposes the starter brief signatures (`count_tokens`, `estimate_cost`, `truncate_to_budget`, `chunk`, `PRICES`, `ENC`) by delegating directly to `app.services.*` with zero duplicated logic.
- **`backend/app/services/agent_loop.py`** (Stretch Task, +5 bonus) wires token counting, cost estimation, safe truncation, and overlapping chunking into a step-limited agent loop (`python -m app.cli agent-loop`, `POST /api/v1/tasks/agent-loop`) that dynamically picks `send_full`, `truncate_to_budget`, `chunk_and_select_first`, or `halt_budget_exceeded`.
- **Guardrail trace artifacts:** `backend/scripts/generate_guardrail_evidence.py` produces all five sanitized guardrail traces under `traces/guardrail_*.json` plus `traces/06_stretch_agent_loop.json` (mocked HTTP transport scenarios are tagged `"simulated_transport": true`).
