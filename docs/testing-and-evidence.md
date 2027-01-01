# Testing, Evidence & Secret Hygiene

All automated tests run **completely offline without API keys or network access**.

## Running Checks

```powershell
# 1. Backend unit, regression, CLI, DB, mocked-provider, and API integration tests + coverage gate
cd backend
.\.venv\Scripts\python.exe -m pytest -v --cov=app --cov=tokens --cov-branch --cov-fail-under=85 --cov-report=term-missing

# 2. Frontend Vitest unit/component tests + V8 coverage + production build
cd ..\frontend
npm run test:coverage
npm run build

# 3. Real browser E2E suite (Playwright Chromium) — requires running backend (8000) & frontend (5173)
npm run test:e2e

# 4. Repository secret-hygiene scanner
cd ..
backend\.venv\Scripts\python.exe scripts\secret_scan.py
```

## Current Verified Summary

- **Backend pytest:** **`197 passed, 1 warning in 7.53s`** — **`98.27%` combined line + branch coverage** (`1,405` statements, `12` missed; `270` branches, `13` partial; up from `79%` baseline / `46` tests).
  - `tokenizer.py` 100%, `token_count.py` 100%, `safe_truncate.py` 99%, `chunking.py` 100%, `cost_estimate.py` 100%, `pricing.py` 100%, `divergence_report.py` 100%, `agent_loop.py` 100%, `orchestrator.py` 100%, `sanitization.py` 100%, `tracing.py` 100%, `errors.py` 100%, `schemas.py` 100%, `cli.py` 96%, `openai_adapter.py` 97%, `db/session.py` 98%, `db/repositories.py` 98%, `main.py` 98%, `routes.py` 93%, `tokens.py` 95%.
- **Frontend Vitest + RTL (`frontend/src/**/*.test.*`):** **`20 passed / 6 files`** — **`98.75%` statements/lines, `78.4%` branch, `72.85%` functions** (up from `0%`).
- **Playwright Browser E2E (`frontend/e2e/app.spec.ts`):** **`1 passed (10.0s)`** verifying Workflows 1–8 against live FastAPI + Vite with zero unexpected console errors and zero mobile `390px` horizontal overflow. **9 full-page UI screenshots** saved under `evidence/verification/screenshots/`.
- **Isolated HTTP E2E (`scripts/e2e_verify.py`):** **`13/13 scenarios PASS`** (`traces/e2e_validation_report.json`).
- **Defects Caught & Fixed (`DEF-01`–`DEF-05`):** Documented with retest evidence in [MANUAL_VALIDATION.md](MANUAL_VALIDATION.md).

## Test Suite Inventory (Backend: 12 Files, 197 Tests | Frontend: 6 Files, 20 Tests)

