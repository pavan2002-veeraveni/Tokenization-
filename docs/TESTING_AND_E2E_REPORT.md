# Comprehensive Testing, Coverage & End-to-End Validation Report

**Date:** 2027-01-01  
**Concerns Resolved:**
- **Concern 2 — Insufficient Testing Coverage:** Expanded backend tests from **46 → 196 passing tests** (`79% → 98%` combined line + branch coverage), added **Vitest + React Testing Library** (`0 → 19 passing tests`, `97.22%` line/statement coverage), and fixed **2 genuine defects** via failing-first regression tests.
- **Concern 3 — Limited Manual and End-to-End Validation:** Added reproducible live HTTP end-to-end verification ([`scripts/e2e_verify.py`](../scripts/e2e_verify.py)), saved evidence bundle ([`traces/e2e_validation_report.json`](../traces/e2e_validation_report.json) — **13/13 scenarios PASS**), plus live Vercel production smoke verification and a manual QA checklist.

---

## 1. Baseline vs. Final Test Coverage

### Backend (`pytest --cov=app --cov=tokens --cov-branch`)

| Metric | Baseline | Final | Delta |
| --- | ---: | ---: | ---: |
| Total backend tests | 46 | **196** | **+150 (+326%)** |
| Backend combined line + branch coverage | 79% (`250` miss, `57` partial) | **98%** (`12` miss, `14` partial) | **+19 pts** |

| Module | Baseline Cover | Final Cover | Recommended Target | Status |
| --- | ---: | ---: | ---: | :---: |
| `app/services/tokenizer.py` | 80% | **100%** | 95%+ | Exceeded |
| `app/services/token_count.py` | 90% | **100%** | 95%+ | Exceeded |
| `app/services/safe_truncate.py` | 80% | **99%** | 95%+ | Exceeded |
| `app/services/chunking.py` | 88% | **100%** | 95%+ | Exceeded |
| `app/services/cost_estimate.py` | 92% | **100%** | 95%+ | Exceeded |
| `app/services/pricing.py` | 72% | **100%** | 95%+ | Exceeded |
| `app/services/divergence_report.py` | 99% | **100%** | 95%+ | Exceeded |
| `app/services/agent_loop.py` | 90% | **100%** | 95%+ | Exceeded |
| `app/services/orchestrator.py` | 90% | **100%** | 90%+ | Exceeded |
| `app/core/errors.py` | 98% | **100%** | 90%+ | Exceeded |
| `app/core/sanitization.py` | 90% | **100%** | 95%+ | Exceeded |
| `app/core/tracing.py` | 95% | **100%** | 90%+ | Exceeded |
| `app/core/config.py` | 93% | **97%** | 90%+ | Exceeded |
| `app/providers/openai_adapter.py` | 80% | **97%** | 90%+ | Exceeded |
| `app/api/schemas.py` | 100% | **100%** | 95%+ | Exceeded |
| `app/api/routes.py` | 84% | **91%** | 90%+ | Met |
| `app/main.py` | 90% | **98%** | 90%+ | Exceeded |
| `app/db/session.py` | 67% | **98%** | 85%+ | Exceeded |
| `app/db/repositories.py` | 85% | **98%** | 85%+ | Exceeded |
| `app/db/models.py` | 98% | **98%** | 85%+ | Exceeded |
| `app/cli.py` | **0%** | **96%** | 85%+ | Exceeded |
| `tokens.py` | 85% | **95%** | 95%+ | Met |
| **TOTAL (Backend)** | **79%** | **98%** | **85%+** | **Exceeded** |

### Frontend (`vitest run --coverage`, V8)

