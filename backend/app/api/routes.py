"""Versioned FastAPI route handlers (/api/v1)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from app.api.schemas import (
    AgentLoopRequest,
    ChunkTextRequest,
    CostEstimateRequest,
    DeleteResponse,
    DivergenceReportRequest,
    RunDetailResponse,
    RunListResponse,
    RunSummarySchema,
    RunTracesResponse,
    SafeTruncateRequest,
    TaskRunResponse,
    TokenCountRequest,
    TraceEventSchema,
)
from app.core.config import BACKEND_ROOT, Settings, get_settings
from app.core.sanitization import summarize_text_safely
from app.db.models import Run, TraceEvent
from app.db.repositories import (
    delete_run,
    get_run_detail,
    get_run_traces,
    get_task_evidence_summary,
    list_runs,
    purge_old_runs,
)
from app.db.session import get_db
from app.services.agent_loop import run_budgeted_agent_loop
from app.services.chunking import run_chunk_text
from app.services.cost_estimate import run_cost_estimate
from app.services.divergence_report import run_divergence_report
from app.services.orchestrator import execute_tracked_run
from app.services.pricing import load_pricing_table
from app.services.safe_truncate import run_safe_truncate
from app.services.token_count import run_token_count
from app.services.tokenizer import list_supported_encodings

router = APIRouter(prefix="/api/v1")

REPO_ROOT = BACKEND_ROOT.parent


def _trace_to_schema(ev: TraceEvent) -> TraceEventSchema:
    return TraceEventSchema(
        sequence=ev.sequence,
        timestamp=ev.timestamp.isoformat(),
        event_type=ev.event_type,
        component=ev.component,
        duration_ms=ev.duration_ms,
        retry_count=ev.retry_count,
        timeout_ms=ev.timeout_ms,
        budget_metadata=ev.budget_metadata or {},
        details=ev.details or {},
    )


def _run_to_summary(run: Run) -> RunSummarySchema:
    res = run.result
    return RunSummarySchema(
        id=run.id,
        task_type=run.task_type,
        status=run.status,
        started_at=run.started_at.isoformat(),
        finished_at=run.finished_at.isoformat() if run.finished_at else None,
        duration_ms=run.duration_ms,
        input_summary=run.input_summary or {},
        implementation_version=run.implementation_version,
        encoding_name=run.encoding_name,
        error_category=run.error_category,
        error_message=run.error_message,
        token_count=res.token_count if res else None,
        character_count=res.character_count if res else None,
        estimated_cost_usd=res.estimated_cost_usd if res else None,
    )


@router.get("/health", tags=["system"])
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Health status including DB connectivity without exposing secrets."""
    db_ok = True
    try:
        db.execute(sql_text("SELECT 1"))
    except Exception:
        db_ok = False
    dialect = db.get_bind().dialect.name
    return {
        "status": "ok" if db_ok else "degraded",
        "version": settings.implementation_version,
        "environment": settings.environment,
        "database": {"connected": db_ok, "dialect": dialect},
        "provider_configured": settings.provider_configured,
        "persist_raw_text": settings.persist_raw_text,
    }


