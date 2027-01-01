# Testing Gap Analysis & Baseline Audit (Phase 1)

**Audit Date:** 2027-01-01  
**Baseline Commit:** `5784ecd` (plus local report docs)  
**Assessment Concerns Addressed:**
- **Concern 2 — Insufficient Testing Coverage:** Baseline had 46 backend tests (79% combined line+branch coverage) and 0 frontend tests (0% coverage), with `app/cli.py` at 0%, `app/db/session.py` at 67%, `app/services/pricing.py` at 72%, and `tokenizer.py` / `safe_truncate.py` / `openai_adapter.py` at 80%.
- **Concern 3 — Limited Manual and End-to-End Validation:** Missing reproducible E2E workflow scripts/logs covering frontend + live API + DB persistence + negative/error flows + manual QA checklist.

---

## 1. Baseline Test Execution & Coverage

Command executed from `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov=tokens --cov-branch --cov-report=term-missing -q
```

**Baseline Summary:**
- **Backend pytest:** `46 passed, 1 warning in 4.34s`
- **Backend Coverage (line + branch):** **79%** (`1384` statements, `250` missed, `260` branches, `57` partial)
- **Frontend Tests:** **None configured** (0 tests, 0% coverage; `vitest` / `@testing-library/react` not installed)

| Module | Stmts | Miss | Branch | BrPart | Baseline Cover | Missing Lines |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `app/cli.py` | 139 | 139 | 24 | 0 | **0%** | 11–306 |
| `app/db/session.py` | 41 | 11 | 8 | 1 | **67%** | 26→33, 49–51, 63–67, 73–76 |
| `app/services/pricing.py` | 34 | 8 | 16 | 6 | **72%** | 15, 32, 38–39, 45, 49, 57, 59 |
| `app/providers/openai_adapter.py` | 100 | 18 | 26 | 5 | **80%** | 37, 103, 157–175, 217, 220–228, 235–244, 292 |
| `app/services/safe_truncate.py` | 56 | 9 | 14 | 5 | **80%** | 25–26, 60, 68, 83–85, 91→101, 99–100 |
| `app/services/tokenizer.py` | 38 | 5 | 12 | 5 | **80%** | 41, 79, 81, 83, 90 |
| `app/api/routes.py` | 105 | 11 | 10 | 3 | **84%** | 97–98, 296, 385–417, 474–475, 485→487, 489–492 |
| `app/db/repositories.py` | 98 | 12 | 20 | 6 | **85%** | 28, 150, 152, 163–164, 186, 198, 205–209 |
| `tokens.py` | 35 | 4 | 4 | 2 | **85%** | 19, 92–106 |
| `app/services/chunking.py` | 90 | 8 | 30 | 6 | **88%** | 38, 83, 105, 138→176, 141, 153–156 |
| `app/core/sanitization.py` | 41 | 3 | 20 | 3 | **90%** | 50, 57, 73 |
| `app/main.py` | 39 | 3 | 2 | 1 | **90%** | 31→33, 66–76, 92 |
| `app/services/agent_loop.py` | 71 | 4 | 20 | 5 | **90%** | 50, 52, 54, 56, 82→207 |
| `app/services/orchestrator.py` | 42 | 5 | 8 | 0 | **90%** | 103–119 |
| `app/services/token_count.py` | 49 | 3 | 14 | 3 | **90%** | 59, 64, 149 |
| `app/services/cost_estimate.py` | 38 | 2 | 10 | 2 | **92%** | 31, 55 |
| `app/core/config.py` | 57 | 2 | 4 | 2 | **93%** | 17, 79 |
| `app/core/tracing.py` | 36 | 1 | 2 | 1 | **95%** | 64 |
| `app/core/errors.py` | 41 | 1 | 0 | 0 | **98%** | 74 |
| `app/db/models.py` | 53 | 1 | 0 | 0 | **98%** | 25 |
| `app/services/divergence_report.py` | 91 | 0 | 16 | 1 | **99%** | 206→223 |
| `app/api/schemas.py` | 87 | 0 | 0 | 0 | **100%** | — |
| `frontend/src/*` | — | — | — | — | **0%** | All components & API client untested |

---

## 2. Detailed Module-by-Module Gap Analysis