| File | Baseline | Final Stmts / Lines | Branch | Funcs |
| --- | ---: | ---: | ---: | ---: |
| `src/api/client.ts` | 0% | **100%** | 85.18% | 100% |
| `src/components/TraceViewer.tsx` | 0% | **100%** | 83.33% | 100% |
| `src/components/OverviewChecklist.tsx` | 0% | **98.88%** | 73.33% | 100% |
| `src/components/TaskPanels.tsx` | 0% | **97.05%** | 64.04% | 55.88% |
| `src/App.tsx` | 0% | **96.07%** | 74.19% | 22.22% |
| `src/components/RunHistory.tsx` | 0% | **94.41%** | 53.84% | 66.66% |
| **All files (19 tests / 6 files)** | **0%** | **97.22%** | **70.04%** | **64.28%** |

> All recommended engineering targets (80%+ frontend, 85%+ overall backend, 95%+ core tokenization/encoding/decoding/truncation, 90%+ API/error handling) are met or exceeded.

---

## 2. Real Defects Discovered, Reproduced & Fixed

### Defect #1 — Unhandled raw exceptions in `decode_tokens()`
- **File:** [`backend/app/services/tokenizer.py`](../backend/app/services/tokenizer.py)
- **Reproduction:** `tests/test_tokenizer.py::test_decode_tokens_rejects_invalid_token_ids` failed across all 7 inputs before the fix (`[-1]` → `OverflowError`, `[999_999_999]` → `KeyError`, `["bad"]` / `"not_a_list"` / `None` → `TypeError`, `[True]` / `[1.5]` not rejected as `ValidationError`).
- **Root Cause:** `decode_tokens()` delegated directly to `enc.decode(tokens)` with no type/range check or error mapping.
- **Minimal Fix:** Validated sequence type (`list`/`tuple`), validated each token ID is a non-bool non-negative `int`, and caught `(KeyError, OverflowError, ValueError)` to raise typed `ValidationError` (`invalid_tokens` / `invalid_token_id`).
- **Verification:** Re-ran `pytest` — all 7 regression cases pass cleanly.

### Defect #2 — `TypeError` in `purge_old_runs()` on SQLite
- **File:** [`backend/app/db/repositories.py`](../backend/app/db/repositories.py)
- **Reproduction:** `tests/test_db_and_core.py::test_db_session_repositories_purge_and_unexpected_exception` raised `TypeError: can't compare offset-naive and offset-aware datetimes`.
- **Root Cause:** SQLite drops timezone offsets on `DateTime(timezone=True)` columns; SQLAlchemy's default `synchronize_session="evaluate"` attempted in-Python comparison between naive ORM timestamps and the UTC-aware `cutoff`.
- **Minimal Fix:** Passed `.execution_options(synchronize_session=False)` on the bulk `delete(Run)` statement followed by `db.expire_all()`.
- **Verification:** Re-ran `pytest` and live `E2E-13` — purge deletes aged rows cleanly while preserving recent rows.

---

## 3. End-to-End Validation Results (`scripts/e2e_verify.py`)

Executed against an isolated FastAPI server migrated via `alembic upgrade head` (`PERSIST_RAW_TEXT=false`, `OPENAI_API_KEY=""`). Saved machine-readable evidence: [`traces/e2e_validation_report.json`](../traces/e2e_validation_report.json).

| Scenario | Description | Status | Duration |
| --- | --- | :---: | ---: |
| `E2E-01` | Health & DB readiness (`status=ok`, `persist_raw_text=false`) | PASS | 2919.19 ms |
| `E2E-02` | Metadata & encodings catalog (3 encodings) | PASS | 8.45 ms |
| `E2E-03` | Task 1 multilingual token count (English, Hindi, Telugu, Emoji) | PASS | 866.10 ms |
| `E2E-04` | Task 2 cost estimate (`gpt-4o-mini`, 250k/50k → `$0.0675`) | PASS | 37.17 ms |
| `E2E-05` | Task 3 safe truncation + verified raw text NOT persisted in DB | PASS | 58.58 ms |
| `E2E-06` | Task 4 overlapping chunking (50,000-word fixture, all within cap) | PASS | 119.73 ms |
| `E2E-07` | Task 5 divergence report (3 disclosed scripts × 3 encodings) | PASS | 30.77 ms |
| `E2E-08` | Stretch task token-budgeted agent loop (dynamic switching & halt) | PASS | 35.89 ms |
| `E2E-09` | Negative: unknown model returns `422` & persists failed run | PASS | 25.66 ms |
| `E2E-10` | Negative: pre-call token budget blocks network (`400`) | PASS | 24.54 ms |
| `E2E-11` | Negative: malformed JSON returns `422` envelope | PASS | 2.12 ms |
| `E2E-12` | Submission status checklist reports `7/7` ready | PASS | 31.74 ms |
| `E2E-13` | Single-run cascade delete + retention purge leaves `0` rows | PASS | 65.56 ms |