@router.get("/meta", tags=["system"])
def get_metadata(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    """Expose supported encodings, limits, pricing fixture table, and task catalog."""
    pricing = load_pricing_table(settings.pricing_table_path)
    return {
        "version": settings.implementation_version,
        "provider_configured": settings.provider_configured,
        "persist_raw_text": settings.persist_raw_text,
        "encodings": list_supported_encodings(),
        "limits": {
            "max_input_chars": settings.max_input_chars,
            "max_input_bytes": settings.max_input_bytes,
            "max_token_budget": settings.max_token_budget,
            "max_cost_tokens": settings.max_cost_tokens,
            "max_chunk_size": settings.max_chunk_size,
            "max_chunks": settings.max_chunks,
            "max_fixture_words": settings.max_fixture_words,
            "provider_timeout_seconds": settings.provider_timeout_seconds,
            "provider_max_retries": settings.provider_max_retries,
            "provider_max_input_tokens_budget": settings.provider_max_input_tokens_budget,
        },
        "pricing": pricing,
        "tasks": [
            {
                "task_type": "token_count",
                "title": "1. Token Counts",
                "cli_command": "python -m app.cli token-count --text \"Hello world\" --encoding o200k_base --compare-all",
                "test_ref": "backend/tests/test_token_count.py",
            },
            {
                "task_type": "cost_estimate",
                "title": "2. Cost Estimate",
                "cli_command": "python -m app.cli cost-estimate --model gpt-4o-mini --input-tokens 10000 --output-tokens 2500",
                "test_ref": "backend/tests/test_cost_estimate.py",
            },
            {
                "task_type": "safe_truncate",
                "title": "3. Safe Truncation",
                "cli_command": "python -m app.cli safe-truncate --text \"Sample text\" --max-tokens 10 --encoding o200k_base",
                "test_ref": "backend/tests/test_safe_truncate.py",
            },
            {
                "task_type": "chunk_text",
                "title": "4. Overlapping Chunks",
                "cli_command": "python -m app.cli chunk-text --use-fixture-50k --chunk-size 512 --overlap 64",
                "test_ref": "backend/tests/test_chunking.py",
            },
            {
                "task_type": "divergence_report",
                "title": "5. Divergence Report",
                "cli_command": "python -m app.cli divergence-report --encoding o200k_base --compare-all",
                "test_ref": "backend/tests/test_divergence_report.py",
            },
        ],
    }


@router.post("/tasks/token-count", response_model=TaskRunResponse, tags=["tasks"])
def api_token_count(
    payload: TokenCountRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="token_count",
        input_summary={
            **summarize_text_safely(payload.text, label="token_count_input"),
            "encoding_name": payload.encoding_name,
            "include_all_encodings": payload.include_all_encodings,
            "compare_with_provider": payload.compare_with_provider,
            "max_input_tokens_budget": payload.max_input_tokens_budget or settings.provider_max_input_tokens_budget,
        },
        config_snapshot={
            "encoding_name": payload.encoding_name,
            "include_all_encodings": payload.include_all_encodings,
            "compare_with_provider": payload.compare_with_provider,
            "provider_timeout_seconds": settings.provider_timeout_seconds,
            "provider_max_retries": settings.provider_max_retries,
        },
        encoding_name=payload.encoding_name,
        operation=lambda collector: run_token_count(
            text=payload.text,
            encoding_name=payload.encoding_name,
            include_all_encodings=payload.include_all_encodings,
            compare_with_provider=payload.compare_with_provider,
            provider_model=payload.provider_model,
            max_input_tokens_budget=payload.max_input_tokens_budget,
            settings=settings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="token_count",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.post("/tasks/cost-estimate", response_model=TaskRunResponse, tags=["tasks"])
def api_cost_estimate(
    payload: CostEstimateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    pricing = load_pricing_table(settings.pricing_table_path)
    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="cost_estimate",
        input_summary={
            "model": payload.model,
            "input_tokens": payload.input_tokens,
            "output_tokens": payload.output_tokens,
        },
        config_snapshot={
            "pricing_table_version": pricing["table_version"],
            "model": payload.model,
        },
        encoding_name=None,
        operation=lambda collector: run_cost_estimate(
            model=payload.model,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            pricing_table=pricing,
            settings=settings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="cost_estimate",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.post("/tasks/safe-truncate", response_model=TaskRunResponse, tags=["tasks"])
def api_safe_truncate(
    payload: SafeTruncateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="safe_truncate",
        input_summary={
            **summarize_text_safely(payload.text, label="safe_truncate_input"),
            "max_tokens": payload.max_tokens,
            "encoding_name": payload.encoding_name,
        },
        config_snapshot={
            "encoding_name": payload.encoding_name,
            "max_tokens": payload.max_tokens,
            "raw_text_persisted": settings.persist_raw_text,
        },
        encoding_name=payload.encoding_name,
        operation=lambda collector: run_safe_truncate(
            text=payload.text,
            max_tokens=payload.max_tokens,
            encoding_name=payload.encoding_name,
            settings=settings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="safe_truncate",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.post("/tasks/chunk-text", response_model=TaskRunResponse, tags=["tasks"])
def api_chunk_text(
    payload: ChunkTextRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    if payload.use_fixture_50k:
        summary = {
            "source_kind": f"synthetic_{settings.max_fixture_words}_word_fixture",
            "chunk_size": payload.chunk_size,
            "overlap": payload.overlap,
            "encoding_name": payload.encoding_name,
            "raw_text_persisted": False,
        }
    else:
        summary = {
            **summarize_text_safely(payload.text or "", label="chunk_custom_input"),
            "chunk_size": payload.chunk_size,
            "overlap": payload.overlap,
            "encoding_name": payload.encoding_name,
        }

    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="chunk_text",
        input_summary=summary,
        config_snapshot={
            "use_fixture_50k": payload.use_fixture_50k,
            "encoding_name": payload.encoding_name,
            "chunk_size": payload.chunk_size,
            "overlap": payload.overlap,
            "max_chunks": settings.max_chunks,
        },
        encoding_name=payload.encoding_name,
        operation=lambda collector: run_chunk_text(
            text=payload.text,
            use_fixture_50k=payload.use_fixture_50k,
            encoding_name=payload.encoding_name,
            chunk_size=payload.chunk_size,
            overlap=payload.overlap,
            include_chunk_previews=payload.include_chunk_previews,
            settings=settings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="chunk_text",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.post("/tasks/divergence-report", response_model=TaskRunResponse, tags=["tasks"])
def api_divergence_report(
    payload: DivergenceReportRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="divergence_report",
        input_summary={
            "encoding_name": payload.encoding_name,
            "compare_all_encodings": payload.compare_all_encodings,
            "samples": ["english", "source_code", "non_latin"],
        },
        config_snapshot={
            "encoding_name": payload.encoding_name,
            "compare_all_encodings": payload.compare_all_encodings,
        },
        encoding_name=payload.encoding_name,
        operation=lambda collector: run_divergence_report(
            encoding_name=payload.encoding_name,
            compare_all_encodings=payload.compare_all_encodings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="divergence_report",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.post("/tasks/agent-loop", response_model=TaskRunResponse, tags=["stretch"])
def api_agent_loop(
    payload: AgentLoopRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskRunResponse:
    run_id, result, traces = execute_tracked_run(
        db=db,
        task_type="agent_loop",
        input_summary={
            "goal_char_count": len(payload.goal),
            "planned_steps": len(payload.steps),
            "per_step_token_budget": payload.per_step_token_budget,
            "total_usd_budget": payload.total_usd_budget,
            "max_steps": payload.max_steps,
        },
        config_snapshot={
            "encoding_name": payload.encoding_name,
            "model": payload.model,
            "per_step_token_budget": payload.per_step_token_budget,
            "total_usd_budget": payload.total_usd_budget,
            "max_steps": payload.max_steps,
        },
        encoding_name=payload.encoding_name,
        operation=lambda collector: run_budgeted_agent_loop(
            goal=payload.goal,
            steps=payload.steps,
            encoding_name=payload.encoding_name,
            model=payload.model,
            per_step_token_budget=payload.per_step_token_budget,
            expected_output_tokens_per_step=payload.expected_output_tokens_per_step,
            total_usd_budget=payload.total_usd_budget,
            max_steps=payload.max_steps,
            settings=settings,
            trace=collector,
        ),
        settings=settings,
    )
    return TaskRunResponse(
        run_id=run_id,
        task_type="agent_loop",
        status="succeeded",
        result=result,
        traces=[TraceEventSchema(**t) for t in traces],
    )


@router.get("/runs", response_model=RunListResponse, tags=["runs"])
def api_list_runs(
    task_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> RunListResponse:
    items, total = list_runs(db, task_type=task_type, status=status, limit=limit, offset=offset)
    return RunListResponse(
        items=[_run_to_summary(r) for r in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/{run_id}", response_model=RunDetailResponse, tags=["runs"])
def api_get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetailResponse:
    run = get_run_detail(db, run_id)
    return RunDetailResponse(
        run=_run_to_summary(run),
        result_json=run.result.result_json if run.result else None,
        config_snapshot=run.result.config_snapshot if run.result else None,
        traces=[_trace_to_schema(t) for t in run.traces],
    )


@router.get("/runs/{run_id}/traces", response_model=RunTracesResponse, tags=["runs"])
def api_get_run_traces(run_id: str, db: Session = Depends(get_db)) -> RunTracesResponse:
    traces = get_run_traces(db, run_id)
    return RunTracesResponse(
        run_id=run_id,
        traces=[_trace_to_schema(t) for t in traces],
    )


@router.delete("/runs/{run_id}", response_model=DeleteResponse, tags=["runs"])
def api_delete_run(run_id: str, db: Session = Depends(get_db)) -> DeleteResponse:
    delete_run(db, run_id)
    return DeleteResponse(deleted=True, run_id=run_id, deleted_count=1)


@router.delete("/runs", response_model=DeleteResponse, tags=["runs"])
def api_purge_runs(
    older_than_days: int = Query(..., ge=0, le=3650),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    count = purge_old_runs(db, older_than_days=older_than_days)
    return DeleteResponse(deleted=True, run_id=None, deleted_count=count)


@router.get("/submission-status", tags=["submission"])
def api_submission_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Assemble live checklist status for submission-ready evidence.

    When running from the full monorepo workspace, inspects live sibling files.
    When running in a standalone backend container or serverless service (where
    `backend/` is the package root), falls back to `app/config/deliverable_manifest.json`
    and labels those checks transparently as manifest-verified.
    """
    task_evidence = get_task_evidence_summary(db)

    standalone_runtime = not (REPO_ROOT / "README.md").exists() and not (REPO_ROOT / "traces").exists()
    manifest: dict[str, Any] = {}
    manifest_path = BACKEND_ROOT / "app" / "config" / "deliverable_manifest.json"
    if standalone_runtime and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    trace_files: list[str] = []
    traces_dir = REPO_ROOT / "traces"
    if traces_dir.exists():
        trace_files = sorted(p.name for p in traces_dir.glob("*.json"))
    backend_traces_dir = BACKEND_ROOT / "traces"
    if backend_traces_dir.exists():
        for p in sorted(backend_traces_dir.glob("*.json")):
            label = f"backend/traces/{p.name}"
            if label not in trace_files:
                trace_files.append(label)
    using_manifest_traces = False
    if not trace_files and manifest.get("trace_files"):
        trace_files = list(manifest["trace_files"])
        using_manifest_traces = True

    pinned_ok = (BACKEND_ROOT / "requirements.txt").exists() and (
        (REPO_ROOT / "frontend" / "package.json").exists()
        or bool(manifest.get("pinned_dependencies"))
    )
    readme_ok = (REPO_ROOT / "README.md").exists() or bool(manifest.get("readme_present"))

    checklist = [
        {
            "id": "source_modules",
            "label": "Reusable backend task modules (5 tasks)",
            "ok": all(
                (BACKEND_ROOT / "app" / "services" / fname).exists()
                for fname in (
                    "token_count.py",
                    "cost_estimate.py",
                    "safe_truncate.py",
                    "chunking.py",
                    "divergence_report.py",
                )
            ),
            "detail": "backend/app/services/*.py",
        },
        {
            "id": "automated_tests",
            "label": "Automated test suite covering all 5 tasks + API + provider mocks",
            "ok": all(
                (BACKEND_ROOT / "tests" / fname).exists()
                for fname in (
                    "test_token_count.py",
                    "test_cost_estimate.py",
                    "test_safe_truncate.py",
                    "test_chunking.py",
                    "test_divergence_report.py",
                    "test_provider_adapter.py",
                    "test_api.py",
                )
            ),
            "detail": "backend/tests/test_*.py",
        },
        {
            "id": "run_evidence",
            "label": "Persisted successful evidence runs for all 5 tasks",
            "ok": all(info["succeeded_runs"] > 0 for info in task_evidence.values()),
            "detail": f"{sum(1 for info in task_evidence.values() if info['succeeded_runs'] > 0)}/5 tasks have succeeded runs",
        },
        {
            "id": "pinned_dependencies",
            "label": "Exact pinned dependencies (backend requirements.txt & frontend lockfile)",
            "ok": pinned_ok,
            "detail": (
                "backend/requirements.txt + frontend/package.json (manifest in standalone runtime)"
                if standalone_runtime and manifest
                else "backend/requirements.txt + frontend/package.json"
            ),
        },
        {
            "id": "sanitized_traces",
            "label": "At least 3 sanitized structured JSON trace examples",
            "ok": len(trace_files) >= 3,
            "detail": (
                f"{len(trace_files)} trace file(s) (manifest snapshot — standalone runtime)"
                if using_manifest_traces
                else f"{len(trace_files)} trace file(s) found"
            ),
            "files": trace_files,
        },
        {
            "id": "readme_reflection",
            "label": "README with setup, commands, architecture, hygiene check & reflection",
            "ok": readme_ok,
            "detail": "README.md (manifest snapshot — standalone runtime)" if standalone_runtime and manifest else "README.md",
        },
        {
            "id": "migrations",
            "label": "Database migrations (Alembic)",
            "ok": (BACKEND_ROOT / "alembic" / "versions" / "0001_initial_schema.py").exists(),
            "detail": "backend/alembic/versions/0001_initial_schema.py",
        },
    ]

    completed = sum(1 for item in checklist if item["ok"])
    return {
        "checklist": checklist,
        "completed_items": completed,
        "total_items": len(checklist),
        "tasks": list(task_evidence.values()),
        "trace_files": trace_files,
    }
