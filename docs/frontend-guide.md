# Frontend Guide

The dashboard (`frontend/`) is a React 19 + TypeScript + Vite single-page application using Recharts for data visualization and `lucide-react` for icons.

## Directory Layout

```text
frontend/
  index.html
  package.json                 # exact dependency pins
  tsconfig.json                # strict TypeScript, scoped typeRoots
  vite.config.ts               # dev server on port 5173
  src/
    main.tsx                   # React root mount
    index.css                  # design tokens & responsive layout styles
    vite-env.d.ts              # Vite ImportMeta env typing
    App.tsx                    # sidebar navigation, topbar, system health refresh
    types/api.ts               # TypeScript contracts mirroring backend Pydantic schemas
    api/client.ts              # typed fetch wrapper + ApiClientError envelope parser
    components/
      OverviewChecklist.tsx    # health KPIs, 7-item deliverable checklist, task evidence matrix, guardrails
      TaskPanels.tsx           # all 5 interactive task panels + Recharts bar charts + CLI command banners
      RunHistory.tsx           # filterable run history table, inspection drawer, delete action
      TraceViewer.tsx          # ordered structured trace event renderer with duration/retry/budget badges
```

## Views & Capabilities

1. **Overview & Checklist:** Live `/api/v1/health`, DB dialect, `PERSIST_RAW_TEXT` posture, provider configuration status, 7-item deliverable checklist, task evidence counts, active guardrail limits, and saved trace files.
2. **Task 1 — Token Counts:** Encoding selector (3 encodings), pre-call budget input, compare-all toggle, disabled-when-unconfigured provider toggle, local vs provider distinction banner, token ID preview, and trace viewer.
3. **Task 2 — Cost Estimate:** Model selector populated from `/api/v1/meta`, explicit fixture disclaimer banner, input/output token fields, USD breakdown labeled as an estimate, and validation error surfacing.
4. **Task 3 — Safe Truncation:** Encoding, budget (allowing `0` to test zero-budget behavior; rejecting negatives), Unicode + budget status badges, round-trip trim count, decoded output preview, and trace viewer.
5. **Task 4 — Overlapping Chunks:** Default 50,000-word synthetic fixture toggle (or custom text), `chunk_size` and `overlap` controls, cap verification badge, Recharts token-count distribution bar chart (first 40 chunks), compact chunk table, and trace viewer.
6. **Task 5 — Divergence Report:** Primary encoding selector, dynamically generated explanation, grouped Recharts bar chart comparing **Characters**, **UTF-8 Bytes**, and **Tokens**, verbatim disclosed samples, 9-row cross-encoding comparison matrix, and trace viewer.
7. **Run History & Traces:** Filter by `task_type` and `status`, inspect sanitized `input_summary`, `result_json`, and ordered `traces`, or delete individual runs.

## UI States & Error Handling

- Every task panel handles **empty**, **loading**, **succeeded**, and **failed** states explicitly.
- API errors are parsed via `ApiClientError` into code, category, retryable flag, message, and persisted `run_id` when applicable.
- Each task panel displays its exact matching CLI command and test file reference.

## Security Rules

- Only `VITE_API_BASE_URL` is exposed to the frontend build.
- Never place API keys, bearer tokens, or provider secrets in frontend code, `.env` `VITE_*` variables, or browser storage (`localStorage` / `sessionStorage`).

## Build & Typecheck

```powershell
cd frontend
npm run typecheck   # tsc --noEmit
npm run build       # tsc --noEmit && vite build
```

Verified production build outputs `dist/index.html`, `dist/assets/index-BQ4qBq1y.css` (`8.03 kB`), and `dist/assets/index-CTVrVvzX.js` (`580.56 kB`).
