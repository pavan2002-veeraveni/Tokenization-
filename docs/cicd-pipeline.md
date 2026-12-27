# Full-Stack CI/CD Pipeline

This repository uses a **single unified GitHub Actions workflow** ([../.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml)) covering secret hygiene, offline unit/boundary/mocked-provider tests, PostgreSQL 16 integration verification, frontend typecheck & build, hardened Docker builds, GHCR image publishing, staged deployments, and GitHub Release packaging.

## Pipeline Files

| File | Purpose |
| --- | --- |
| [../.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) | Single end-to-end CI/CD workflow (CI stage on all triggers; CD & Release stage on `main`, `v*.*.*` tags, or manual dispatch) |
| [../.github/dependabot.yml](../.github/dependabot.yml) | Weekly dependency PRs for `pip`, `npm`, `docker`, and `github-actions` |
| [../backend/Dockerfile](../backend/Dockerfile) | Non-root Python 3.13 container with pre-cached `tiktoken` encodings and `/api/v1/health` check |
| [../frontend/Dockerfile](../frontend/Dockerfile) | Multi-stage Node 24 → Nginx 1.27 container with [../frontend/nginx.conf](../frontend/nginx.conf) SPA fallback & security headers |
| [../backend/.dockerignore](../backend/.dockerignore), [../frontend/.dockerignore](../frontend/.dockerignore) | Keeps virtualenvs, local SQLite DBs, `.env`, and `node_modules` out of build contexts |

## Workflow Architecture

```mermaid
flowchart LR
  A["Push / PR / Tag / Dispatch"] --> B["secret-scan"]
  A --> C["backend-test (SQLite + pytest + CLI)"]
  A --> D["backend-postgres (PostgreSQL 16)"]
  A --> E["frontend-ci (tsc + vite build)"]
  B --> F["docker-build + compose validate"]
  C --> F
  D --> F
  E --> F
  F --> G["ci-summary (CI Status Gate)"]
  G -->|"main / v* tag / dispatch != none"| H["publish-images (GHCR)"]
  H -->|"main / dispatch=staging"| I["deploy-staging"]
  H -->|"v* tag / dispatch=production"| J["deploy-production (approval gate)"]
  H -->|"v* tag"| K["release-bundle (GitHub Release)"]
```

## Trigger Matrix

| Event | CI Stage (`secret-scan` → `ci-summary`) | `publish-images` | `deploy-staging` | `deploy-production` | `release-bundle` |
| --- | :---: | :---: | :---: | :---: | :---: |
| Pull request to `main` | Yes | No | No | No | No |
| Push to `develop` | Yes | No | No | No | No |
| Push to `main` | Yes | Yes | Yes | Yes | Yes (`build-<run>-<sha>`) |
| Push tag `v*.*.*` | Yes | Yes | No | Yes | Yes (`v*.*.*`) |
| Manual dispatch (`none`) | Yes | No | No | No | No |
| Manual dispatch (`staging`) | Yes | Yes | Yes | No | Yes |
| Manual dispatch (`production`) | Yes | Yes | No | Yes | Yes |

## Jobs in `ci-cd.yml`

### CI Stage

1. **`secret-scan`** — Runs `python scripts/secret_scan.py` to block leaked keys or bearer tokens.
2. **`backend-test`** — Installs exact pins from `backend/requirements.txt`, caches `o200k_base` / `cl100k_base` / `p50k_base`, verifies Alembic `upgrade head → downgrade base → upgrade head` on SQLite, runs `pytest -v`, executes all 5 CLI tasks, and uploads sanitized JSON traces (`ci-sanitized-traces`, 14-day retention).
3. **`backend-postgres`** — Spins up a `postgres:16-alpine` service container, verifies Alembic migration round-trip against PostgreSQL, boots `uvicorn`, and runs live HTTP smoke tests (`/api/v1/health`, `token-count`, `cost-estimate`, `/traces`, and cascade `DELETE`).
4. **`frontend-ci`** — Runs `npm ci`, `npm run typecheck`, and `npm run build`, uploading `frontend/dist` (`frontend-dist`).
5. **`docker-build`** — Runs `docker compose config --quiet` and builds both backend and frontend images via Docker Buildx with GitHub Actions layer caching (`push: false`).
6. **`ci-summary`** — Single aggregate gate (`CI Status Gate`) for branch protection.

### CD & Release Stage

7. **`publish-images`** — Pushes backend and frontend images to `ghcr.io/<owner>/<repo>/tokenization-{backend,frontend}` tagged with branch, semver (`vX.Y.Z`, `X.Y`), `sha-<short>`, and `latest` (on `main`). Records digests in the GitHub Actions job summary.
8. **`deploy-staging`** — Runs in the `staging` GitHub Environment; calls `STAGING_DEPLOY_WEBHOOK_URL` and probes `STAGING_HEALTH_URL` when configured.
9. **`deploy-production`** — Runs in the `production` GitHub Environment (configure required reviewers for manual approval); calls `PROD_DEPLOY_WEBHOOK_URL` and probes `PROD_HEALTH_URL` when configured.
10. **`release-bundle`** — On `v*.*.*` tags, packages `README.md`, `docs/`, `traces/`, `docker-compose.yml`, and `.env.example` into `tokenization-evidence-<tag>.tar.gz` and publishes a GitHub Release.

## Required Secrets & Variables (Optional Deploy Hooks)

No secrets are required for CI or GHCR image publishing (`GITHUB_TOKEN` is provisioned automatically; `packages: write` and `contents: write` are scoped only to `publish-images` and `release-bundle`).

| Scope | Name | Type | Purpose |
| --- | --- | --- | --- |
| Environment `staging` | `STAGING_DEPLOY_WEBHOOK_URL` | Secret | POST endpoint receiving `{ environment, tag, backend_digest, frontend_digest }` |
| Environment `staging` | `STAGING_HEALTH_URL` | Variable | Public `/api/v1/health` URL probed post-deploy |
| Environment `production` | `PROD_DEPLOY_WEBHOOK_URL` | Secret | Production rollout webhook |
| Environment `production` | `PROD_HEALTH_URL` | Variable | Production `/api/v1/health` URL probed post-deploy |
| Repository | `PUBLIC_API_BASE_URL` | Variable | Default `VITE_API_BASE_URL` baked into the frontend image during CD |

> When deploy webhook secrets are unset, deploy jobs log an explicit skip message instead of failing or faking deployment; images remain published in GHCR ready to pull.

## Recommended Branch Protection Settings

In GitHub **Settings → Branches → Branch protection rules** for `main`:
- Require pull request reviews before merging.
- Require status check to pass: **`CI Status Gate`**.
- Require branches to be up to date before merging.
- Configure **Environments → `production`** with required reviewers.

## Local Pre-Push Check

```powershell
backend\.venv\Scripts\python.exe scripts\secret_scan.py
Push-Location backend; .\.venv\Scripts\python.exe -m pytest -v; Pop-Location
Push-Location frontend; npm run build; Pop-Location
docker compose config --quiet
```

## Rollback

To roll back production, re-run `deploy-production` (or pull the previous immutable `sha-...` or `vX.Y.Z` image tag/digest from GHCR). Check Alembic compatibility before rolling back across schema migrations (`alembic current` / `alembic downgrade -1` only after backing up PostgreSQL).
