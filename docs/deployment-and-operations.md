# Deployment & Operations Guide

## Option 1 — Local Development (SQLite)

Best for running tests, CLI commands, and the dashboard with zero external services.

```powershell
# Backend
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

In a second terminal:

```powershell
# Frontend
cd frontend
npm ci
npm run dev
```

Access:
- Dashboard: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Swagger / OpenAPI: `http://localhost:8000/docs`

## Option 2 — Docker Compose (PostgreSQL 16 + Backend + Frontend)

```powershell
docker compose up --build
```

Services defined in `docker-compose.yml`:
- `postgres` — `postgres:16-alpine` on port `5432` with persistent `pgdata` volume and `pg_isready` health check.
- `backend` — Runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000` on port `8000` after Postgres is healthy.
- `frontend` — Multi-stage Vite build served via `nginx:1.27-alpine` on port `5173` (mapped to container port `80`).

## Environment Configuration

Copy `.env.example` to `backend/.env` when customizing backend settings. Never commit `.env` files.

| Variable | Default | Notes |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./tokenization_assessment.db` | Override with `postgresql+psycopg://...` for PostgreSQL |
| `ENVIRONMENT` | `development` | Environment label returned by `/api/v1/health` |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `PERSIST_RAW_TEXT` | `false` | Keep `false` to prevent storing raw user text |
| `PRICING_TABLE_PATH` | `app/config/pricing.json` | Custom path to a validated JSON pricing table |
| `MAX_INPUT_CHARS` | `500000` | Max input character limit |
| `MAX_INPUT_BYTES` | `1000000` | Max UTF-8 byte limit |
| `MAX_TOKEN_BUDGET` | `200000` | Max truncation/budget cap |
| `MAX_CHUNK_SIZE` | `16384` | Max chunk window size |
| `MAX_CHUNKS` | `2000` | Max generated chunks per run |
| `MAX_LOOP_ITERATIONS` | `5000` | Hard iteration safety cap |
| `OPENAI_API_KEY` | *(empty)* | Optional backend-only secret for Task 1 provider comparison |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible API base URL |
| `OPENAI_DEFAULT_MODEL` | `gpt-4o-mini` | Default model for optional provider comparison |
| `PROVIDER_TIMEOUT_SECONDS` | `10.0` | Per-call timeout (`0.1 < x <= 60.0`) |
| `PROVIDER_MAX_RETRIES` | `2` | Retries for transient errors only (`0–5`) |
| `PROVIDER_BACKOFF_BASE_SECONDS` | `0.5` | Initial exponential backoff delay |
| `PROVIDER_BACKOFF_MAX_SECONDS` | `4.0` | Cap on backoff delay (`>= 0.1`) |
| `PROVIDER_MAX_INPUT_TOKENS_BUDGET` | `4000` | Pre-call input token budget |
| `PROVIDER_MAX_OUTPUT_TOKENS` | `32` | Upper bound for provider response tokens (adapter requests `min(1, ...)` for usage checks) |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Public frontend build/runtime API URL |

## Troubleshooting

- **Offline `tiktoken` encoding error (`503 encoding_unavailable`):** `tiktoken` caches `o200k_base`, `cl100k_base`, and `p50k_base` BPE files on first use. Run once with network access:
  ```powershell
  backend\.venv\Scripts\python.exe -c "import tiktoken; [tiktoken.get_encoding(e) for e in ('o200k_base','cl100k_base','p50k_base')]"
  ```
- **CORS error in browser:** Ensure the frontend origin is included in `CORS_ORIGINS`.
- **Provider comparison disabled in UI:** Expected when `OPENAI_API_KEY` is unset in the backend environment; all 5 core tasks remain fully functional offline.
- **Database bloat / cleanup:** Run `.\.venv\Scripts\python.exe -m app.cli purge-runs --older-than-days 30` or call `DELETE /api/v1/runs?older_than_days=30`.
- **Docker Compose note:** The default dev password in `docker-compose.yml` is strictly for local development; override credentials via environment/secrets before deploying externally.
