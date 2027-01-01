# Manual Validation Log (`docs/MANUAL_VALIDATION.md`)

**Application:** Tokenisation Assessment Platform (Topic 1 — Implement Tokens in Code)  
**Production URL:** `https://tokenization-blush.vercel.app`  
**Local Stack:** FastAPI (`http://127.0.0.1:8000`) + Vite React UI (`http://127.0.0.1:5173`)  
**Automated Browser Evidence Date:** 2027-01-01 (Playwright Chromium `chromium_headless_shell-1255`)

> **Important Distinction:** Automated Playwright browser runs and screenshot captures below are **real automated browser evidence**, **NOT** human-performed sign-off. The **Human Sign-Off** column stays honestly marked `PENDING HUMAN VERIFICATION` until a human QA reviewer manually walks through each scenario and records initials/date.

---

## Scenario Validation Matrix

| ID | Feature / Workflow | Preconditions | Input Data | Execution Steps | Expected Output | Actual Automated Result | Screenshot Reference | Defect / Retest | Human Sign-Off |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | :---: |
| `MV-01` | Overview & Health Check | Backend + Frontend running on fresh SQLite DB | None | Open `/` on `1280×800` | `Connected`, `No raw user text persisted`, `6/7` checklist before tasks run (`7/7` after Tasks 1–5) | PASS — rendered `Connected`, `No raw user text persisted`, `6/7` initially, `7/7` after running Tasks 1–5 | `evidence/verification/screenshots/01_overview_desktop.png` | `DEF-03` fixed (`submission-status` manifest fallback for Vercel/Docker) | `PENDING HUMAN VERIFICATION` |
| `MV-02` | Task 1 — Multilingual Token Count (EN/HI/TE/Emoji) | Overview connected | `English हिंदी తెలుగు 🚀`, `o200k_base`, *Compare all 3 encodings* checked | Open *1. Token Counts*, enter text, click *Run Token Count* | Displays local token count, chars, UTF-8 bytes, 3-encoding table (`o200k_base`, `cl100k_base`, `p50k_base`), token ID preview, and structured trace | PASS — exact counts (`5` / `22` / `33` tokens, `22` chars, `47` UTF-8 bytes) rendered with IDs `[28881,116374,106045,169883,222]` | `evidence/verification/screenshots/02_task1_multilingual.png` | None | `PENDING HUMAN VERIFICATION` |
| `MV-03` | Task 2 — Negative Validation | Backend running | `model=gpt-4o-mini`, `input_tokens=-5`, `output_tokens=2500` | Open *2. Cost Estimate*, set input `-5`, click *Estimate Cost* | HTTP `422`, non-retryable `negative_token_count` error banner with recorded failed `run_id`; no UI crash | PASS — red error box rendered with `negative_token_count` and failed `run_id` | `evidence/verification/screenshots/03_task2_cost_error.png` | None | `PENDING HUMAN VERIFICATION` |
| `MV-04` | Task 2 — Valid Recovery & Consecutive Run | After `MV-03` error | `input_tokens=250000`, `output_tokens=50000` | Update inputs, click *Estimate Cost* | Clears prior error, displays `$0.067500` estimated total USD | PASS — rendered `$0.067500` cleanly | Verified in Playwright `e2e/app.spec.ts` | None | `PENDING HUMAN VERIFICATION` |
| `MV-05` | Task 3 — Safe Truncation (Emoji & Devanagari) | Backend running | Default multi-byte string, `max_tokens=10`, `o200k_base` | Open *3. Safe Truncation*, set budget `10`, click *Run Safe Truncate* | `Within Budget` + `Valid Unicode` badges, `output_tokens <= 10`, valid UTF-8 text | PASS — badges visible, valid Unicode output displayed | `evidence/verification/screenshots/04_task3_safe_truncate.png` | `DEF-01` fixed (`decode_tokens` validates invalid IDs) | `PENDING HUMAN VERIFICATION` |
| `MV-06` | Task 4 — Overlapping Chunks (50k Fixture) | Backend running | Default 50,000-word fixture, `size=512`, `overlap=64` | Open *4. Overlapping Chunks*, click *Run Chunking Verification* | `All 135 chunks ≤ 512` badge, Recharts bar chart rendered, stats table visible | PASS — `All 135 chunks ≤ 512` and `.recharts-surface` rendered | `evidence/verification/screenshots/05_task4_chunk_50k.png` | Chart animation disabled (`isAnimationActive={false}`) for instant render | `PENDING HUMAN VERIFICATION` |
| `MV-07` | Task 5 — Divergence Report & Charts | Backend running | `o200k_base`, compare all 3 encodings | Open *5. Divergence Report*, click *Generate Divergence Report* | Grouped Recharts bar chart (chars, UTF-8 bytes, tokens), 3 disclosed samples, 9-row matrix | PASS — bars, table, disclosed samples, 3×3 matrix, and trace rendered | `evidence/verification/screenshots/06_task5_divergence_chart.png` | Fixed mid-animation capture via `isAnimationActive={false}` | `PENDING HUMAN VERIFICATION` |
| `MV-08` | Run History & Privacy Redaction | After `MV-02`–`MV-07` | Filter / Inspect `safe_truncate` row | Open *Run History & Traces*, click *Inspect* on `safe_truncate` | `truncated_text` shows `[not persisted by default — PERSIST_RAW_TEXT=false]`; ordered traces displayed | PASS — privacy redaction confirmed in DB inspection panel | `evidence/verification/screenshots/07_run_history_inspect.png` | `DEF-02` fixed (`purge_old_runs` SQLite naive/aware `TypeError`) | `PENDING HUMAN VERIFICATION` |
| `MV-09` | Network Outage & Recovery | On *1. Token Counts* | Abort `/api/v1/tasks/token-count`, then restore | Click *Run Token Count* offline, then restore and click again | Error banner shown, loading cleared, no crash; succeeds cleanly after restore | PASS — error shown on abort; succeeded immediately upon restore | Verified in Playwright `e2e/app.spec.ts` | None | `PENDING HUMAN VERIFICATION` |
| `MV-10` | Responsive Layout — Tablet (`768×1024`) | After `MV-02`–`MV-07` | Viewport `768×1024` | Open Overview, resize to tablet | Clean single-column stacked layout, readable cards | PASS | `evidence/verification/screenshots/08_overview_tablet_768.png` | None | `PENDING HUMAN VERIFICATION` |
| `MV-11` | Responsive Layout — Mobile (`390×844`) | After `MV-02`–`MV-07` | Viewport `390×844` | Open Overview, resize to mobile, check horizontal scroll | No horizontal overflow (`scrollWidth <= innerWidth`) | PASS — overflow assertion passed after CSS wrap fix | `evidence/verification/screenshots/09_overview_mobile_390.png` | `DEF-04` fixed (`.checklist-item` wrapping on mobile 390px) | `PENDING HUMAN VERIFICATION` |
| `MV-12` | Decimal Input Validation (No Silent Truncation) | Backend running | `input_tokens=10.5` on Task 2 | Send `10.5` directly (UI & API) | Passed as `10.5` (not `Math.trunc`ed to `10`), backend rejects with `422` | PASS (verified in `TaskPanels.test.tsx` + `test_api.py`) | — | `DEF-05` fixed (removed silent `Math.trunc`) | `PENDING HUMAN VERIFICATION` |