| File | What It Verifies |
| --- | --- |
| `backend/tests/test_tokenizer.py` | 3 encodings, Telugu/Hindi/English/multilingual/HTML/JSON/code/special tokens, round-trip & raw `tiktoken` reference match, invalid token IDs regression (`DEF-01`) |
| `backend/tests/test_token_count.py` | Multi-encoding invariants, preview truncation, invalid budgets, pre-call budget block |
| `backend/tests/test_cost_estimate.py` | All 3 fixture models, zero tokens, unknown/blank model, negative/bool/float/over-cap, malformed/negative/non-finite pricing JSON |
| `backend/tests/test_safe_truncate.py` | Below/equal/+1 budget boundaries, multilingual/emoji/large text, round-trip adjustment loop, unpaired surrogates, zero/negative/bool/over-cap |
| `backend/tests/test_chunking.py` | Deterministic 50k fixture, cap verification, exact boundary, overlap continuity, previews, round-trip trim, `max_chunks` & loop caps |
| `backend/tests/test_divergence_report.py` | All 3 encodings, disclosed samples, 3×3 matrix, SVG/ASCII charts, no-matrix option |
| `backend/tests/test_provider_adapter.py` | Unconfigured, direct budget guard, `429`/`5xx` backoff, network error, timeout, `401`/`403`, `400`/`404`, non-JSON, invalid/inconsistent payloads, secret sanitizer |
| `backend/tests/test_api.py` | Root/health/meta, all 5 tasks + `agent-loop`, filters/purge, malformed JSON, extra fields, strict ints, 404s, standalone manifest fallback (`DEF-03`) |
| `backend/tests/test_cli.py` | All 7 CLI subcommands, SVG/ASCII/trace output, persistence, `AssessmentError` exit code `2` |
| `backend/tests/test_db_and_core.py` | Settings validators, errors, `TraceCollector` cap, `purge_old_runs` SQLite fix (`DEF-02`), unexpected exception tracking, degraded health |
| `backend/tests/test_agent_loop.py` | All 4 dynamic budget actions, all-fit completion, step limit, input validation |
| `backend/tests/test_tokens_facade.py` | Starter `tokens.py` API, `Encoding` object arg, `__main__` entrypoint |
| `frontend/src/**/*.test.*` | `App` (all 7 tabs + unreachable state), `client.ts` (errors/network), `OverviewChecklist`, `RunHistory` (filters/inspect/delete/errors), `TaskPanels` (all 5 panels + float passthrough `DEF-05`), `TraceViewer` |
| `frontend/e2e/app.spec.ts` | Live Chromium E2E across Workflows 1–8 + mobile overflow assertion + 9 screenshots |

> The single pytest warning is an upstream `StarletteDeprecationWarning` inside `fastapi.testclient` regarding `httpx`.

## Saved Sanitized Trace Artifacts (`traces/`)

| Trace File | Task | Highlight |
| --- | --- | --- |
| `traces/01_token_count.json` | `token_count` | 106 chars → 27 (`o200k_base`), 27 (`cl100k_base`), 30 (`p50k_base`); `network_call_made: false` |
| `traces/02_cost_estimate.json` | `cost_estimate` | `gpt-4o-mini` fixture, 250k in / 50k out → `$0.0675` estimated USD |
| `traces/03_safe_truncate.json` | `safe_truncate` | 17 → 10 tokens, `within_budget: true`, `unicode_valid: true`, `roundtrip_adjustment_steps: 0` |
| `traces/04_chunk_50k.json` | `chunk_text` | 50,000 words, 60,361 tokens → 135 chunks (min 329 / avg 510.64 / max 512, `all_within_cap: true`) |
| `traces/05_divergence_report.json` | `divergence_report` | English (41), Python code (72), Hindi Devanagari (71) under `o200k_base`, plus 3-encoding matrix |
| `traces/05_divergence_chart.svg` | `divergence_report` | Static vector grouped bar chart (chars, UTF-8 bytes, tokens) |
| `traces/06_stretch_agent_loop.json` | `agent_loop` (stretch) | All 4 dynamic decisions: `send_full`, `truncate_to_budget`, `chunk_and_select_first`, `halt_budget_exceeded` |
| `traces/e2e_validation_report.json` | HTTP E2E | `13/13` isolated HTTP scenarios PASS |
| `traces/guardrail_*.json` | guardrails (5 files) | Step limit, timeout, exponential backoff retry, budget rejection, response quarantine *(HTTP mocks tagged `simulated_transport: true`)* |

## Known Limitations

- Live OpenAI API comparison was not executed (no `OPENAI_API_KEY` present); provider paths are covered offline via `httpx.MockTransport`.
- Human sign-off on `docs/MANUAL_VALIDATION.md` remains `PENDING HUMAN VERIFICATION` until manually executed by a human reviewer.
- Pricing entries in `pricing.json` are explicitly labeled fixtures, not current vendor billing rates.
- Dev-only transitive `npm audit` advisories exist from `jsdom`/`vitest`; the production bundle is unaffected.
