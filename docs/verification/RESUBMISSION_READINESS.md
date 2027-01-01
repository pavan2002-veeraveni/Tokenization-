# Resubmission Readiness & Final Traceability Matrix

**Verification Date:** 2027-01-01  
**Final Overall Score:** **72.0 / 100**  
**Final Verdict:** **`PARTIALLY RESOLVED`**

---

## 1. Independent Rubric Scoring

| Concern | Criterion | Max | Awarded | Justification |
| --- | --- | ---: | ---: | --- |
| **Concern 2** | Backend unit testing | 10 | **10.0** | 196 real offline pytest tests; 2 genuine defects caught & regression-tested |
| **Concern 2** | API integration testing | 8 | **7.5** | Every endpoint tested with real FastAPI/SQLite/`tiktoken`; −0.5 uncommitted/not in CI |
| **Concern 2** | Frontend testing | 7 | **5.5** | 19 Vitest/RTL tests (`97.22%` lines); −1.5 branch/func gaps & mocked `recharts` |
| **Concern 2** | Boundary & edge-case testing | 8 | **7.5** | EN/TE/HI/emoji/HTML/JSON/code/special tokens/invalid IDs/malformed JSON; −0.5 `Math.trunc` |
| **Concern 2** | Actual line & branch coverage | 10 | **9.0** | Backend **98%** combined; frontend **97.22% lines / 70.04% branch**; −1.0 branch/CI gate |
| **Concern 2** | Test quality & reproducibility | 7 | **5.5** | Clean assertions, 0 skips; −1.5 uncommitted tree + stale `46`-test docs + 1 Starlette warning |
| **Concern 2 Subtotal** | | **50** | **45.0** | **`PARTIALLY VERIFIED`** |
| **Concern 3** | Complete E2E workflow coverage | 12 | **6.0** | Strong HTTP API E2E; −6.0 no Playwright/Cypress browser E2E, no responsive viewport test |
| **Concern 3** | Actual workflow execution results | 10 | **7.5** | `10/10` isolated HTTP E2E + `13/13` live Vercel probes; −2.5 browser blocked, Docker not booted |
| **Concern 3** | Manual validation documentation | 10 | **3.5** | Only 8-bullet checklist; −6.5 `docs/MANUAL_VALIDATION.md` missing (`PENDING HUMAN VERIFICATION`) |
| **Concern 3** | Screenshot & supporting evidence | 8 | **2.5** | Rich JSON/SVG/text logs; −5.5 **0 UI screenshots** captured or present |
| **Concern 3** | Error handling & recovery validation | 5 | **4.0** | Live `422`/`400` + mocked timeout/503/network/quarantine; −1.0 no browser outage-recovery test |
| **Concern 3** | Deployment validation & reproducibility | 5 | **3.5** | Live Vercel online & `docker compose config` passes; −1.5 Vercel runs old `5784ecd` & shows `4/7` |
| **Concern 3 Subtotal** | | **50** | **27.0** | **`PARTIALLY VERIFIED`** |
| **OVERALL** | | **100** | **72.0** | **70–79: Partially resolved — Additional improvements required** |

---

## 2. Final Traceability Matrix

