# Documentation Index

Documentation for the **Tokenisation Assessment Platform** (Topic 1 — Implement Tokens in Code). Every document below mirrors the current implementation in `backend/`, `frontend/`, `traces/`, and `scripts/`.

## Documents

| Document | Audience | Contents |
| --- | --- | --- |
| [project-report.md](project-report.md) | Assessors, Stakeholders & Engineers | Complete end-to-end report covering planning, architecture, implementation, execution, tests, reproduced results, CI/CD, and live Vercel deployment |
| [TESTING_GAP_ANALYSIS.md](TESTING_GAP_ANALYSIS.md) | QA & Assessors | Phase 1 baseline audit (79% backend / 0% frontend), module-by-module gap analysis, risks, and defects discovered |
| [TESTING_AND_E2E_REPORT.md](TESTING_AND_E2E_REPORT.md) | QA & Assessors | Final test coverage report, regression fixes, HTTP E2E results, and reproduction commands |
| [MANUAL_VALIDATION.md](MANUAL_VALIDATION.md) | QA & Assessors | Structured manual QA matrix (`MV-01`–`MV-12`) with screenshots, defect/retest log (`DEF-01`–`DEF-05`), and explicit human sign-off tracking |
| [verification/ASSESSMENT_VERIFICATION_REPORT.md](verification/ASSESSMENT_VERIFICATION_REPORT.md) | Independent Evaluators | Full 8-report independent verification audit package |
| [architecture.md](architecture.md) | Engineers & Reviewers | High-level modular monolith architecture, component boundaries, and overview |
| [tasks-and-guardrails.md](tasks-and-guardrails.md) | Learners & Assessors | All 5 assessment tasks, encodings, fixture pricing, truncation/chunking invariants, measured divergence, and provider guardrails |
| [api-reference.md](api-reference.md) | Frontend & API Consumers | Complete `/api/v1` HTTP endpoints, typed request/response shapes, error envelope, and status codes |
| [cli-guide.md](cli-guide.md) | CLI Users & Reviewers | All `python -m app.cli` subcommands, flags, exit codes, persistence, and trace export |
| [database-and-retention.md](database-and-retention.md) | Backend & Ops | `runs`, `task_results`, and `traces` schema, indexes, Alembic migrations, SQLite/PostgreSQL notes, and retention/deletion |
| [frontend-guide.md](frontend-guide.md) | Frontend Engineers | React + TypeScript + Vite dashboard structure, task panels, charts, trace viewer, and browser privacy rules |
| [testing-and-evidence.md](testing-and-evidence.md) | Assessors & QA | Test suite inventory (46 tests), reproduced outputs, trace artifacts, secret-hygiene scan, and known limitations |
| [cicd-pipeline.md](cicd-pipeline.md) | DevOps & Engineers | GitHub Actions CI/CD workflows, PostgreSQL 16 service tests, GHCR publishing, staged rollouts, Dependabot, and container hardening |
| [deployment-and-operations.md](deployment-and-operations.md) | Operators | Local SQLite setup, Docker Compose (PostgreSQL 16), environment variables, optional provider setup, and troubleshooting |

## Quick Links

- Project entry point & reflection: [../README.md](../README.md)
- Environment template: [../.env.example](../.env.example)
- Sanitized trace evidence: `../traces/01_token_count.json` through `../traces/05_divergence_report.json`
- Secret-hygiene scanner: [../scripts/secret_scan.py](../scripts/secret_scan.py)
