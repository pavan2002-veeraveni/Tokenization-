"""Repository functions for persisting, querying, and deleting runs and traces."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.core.sanitization import sanitize_text, sanitize_value
from app.core.tracing import TraceEventRecord
from app.db.models import Run, TaskResult, TraceEvent

REQUIRED_TASKS = (
    "token_count",
    "cost_estimate",
    "safe_truncate",
    "chunk_text",
    "divergence_report",
)


def _parse_timestamp(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def create_run(
    db: Session,
    *,
    task_type: str,
    input_summary: dict[str, Any],
    implementation_version: str,
    encoding_name: str | None = None,
    run_id: str | None = None,
) -> Run:
    now = datetime.now(timezone.utc)
    run = Run(
        id=run_id or str(uuid4()),
        task_type=task_type,
        status="running",
        started_at=now,
        created_at=now,
        input_summary=sanitize_value(input_summary),
        implementation_version=implementation_version,
        encoding_name=encoding_name,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _attach_traces(db: Session, run_id: str, events: list[TraceEventRecord]) -> None:
    for ev in events:
        db.add(
            TraceEvent(
                run_id=run_id,
                sequence=ev.sequence,
                timestamp=_parse_timestamp(ev.timestamp),
                event_type=ev.event_type,
                component=ev.component,
                duration_ms=ev.duration_ms,
                retry_count=ev.retry_count,
                timeout_ms=ev.timeout_ms,
                budget_metadata=sanitize_value(ev.budget_metadata),
                details=sanitize_value(ev.details),
            )
        )


def finalize_run_success(
    db: Session,
    *,
    run: Run,
    result_json: dict[str, Any],
    trace_events: list[TraceEventRecord],
    duration_ms: float,
    token_count: int | None = None,
    character_count: int | None = None,
    estimated_cost_usd: float | None = None,
    config_snapshot: dict[str, Any] | None = None,
    persist_raw_text: bool = False,
) -> Run:
    now = datetime.now(timezone.utc)
    stored_result = dict(result_json)
    # Never persist raw truncated_text or sample_text unless explicitly opted in.
    # For Task 3 we keep validation metrics in DB and return truncated_text in API response;
    # for Task 5 the static disclosed sample texts are public constants, not user text.
    if not persist_raw_text and "truncated_text" in stored_result:
        stored_result["truncated_text_length"] = len(str(stored_result["truncated_text"]))
        stored_result["truncated_text"] = "[not persisted by default — PERSIST_RAW_TEXT=false]"

    run.status = "succeeded"
    run.finished_at = now
    run.duration_ms = round(duration_ms, 3)

    task_result = TaskResult(
        run_id=run.id,
        result_json=sanitize_value(stored_result, max_str_length=2000),
        token_count=token_count,
        character_count=character_count,
        duration_ms=round(duration_ms, 3),
        estimated_cost_usd=estimated_cost_usd,
        config_snapshot=sanitize_value(config_snapshot or {}),
        created_at=now,
    )
    db.add(task_result)
    _attach_traces(db, run.id, trace_events)
    db.commit()
    db.refresh(run)
    return run


def finalize_run_failure(
    db: Session,
    *,
    run: Run,
    error_category: str,
    error_message: str,
    trace_events: list[TraceEventRecord],
    duration_ms: float,
) -> Run:
    now = datetime.now(timezone.utc)
    run.status = "failed"
    run.finished_at = now
    run.duration_ms = round(duration_ms, 3)
    run.error_category = error_category
    run.error_message = sanitize_text(error_message, max_length=500)
    _attach_traces(db, run.id, trace_events)
    db.commit()
    db.refresh(run)
    return run


def list_runs(
    db: Session,
    *,
    task_type: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Run], int]:
    filters = []
    if task_type:
        filters.append(Run.task_type == task_type)
    if status:
        filters.append(Run.status == status)

    count_stmt = select(func.count(Run.id))
    query_stmt = (
        select(Run)
        .options(selectinload(Run.result))
        .order_by(desc(Run.created_at))
        .limit(limit)
        .offset(offset)
    )
    for condition in filters:
        count_stmt = count_stmt.where(condition)
        query_stmt = query_stmt.where(condition)

    total = int(db.execute(count_stmt).scalar_one())
    items = list(db.execute(query_stmt).scalars().all())
    return items, total


def get_run_detail(db: Session, run_id: str) -> Run:
    stmt = (
        select(Run)
        .options(selectinload(Run.result), selectinload(Run.traces))
        .where(Run.id == run_id)
    )
    run = db.execute(stmt).scalar_one_or_none()
    if run is None:
        raise NotFoundError(f"Run '{run_id}' not found.", details={"run_id": run_id})
    return run


def get_run_traces(db: Session, run_id: str) -> list[TraceEvent]:
    run_exists = db.execute(select(Run.id).where(Run.id == run_id)).scalar_one_or_none()
    if run_exists is None:
        raise NotFoundError(f"Run '{run_id}' not found.", details={"run_id": run_id})
    stmt = (
        select(TraceEvent)
        .where(TraceEvent.run_id == run_id)
        .order_by(TraceEvent.sequence.asc())
    )
    return list(db.execute(stmt).scalars().all())


def delete_run(db: Session, run_id: str) -> bool:
    run = db.execute(select(Run).where(Run.id == run_id)).scalar_one_or_none()
    if run is None:
        raise NotFoundError(f"Run '{run_id}' not found.", details={"run_id": run_id})
    db.delete(run)
    db.commit()
    return True


def purge_old_runs(db: Session, *, older_than_days: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    stmt = (
        delete(Run)
        .where(Run.created_at < cutoff)
        .execution_options(synchronize_session=False)
    )
    result = db.execute(stmt)
    db.commit()
    db.expire_all()
    return int(result.rowcount or 0)


def get_task_evidence_summary(db: Session) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for task in REQUIRED_TASKS:
        succ_count = int(
            db.execute(
                select(func.count(Run.id)).where(Run.task_type == task, Run.status == "succeeded")
            ).scalar_one()
        )
        fail_count = int(
            db.execute(
                select(func.count(Run.id)).where(Run.task_type == task, Run.status == "failed")
            ).scalar_one()
        )
        latest = db.execute(
            select(Run).where(Run.task_type == task).order_by(desc(Run.created_at)).limit(1)
        ).scalar_one_or_none()
        summary[task] = {
            "task_type": task,
            "succeeded_runs": succ_count,
            "failed_runs": fail_count,
            "latest_run_id": latest.id if latest else None,
            "latest_status": latest.status if latest else None,
            "latest_at": latest.created_at.isoformat() if latest else None,
        }
    return summary