| Concern | Original Feedback | Criterion | Implemented Solution | Source File | Test / Case ID | Expected Result | Actual Result | Evidence Location | Status | Remaining Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | :---: | --- |
| Concern 2 | Insufficient coverage | Core tokenization & 3 encodings | `tiktoken` across `o200k_base`, `cl100k_base`, `p50k_base` | `backend/app/services/tokenizer.py` | `test_tokenizer.py` (59 tests) | Match `tiktoken` ref & round-trip | 59/59 passed; 100% cover | `evidence/verification/backend-tests/pytest_output.txt` | `VERIFIED` | Commit & push |
| Concern 2 | Insufficient coverage | Invalid token IDs handling | Typed `ValidationError` on bad IDs | `backend/app/services/tokenizer.py` | `test_decode_tokens_rejects_invalid_token_ids` | Raise `ValidationError` | 7/7 passed locally | `evidence/verification/backend-tests/pytest_output.txt` | `PARTIALLY VERIFIED` | Commit & deploy fix |
| Concern 2 | Insufficient coverage | Cost estimation & pricing loader | `Decimal` math + strict JSON validation | `cost_estimate.py`, `pricing.py` | `test_cost_estimate.py` | Exact USD; reject bad inputs | 100% cover, all passed | `evidence/verification/coverage/backend_coverage.json` | `VERIFIED` | Commit & push |
| Concern 2 | Insufficient coverage | Safe truncation boundaries | Token-boundary slice + round-trip loop | `safe_truncate.py` | `test_safe_truncate.py` | `<= max_tokens`, valid UTF-8 | 99% cover, all passed | `evidence/verification/coverage/backend_coverage.json` | `VERIFIED` | Commit & push |
| Concern 2 | Insufficient coverage | 50k-word overlapping chunking | Deterministic fixture + cap verification | `chunking.py` | `test_chunking.py` | All chunks `<= chunk_size` | 100% cover, all passed | `evidence/verification/coverage/backend_coverage.json` | `VERIFIED` | Commit & push |
| Concern 2 | Insufficient coverage | Divergence report | 3 disclosed scripts × 3 encodings | `divergence_report.py` | `test_divergence_report.py` | Exact ratios + SVG/ASCII | 100% cover, all passed | `evidence/verification/coverage/backend_coverage.json` | `VERIFIED` | Commit & push |
| Concern 2 | Insufficient coverage | API integration | FastAPI `/api/v1/*` + SQLite | `routes.py`, `main.py` | `test_api.py`, `test_db_and_core.py` | Proper status/schema/traces | 91%–100% cover; all passed | `evidence/verification/backend-tests/pytest_output.txt` | `PARTIALLY VERIFIED` | Commit + run in CI |
| Concern 2 | Insufficient coverage | Frontend component tests | Vitest 3.2.4 + RTL + V8 | `frontend/src/*.test.tsx` | 19 tests / 6 files | Render, submit, error states | 19/19 passed; 97.22% lines / 70.04% branch | `evidence/verification/frontend-tests/vitest_output.txt` | `PARTIALLY VERIFIED` | Add branch tests + CI step |
| Concern 3 | Limited E2E validation | HTTP E2E workflows | Isolated FastAPI + Alembic server | `scripts/e2e_verify.py` | `WF-API-01..10` | All 10 pass end-to-end | 10/10 PASS | `evidence/verification/e2e-tests/independent_e2e_results.json` | `VERIFIED` | Add Playwright UI E2E |
| Concern 3 | Limited E2E validation | Browser E2E & responsive checks | None in repo; Chrome DevTools unreachable | *(missing)* | WF-1..WF-8 UI | Clean UI across viewports | `DevToolsActivePort ENOENT` | `evidence/verification/screenshots/` (empty) | `BLOCKED` | Enable Chrome / add Playwright |
| Concern 3 | Limited manual validation | Manual validation log | Bullet checklist only | `docs/MANUAL_VALIDATION.md` (missing) | MV-01..MV-10 | Human-signed log + screenshots | Not created / not human-run | — | `PENDING HUMAN VERIFICATION` | Human executes & records |
| Concern 3 | Limited E2E validation | Live deployment validation | Vercel Services (`5784ecd`) | `vercel.json` | `vercel_live_smoke.json` | All routes 200; accurate checklist | Tasks 200; **`/submission-status` 4/7** | `evidence/verification/api-responses/submission_status.json` | `PARTIALLY VERIFIED` | Fix `/submission-status` + deploy |
| Concern 3 | Limited E2E validation | Docker live workflow | Dockerfiles + Compose | `docker-compose.yml` | WF-9 | Build, health, workflow | Config valid (`exit 0`); not started | `evidence/verification/deployment-logs/docker_check_host.txt` | `NOT EXECUTED` | Run `docker compose up --build` |

---

## 3. Final Verdict & Priority Action Plan

**Verdict: `PARTIALLY RESOLVED`** (72.0 / 100 — do **not** resubmit until the top 5 items below are finished).

### Prioritized Action Plan Before Resubmission
1. **Commit & push working-tree fixes + tests (`GAP-04`)** and wire `pytest --cov-fail-under=85` + `npm run test:coverage` into `.github/workflows/ci-cd.yml` (`GAP-06`).
2. **Fix `/api/v1/submission-status` for packaged/Vercel environments (`GAP-05`)** so production does not falsely show `4/7` (`0 trace file(s) found`).
3. **Create and human-execute `docs/MANUAL_VALIDATION.md` (`GAP-02`)** with IDs, preconditions, exact inputs, expected vs actual outcomes, defects, retests, and linked **real UI screenshots** saved to `evidence/verification/screenshots/` (`GAP-01`).
4. **Add a minimal Playwright browser E2E suite (`GAP-03`)** covering Workflows 1, 3, 4, 5, 6, 7, and mobile/desktop responsive checks (and verifying real Recharts SVG rendering).
5. **Refresh `README.md` and `docs/testing-and-evidence.md` (`GAP-07`)** to replace stale `46`-test / `86`-file figures with verified `196` backend / `19` frontend / `109`-file figures.
6. **Improve frontend branch coverage (`GAP-08`)** in `RunHistory.tsx` and `TaskPanels.tsx` and replace `Math.trunc` coercion (`GAP-09`).
7. **Optional:** Run `docker compose up --build` end-to-end once and capture container health/logs; attach managed Postgres on Vercel if durable history is needed (`GAP-10`).
