# End-to-End Verification Report (Independent Run)

**Execution Date:** 2027-01-01  
**Fresh Evidence Files:**
- Isolated Live HTTP E2E: `evidence/verification/e2e-tests/independent_e2e_results.json`
- Reference Correctness: `evidence/verification/integration-tests/independent_correctness.json`
- Live Vercel Smoke Probes: `evidence/verification/deployment-logs/vercel_live_smoke.json` + `evidence/verification/api-responses/*.json`
- Docker Check: `evidence/verification/deployment-logs/docker_check.txt` + `docker_check_host.txt`

---

## 1. Isolated Live FastAPI + Alembic SQLite E2E (`10/10 PASS`)

Server booted via `alembic upgrade head` + `uvicorn app.main:app --host 127.0.0.1 --port 8019` (`PERSIST_RAW_TEXT=false`, `OPENAI_API_KEY=""`):

| Step ID | Workflow | Status | Observed Outcome |
| --- | --- | :---: | --- |
| `WF-API-01` | Health & DB init | PASS | `status="ok"`, `dialect="sqlite"`, `persist_raw_text=false` |
| `WF-API-02` | Multilingual token count (`Hello नमस्ते తెలుగు 🚀`) | PASS | `200 OK`, real `tiktoken` token count returned across all 3 encodings |
| `WF-API-03` | Cost estimate Decimal check (`gpt-4o-mini`, 250k/50k) | PASS | `200 OK`, `estimated_total_usd == 0.0675` |
| `WF-API-04` | Safe truncation + raw text non-persistence | PASS | `200 OK`, `within_budget=true`, `unicode_valid=true`, DB stores `"not persisted by default"` |
| `WF-API-05` | 50,000-word overlapping chunking | PASS | `200 OK`, `total_words == 50000`, `all_within_cap=true`, max chunk `<= 512` |
| `WF-API-06` | Divergence report (3 scripts × 3 encodings) | PASS | `200 OK`, `len(encoding_matrix) == 9` |
| `WF-API-07` | Malformed JSON body (`{bad`) | PASS | `422 Unprocessable Entity` |
| `WF-API-08` | Pre-call token budget rejection (`compare_with_provider=true`) | PASS | `400 Bad Request`, `code="pre_call_budget_exceeded"` |
| `WF-API-09` | Submission status checklist | PASS | `200 OK`, local workspace reports `7/7` |
| `WF-API-10` | Cascade delete & retention purge (`older_than_days=0`) | PASS | `deleted=true`, remaining rows `== 0` |

---

## 2. Live Vercel Production Non-Destructive Smoke Tests (`https://tokenization-blush.vercel.app`)

| Key | Method & Path | HTTP Status | Content-Type | Observed Notes |
| --- | --- | ---: | --- | --- |
| `frontend_root` | `GET /` | 200 | `text/html` | Vite SPA served |
| `frontend_spa_deeplink` | `GET /runs` | 200 | `text/html` | SPA rewrite works |
| `swagger_docs` | `GET /docs` | 200 | `text/html` | FastAPI Swagger UI served |
| `health` | `GET /api/v1/health` | 200 | `application/json` | `status="ok"`, SQLite connected, `provider_configured=false` |
| `meta` | `GET /api/v1/meta` | 200 | `application/json` | 3 encodings & fixture pricing loaded |
| `token_count` | `POST /api/v1/tasks/token-count` | 200 | `application/json` | Multilingual `English हिंदी తెలుగు 🚀` succeeded |
| `cost_estimate` | `POST /api/v1/tasks/cost-estimate` | 200 | `application/json` | `gpt-4o-mini` 250k/50k succeeded |
| `safe_truncate` | `POST /api/v1/tasks/safe-truncate` | 200 | `application/json` | Emoji + Devanagari + Telugu succeeded |
| `chunk_50k` | `POST /api/v1/tasks/chunk-text` | 200 | `application/json` | 50,000-word fixture succeeded |
| `divergence_report` | `POST /api/v1/tasks/divergence-report` | 200 | `application/json` | 3×3 matrix succeeded |
| `negative_unknown_model` | `POST /api/v1/tasks/cost-estimate` | 422 | `application/json` | `code="unknown_model"`, `retryable=false`, `run_id` recorded |
| `negative_max_tokens` | `POST /api/v1/tasks/safe-truncate` | 422 | `application/json` | `code="negative_max_tokens"`, `retryable=false`, `run_id` recorded |
| `submission_status` | `GET /api/v1/submission-status` | 200 | `application/json` | **GAP: `completed_items: 4/7`** (`pinned_dependencies`, `sanitized_traces`, `readme_reflection` are `false` because lambda root is `backend/`) |

> **Important Version Skew Note:** Vercel currently serves commit `5784ecd`. The local working tree's two bug fixes (`decode_tokens` validation and `purge_old_runs` SQLite fix) are **not yet committed or deployed**.

---

## 3. Browser E2E & Docker Verification Status

- **Browser E2E (Playwright / Cypress):** **NOT IMPLEMENTED** in repository.
- **Automated Live Browser Check (Chrome DevTools subagent):** **BLOCKED** — `DevToolsActivePort` not found (`ENOENT`). Zero screenshots captured.
- **Docker:** Client `29.10.2` and Docker Desktop `4.103.0` confirmed available on host outside sandbox; `docker compose config --quiet` exited **`0`**. Full live `docker compose up --build` container workflow was **NOT EXECUTED** during this read-only audit.