---

## Defect & Retest Summary

| Defect ID | File | Issue | Fix | Retest Result |
| --- | --- | --- | --- | :---: |
| `DEF-01` | `backend/app/services/tokenizer.py` | `decode_tokens()` raised raw `OverflowError`/`KeyError`/`TypeError` on invalid token IDs | Strict type/range validation + error mapping to `ValidationError` | PASS (`test_tokenizer.py`) |
| `DEF-02` | `backend/app/db/repositories.py` | `purge_old_runs()` crashed on SQLite with naive vs aware `datetime` `TypeError` | Added `synchronize_session=False` + `db.expire_all()` | PASS (`test_db_and_core.py`, `E2E-13`) |
| `DEF-03` | `backend/app/api/routes.py` | Live Vercel/Docker `/api/v1/submission-status` returned `4/7` (`REPO_ROOT` lacks sibling files) | Added `app/config/deliverable_manifest.json` fallback verified by pytest | PASS (`test_api.py`) |
| `DEF-04` | `frontend/src/index.css` | Long Alembic path overflowed `.checklist-item` on `390px` mobile viewport | Added `min-width: 0; overflow-wrap: anywhere; word-break: break-word;` | PASS (Playwright overflow assertion) |
| `DEF-05` | `frontend/src/components/TaskPanels.tsx` | `Math.trunc()` silently rounded float inputs instead of letting strict validation reject them | Removed `Math.trunc()` calls so raw values reach backend validation | PASS (`TaskPanels.test.tsx`) |
