"""Task orchestration wrapper connecting pure task services with DB & trace persistence."""

from __future__ import annotations

import time
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AssessmentError
from app.core.tracing import TraceCollector
from app.db.repositories import create_run, finalize_run_failure, finalize_run_success


def execute_tracked_run(
    *,
    db: Session,
    task_type: str,
    input_summary: dict[str, Any],
    config_snapshot: dict[str, Any],
    encoding_name: str | None,
    operation: Callable[[TraceCollector], dict[str, Any]],
    settings: Settings | None = None,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Run a task service with persistent run lifecycle, metrics, and sanitized traces."""
    cfg = settings or get_settings()
    run = create_run(
        db,
        task_type=task_type,
        input_summary=input_summary,
        implementation_version=cfg.implementation_version,
        encoding_name=encoding_name,
    )
    collector = TraceCollector(run_id=run.id)
    collector.add(
        event_type="run_started",
        component="services.orchestrator",
        details={"task_type": task_type, "encoding": encoding_name, "implementation_version": cfg.implementation_version},
    )

    start = time.perf_counter()
    try:
        result = operation(collector)
        duration_ms = (time.perf_counter() - start) * 1000.0
        collector.add(
            event_type="run_succeeded",
            component="services.orchestrator",
            duration_ms=duration_ms,
            details={"task_type": task_type},
        )
        token_count = result.get("token_count")
        if token_count is None:
            token_count = result.get("output_token_count")
        if token_count is None:
            token_count = result.get("total_tokens")

        character_count = result.get("char_count")
        if character_count is None:
            character_count = result.get("output_char_count")
        if character_count is None:
            character_count = result.get("total_chars")

        estimated_cost_usd = result.get("estimated_total_usd")

        finalize_run_success(
            db,
            run=run,
            result_json=result,
            trace_events=collector.events,
            duration_ms=duration_ms,
            token_count=token_count if isinstance(token_count, int) else None,
            character_count=character_count if isinstance(character_count, int) else None,
            estimated_cost_usd=float(estimated_cost_usd) if estimated_cost_usd is not None else None,
            config_snapshot=config_snapshot,
            persist_raw_text=cfg.persist_raw_text,
        )
        return run.id, result, collector.to_list()
    except AssessmentError as exc:
        duration_ms = (time.perf_counter() - start) * 1000.0
        collector.add(
            event_type="run_failed",
            component="services.orchestrator",
            duration_ms=duration_ms,
            details={
                "error_code": exc.code,
                "error_category": exc.category,
                "retryable": exc.retryable,
                "message": exc.message,
            },
        )
        finalize_run_failure(
            db,
            run=run,
            error_category=exc.category,
            error_message=exc.message,
            trace_events=collector.events,
            duration_ms=duration_ms,
        )
        # Attach run_id on exception for API envelope
        setattr(exc, "run_id", run.id)
        raise
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000.0
        collector.add(
            event_type="run_failed",
            component="services.orchestrator",
            duration_ms=duration_ms,
            details={"error_category": "unexpected", "error_type": type(exc).__name__},
        )
        finalize_run_failure(
            db,
            run=run,
            error_category="unexpected",
            error_message=f"Unexpected internal error: {type(exc).__name__}",
            trace_events=collector.events,
            duration_ms=duration_ms,
        )
        raise