| Module | Existing Functionality | Existing Tests | Current Cover | Missing Test Scenarios | Risk | Recommended Improvement | Priority |
| --- | --- | --- | ---: | --- | :---: | --- | :---: |
| `app/services/tokenizer.py` | 3 encodings (`o200k_base`, `cl100k_base`, `p50k_base`), validation, encode/decode | Indirect via task tests | 80% | Telugu/Hindi/multilingual/HTML/JSON/code/special tokens (`<\|endoftext\|>`); round-trip decode invariant; determinism; cross-encoding vocabulary divergence; empty/whitespace/non-string encoding; `max_chars`/`max_bytes` overflow; **invalid token IDs on `decode_tokens()`** | **High** | Add `test_tokenizer.py` + fix unhandled `OverflowError`/`KeyError`/`TypeError` in `decode_tokens()` | **P0** |
| `app/services/safe_truncate.py` | Token-boundary truncation, UTF-8 validity, round-trip trim loop | 5 tests | 80% | Input below budget (preserved verbatim), equal to budget, budget+1 token, bool/float/over-cap `max_tokens`, unpaired surrogate Unicode check, large text, Telugu/Hindi/emoji/newlines/tabs/HTML/JSON/code, forced round-trip adjustment path | **High** | Expand `test_safe_truncate.py` across all boundaries, scripts & error paths | **P0** |
| `app/services/token_count.py` | Local counting, char/byte/word ratios, 3-encoding comparison, pre-call budget check, provider delegation | 6 tests | 90% | Telugu, Hindi, multilingual, whitespace-only, single char, repeated chars, tabs/newlines, HTML, JSON, code, special token string; invalid `max_input_tokens_budget` (`0`, `-1`, `True`, `> max_token_budget`); blank `provider_model`; preview truncation (`> 64` tokens); exact token-count == `len(encode_text())` invariant | **High** | Expand `test_token_count.py` | **P0** |
| `app/providers/openai_adapter.py` | Optional OpenAI usage call with timeout, capped backoff, auth handling, quarantine | 9 tests | 80% | Non-dict JSON body (`[]`), non-JSON 200 HTML response, `httpx.RequestError` network error retry exhaustion & recovery, `403` auth error, `429`/`500`/`502`/`504` transient codes, non-429 `400`/`404` client error, bool token count (`True`), direct adapter `local_token_count > max_input_tokens_budget` guard | **High** | Expand `test_provider_adapter.py` to cover every error/status/quarantine branch | **P0** |
| `app/services/pricing.py` & `cost_estimate.py` | Versioned JSON pricing loader, Decimal USD calculation | 8 tests | 72% / 92% | Missing file, malformed JSON, non-object root, empty/missing `models`, blank model ID, non-object entry, bool/string/NaN/Inf rates, blank model name, `> max_cost_tokens`, `gpt-4o` and `gpt-3.5-turbo` fixture calculations | **Medium** | Expand `test_cost_estimate.py` | **P1** |
| `app/services/chunking.py` | Deterministic 50k fixture, overlapping token-bounded chunks, round-trip safeguard | 8 tests | 88% | `word_count < 1`, `chunk_size > max_chunk_size`, `use_fixture_50k=False` with `text=None`, empty custom text, exact boundary `len(tokens) == chunk_size`, multilingual/Telugu/Hindi chunking, `include_chunk_previews=True`, overlap continuity verification, loop cap & forced round-trip trim branch | **Medium** | Expand `test_chunking.py` | **P1** |
| `app/api/routes.py` & `app/main.py` | FastAPI `/`, `/api/v1/*`, CORS, validation error handler, exception mapping | 3 tests | 84% / 90% | `GET /`, `POST /api/v1/tasks/agent-loop`, `DELETE /api/v1/runs?older_than_days=N`, `GET /api/v1/runs` with `task_type`/`status`/`limit`/`offset`, `404` on missing `run_id` (`GET /runs/{id}`, `/traces`, `DELETE`), malformed JSON body, extra unexpected fields (`extra="forbid"`), strict int validation (`"10"`, `true`, `1.5`), DB health degraded branch | **High** | Expand `test_api.py` covering every route, method, schema, and error code | **P0** |
| `app/cli.py` | All 5 tasks + `agent-loop` + `purge-runs`, `--persist`, `--trace-out`, `--chart-out`, `--ascii-chart` | **0 tests** | **0%** | Every subcommand happy path, exit code `0`, `--trace-out` JSON bundle, `--chart-out` SVG, `--ascii-chart` stderr, `--persist` SQLite write, `AssessmentError` exit code `2` | **High** | Add `tests/test_cli.py` testing all 7 CLI subcommands + error exit path | **P0** |
| `app/db/repositories.py` & `app/db/session.py` | SQLAlchemy session factory, CRUD, filtering, cascade delete, retention purge | Indirect only | 85% / 67% | `get_session_factory`, `get_db`, `reset_engine`, `NotFoundError` on missing run/traces/delete, `purge_old_runs` actually removing aged rows while preserving recent rows, `list_runs` filters/pagination, `_parse_timestamp` with `datetime` | **Medium** | Add `test_db_and_core.py` | **P1** |
| `app/core/config.py`, `sanitization.py`, `tracing.py`, `errors.py` | Settings, redaction, TraceCollector, typed errors | 1 sanitizer test | 90%–98% | Relative `pricing_table_path`, `cors_origin_list`, `provider_configured` blank string, `VERCEL` env defaults, `max_depth_reached`, list truncation (`>100`), non-primitive fallback, `ghp_`/`AKIA` regexes, `summarize_text_safely`, `TraceCollector` `max_events` cap, `EncodingUnavailableError` | **Medium** | Add tests in `test_db_and_core.py` | **P1** |
| `app/services/orchestrator.py` | Run lifecycle tracking, metric extraction, error recording | Indirect | 90% | Unexpected non-`AssessmentError` exception persisted cleanly as `error_category="unexpected"` and re-raised | **Medium** | Add test in `test_db_and_core.py` | **P1** |
| `app/services/agent_loop.py` | Stretch task dynamic budgeting & step limit | 3 tests | 90% | Invalid `steps`, invalid `per_step_token_budget`, invalid `max_steps`, invalid `total_usd_budget`, exact all-fit completion (no halt) | **Low** | Expand `test_agent_loop.py` | **P2** |
| `app/services/divergence_report.py` | 3-sample measurement, SVG/ASCII charts, 9-row matrix | 2 tests | 99% | `compare_all_encodings=False` branch (empty `encoding_matrix`), `o200k_base` and `p50k_base` exact invariants | **Low** | Expand `test_divergence_report.py` | **P2** |
| `tokens.py` | Starter-compatible facade | 2 tests | 85% | Passing `Encoding` object (`enc=tokens.ENC`), `chunk()` with custom encoding, CLI `runpy` smoke check | **Low** | Expand `test_tokens_facade.py` | **P2** |
| `frontend/src/*` | Dashboard, 5 task panels, RunHistory, TraceViewer, API client | **0 tests** | **0%** | Vitest + React Testing Library tests for `App`, `OverviewChecklist`, `TokenCountPanel`, `CostEstimatePanel`, `SafeTruncatePanel`, `ChunkTextPanel`, `DivergenceReportPanel`, `RunHistory`, `TraceViewer`, and `api/client.ts` (success, validation error, network failure, loading, empty states, Recharts mock) | **High** | Install Vitest + RTL and add comprehensive component + API client tests | **P0** |