**Live Vercel Production Smoke Verification (`https://tokenization-blush.vercel.app`, commit `5784ecd`):**
- `GET /` (`200`), `GET /runs` (`200` SPA deep-link), `GET /docs` (`200`), `GET /api/v1/health` (`200`, `ok`), all 5 task endpoints + `agent-loop` (`200`, `succeeded`), `GET /api/v1/runs?limit=5` (`200`, `7` runs persisted in warm instance), `0` runtime error logs.

---

## 4. Manual QA Checklist (Repeatable)

1. Start local stack (`alembic upgrade head` → `uvicorn app.main:app --port 8000`; `npm run dev` in `frontend/`) or open `https://tokenization-blush.vercel.app`.
2. **Overview tab:** Confirm `Connected`, `No raw user text persisted`, and `7/7` checklist status.
3. **Task 1 — Token Counts:** Test English, Telugu (`తెలుగు`), Hindi (`हिंदी`), emoji (`🚀`), and whitespace; toggle *Compare all 3 encodings*; confirm provider toggle is disabled when `OPENAI_API_KEY` is unset.
4. **Task 2 — Cost Estimate:** Verify fixture disclaimer banner, test `0` tokens (`$0.000000`), then test negative input (`-1`) and verify non-retryable validation error displays with recorded failed `run_id`.
5. **Task 3 — Safe Truncation:** Enter multi-byte text with `max_tokens=10` and `max_tokens=0`; confirm *Within Budget* and *Valid Unicode* badges and no broken UTF-8 replacement characters.
6. **Task 4 — Overlapping Chunks:** Run default 50,000-word fixture (`size=512`, `overlap=64`); confirm `All 135 chunks ≤ 512` badge and bar chart render.
7. **Task 5 — Divergence Report:** Generate report across `o200k_base`, `cl100k_base`, and `p50k_base`; verify grouped bar chart and disclosed samples.
8. **Run History & Traces:** Filter by `task_type` and `status`, click *Inspect* to confirm `truncated_text` is redacted in DB, and delete one test run.

---

## 5. Reproduction Commands

```powershell
# Backend tests + branch coverage
cd backend
.\.venv\Scripts\python.exe -m pytest --cov=app --cov=tokens --cov-branch --cov-report=term-missing -q

# Frontend tests + V8 coverage + production build
cd ..\frontend
npm run test:coverage
npm run build

# End-to-end HTTP validation against live isolated server
cd ..
backend\.venv\Scripts\python.exe scripts\e2e_verify.py

# Secret-hygiene scan
backend\.venv\Scripts\python.exe scripts\secret_scan.py
```

---

## 6. Known Notes

- **Vitest dependency alignment:** Initially `vitest@5.1.2` conflicted with `vite@7.1.4` (`TypeError: Cannot read properties of undefined (reading 'config')`). Pinned `vitest@3.2.4`, `@vitest/coverage-v8@3.2.4`, `jsdom@26.1.0`, and `@testing-library/jest-dom@6.6.3` for clean compatibility.
- **Dev-only npm audit advisories:** Installing `jsdom@26` / `vitest@3` added transitive devDependency audit warnings (none affect production browser bundle `frontend/dist`).
- **Live OpenAI API:** Not invoked (no `OPENAI_API_KEY` set); adapter resilience (timeout, retry/backoff, `401`/`403`, `429`/`5xx`, non-JSON, malformed/inconsistent payloads) is verified offline with `httpx.MockTransport`.
