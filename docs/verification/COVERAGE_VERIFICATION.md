# Coverage Verification Report (Fresh Execution)

**Generated:** 2027-01-01  
**Backend Raw JSON:** `evidence/verification/coverage/backend_coverage.json`  
**Frontend Raw Output:** `evidence/verification/frontend-tests/vitest_output.txt` + `evidence/verification/coverage/frontend/coverage-summary.json`

---

## 1. Backend Line & Branch Coverage (`pytest --cov=app --cov=tokens --cov-branch`)

- **Total Statements:** `1,393` (`12` missed → **99.14% line coverage**)
- **Total Branches:** `266` (`14` partial → **94.74% branch coverage**)
- **Combined Coverage (coverage.py):** **98%** (up from **79%** baseline recorded in `docs/TESTING_GAP_ANALYSIS.md`)
- **Exclusions check:** No application modules were improperly excluded (`--cov=app --cov=tokens` includes all backend code, CLI, DB, API, provider, and `tokens.py`).

| Module | Suggested Target | Stmts | Miss | Branch | BrPart | Actual Cover | Uncovered Lines / Branches | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | :---: |
| `app/services/tokenizer.py` | 95% | 46 | 0 | 18 | 0 | **100%** | — | `VERIFIED` |
| `app/services/token_count.py` | 95% | 49 | 0 | 14 | 0 | **100%** | — | `VERIFIED` |
| `app/services/safe_truncate.py` | 95% | 56 | 0 | 14 | 1 | **99%** | `91->101` (loop exhaustion fallback) | `VERIFIED` |
| `app/services/chunking.py` | 95% | 90 | 0 | 30 | 0 | **100%** | — | `VERIFIED` |
| `app/services/cost_estimate.py` | 95% | 38 | 0 | 10 | 0 | **100%** | — | `VERIFIED` |
| `app/services/pricing.py` | 95% | 34 | 0 | 16 | 0 | **100%** | — | `VERIFIED` |
| `app/services/divergence_report.py` | 95% | 91 | 0 | 16 | 0 | **100%** | — | `VERIFIED` |
| `app/services/agent_loop.py` | 95% | 71 | 0 | 20 | 0 | **100%** | — | `VERIFIED` |
| `app/services/orchestrator.py` | 90% | 42 | 0 | 8 | 0 | **100%** | — | `VERIFIED` |
| `app/api/schemas.py` | 95% | 87 | 0 | 0 | 0 | **100%** | — | `VERIFIED` |
| `app/api/routes.py` | 90% | 105 | 4 | 10 | 2 | **91%** | `485->487`, `489-492` (`backend/traces/` branch) | `VERIFIED` |
| `app/main.py` | 90% | 39 | 0 | 2 | 1 | **98%** | `31->33` (non-SQLite lifespan branch) | `VERIFIED` |
| `app/cli.py` | 85% | 139 | 2 | 24 | 4 | **96%** | `254->258`, `258->260`, `302`, `306` | `VERIFIED` |
| `app/providers/openai_adapter.py` | 90% | 100 | 2 | 26 | 2 | **97%** | `217`, `292` | `VERIFIED` |
| `app/core/config.py` | 90% | 57 | 1 | 4 | 1 | **97%** | `17` (`VERCEL` env branch at import) | `VERIFIED` |
| `app/core/errors.py` | 90% | 41 | 0 | 0 | 0 | **100%** | — | `VERIFIED` |
| `app/core/sanitization.py` | 95% | 41 | 0 | 20 | 0 | **100%** | — | `VERIFIED` |
| `app/core/tracing.py` | 90% | 36 | 0 | 2 | 0 | **100%** | — | `VERIFIED` |
| `app/db/session.py` | 85% | 41 | 0 | 8 | 1 | **98%** | `26->33` (non-SQLite dialect branch) | `VERIFIED` |
| `app/db/repositories.py` | 85% | 99 | 1 | 20 | 1 | **98%** | `28` (`datetime` branch in `_parse_timestamp`) | `VERIFIED` |
| `app/db/models.py` | 85% | 53 | 1 | 0 | 0 | **98%** | `25` | `VERIFIED` |
| `tokens.py` | 95% | 35 | 1 | 4 | 1 | **95%** | `19` (`sys.path.insert` guard) | `VERIFIED` |
| **TOTAL (Backend)** | **85%** | **1,393** | **12** | **266** | **14** | **98%** | — | **`VERIFIED`** |

---

## 2. Frontend Coverage (`vitest run --coverage`, V8)

Exclusions in `frontend/vite.config.ts`: `src/main.tsx`, `src/vite-env.d.ts`, `src/types/**`, `src/test/**`, `**/*.test.{ts,tsx}` — appropriate (no business/UI components excluded).

| File | Suggested Target | Stmts / Lines | Branch | Funcs | Uncovered Focus | Status |
| --- | ---: | ---: | ---: | ---: | --- | :---: |
| `src/App.tsx` | 80% | **96.07%** | 74.19% | 22.22% | Tab switch callbacks for Tasks 2–5 (`128,131,134,137`) | `PARTIALLY VERIFIED` |
| `src/api/client.ts` | 80% | **100%** | **85.18%** | **100%** | PROD `BASE_URL` branch (`16-18`) | `VERIFIED` |
| `src/components/OverviewChecklist.tsx` | 80% | **98.88%** | 73.33% | **100%** | Pending badge / empty status edge (`76,137`) | `VERIFIED` |
| `src/components/RunHistory.tsx` | 80% | **94.41%** | **53.84%** | 66.66% | Filter dropdown `onChange`, inspect error, delete error (`57,135,175-179`) | `PARTIALLY VERIFIED` |
| `src/components/TaskPanels.tsx` | 80% | **97.05%** | **64.04%** | 55.88% | Form input `onChange` handlers & error paths for Tasks 2–5 | `PARTIALLY VERIFIED` |
| `src/components/TraceViewer.tsx` | 80% | **100%** | **83.33%** | **100%** | Conditional metadata branches (`52-62`) | `VERIFIED` |
| **TOTAL (Frontend)** | **80%** | **97.22%** | **70.04%** | **64.28%** | Branch/function gaps in `RunHistory`, `TaskPanels`, `App` | `PARTIALLY VERIFIED` |

---

## 3. Baseline vs Current Comparison

- **Backend:** `79%` baseline → **`98%`** current (**+19 percentage points**; `app/cli.py` `0% → 96%`, `pricing.py` `72% → 100%`, `tokenizer.py` `80% → 100%`, `safe_truncate.py` `80% → 99%`).
- **Frontend:** `0%` baseline (no test framework) → **`97.22%` line / `70.04%` branch** across 19 passing tests.
- **Note:** CI workflow `.github/workflows/ci-cd.yml` does **not** yet run `pytest --cov-fail-under` or `npm run test:coverage`.