---

## 3. Defects & Regression Risks Identified During Audit

1. **Defect #1 (HIGH) — `backend/app/services/tokenizer.py::decode_tokens` crashes with raw exceptions on invalid token IDs:**
   - `decode_tokens([-1], "o200k_base")` raises `OverflowError: can't convert negative int to unsigned`.
   - `decode_tokens([999999999], "o200k_base")` raises `KeyError: 'Invalid token for decoding: 999999999'`.
   - `decode_tokens(["bad"], "o200k_base")` raises `TypeError`.
   - `decode_tokens("not_a_list", "o200k_base")` raises `TypeError`.
   - **Remediation:** Reproduce with failing regression test, then validate token list type/element types (non-bool non-negative `int`) and catch `tiktoken` decode errors (`KeyError`, `OverflowError`, `ValueError`), raising typed `ValidationError` (`invalid_token_id` / `invalid_tokens`).
2. **Observation #2 (LOW — documented, no UI change):** `CostEstimatePanel` and `SafeTruncatePanel` call `Math.trunc(...)` before sending numeric inputs to the backend, so typing a decimal like `10.5` silently truncates to `10` client-side. Documented here; backend strict validation properly rejects floats sent directly to `/api/v1/*`.
3. **Observation #3 (LOW — noted):** `backend/app/services/safe_truncate.py` does not expose a reserved output-token parameter (system-message overhead / reserved output tokens live in `agent_loop.py` and `cost_estimate.py`). Tests reflect the actual implemented contract without fabricating unsupported features.
4. **Observation #4 (LOW — noted):** `frontend/src/components/OverviewChecklist.tsx` and `RunHistory.tsx` cover all 5 core tasks; the Stretch `agent_loop` is exposed via API (`POST /api/v1/tasks/agent-loop`) and CLI (`python -m app.cli agent-loop`), not a separate UI tab.

---

## 4. Target Coverage Plan

| Area | Baseline | Target | Planned Action |
| --- | ---: | ---: | --- |
| Core tokenization (`tokenizer.py`, `token_count.py`) | 80% / 90% | 95%+ | Add `test_tokenizer.py`, expand `test_token_count.py`, fix `decode_tokens` validation |
| Safe truncation (`safe_truncate.py`) | 80% | 95%+ | Expand `test_safe_truncate.py` (all boundaries, scripts, errors, round-trip) |
| Pricing & cost (`pricing.py`, `cost_estimate.py`) | 72% / 92% | 95%+ | Expand `test_cost_estimate.py` |
| Backend API (`routes.py`, `main.py`, `schemas.py`) | 84% / 90% / 100% | 90%+ | Expand `test_api.py` (all routes, negative/boundary/malformed JSON/filters) |
| Error handling & provider (`errors.py`, `openai_adapter.py`, `sanitization.py`) | 98% / 80% / 90% | 90%+ | Expand `test_provider_adapter.py`, add `test_db_and_core.py` |
| CLI (`app/cli.py`) | 0% | 85%+ | Add `test_cli.py` |
| Overall backend | **79%** | **85%+ (aim 92%+)** | Combine all suites with line + branch coverage |
| Frontend (`frontend/src/*`) | **0%** | **80%+** | Add Vitest + RTL tests across components & `api/client.ts` |
