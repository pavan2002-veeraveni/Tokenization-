"""Structured trace collector producing sanitized ordered events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.core.sanitization import sanitize_value


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class TraceEventRecord:
    """Single sanitized trace event aligned with the relational traces table."""

    sequence: int
    timestamp: str
    event_type: str
    component: str
    duration_ms: float | None = None
    retry_count: int = 0
    timeout_ms: int | None = None
    budget_metadata: dict[str, Any] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "component": self.component,
            "duration_ms": round(self.duration_ms, 3) if self.duration_ms is not None else None,
            "retry_count": self.retry_count,
            "timeout_ms": self.timeout_ms,
            "budget_metadata": self.budget_metadata,
            "details": self.details,
        }


class TraceCollector:
    """Collects ordered, sanitized structured trace events for a task run."""

    def __init__(self, *, run_id: str | None = None, max_events: int = 200) -> None:
        self.run_id = run_id
        self._max_events = max_events
        self._events: list[TraceEventRecord] = []

    def add(
        self,
        *,
        event_type: str,
        component: str,
        duration_ms: float | None = None,
        retry_count: int = 0,
        timeout_ms: int | None = None,
        budget_metadata: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> TraceEventRecord | None:
        if len(self._events) >= self._max_events:
            return None
        record = TraceEventRecord(
            sequence=len(self._events) + 1,
            timestamp=utc_now().isoformat(),
            event_type=event_type,
            component=component,
            duration_ms=round(duration_ms, 3) if duration_ms is not None else None,
            retry_count=max(0, int(retry_count)),
            timeout_ms=timeout_ms,
            budget_metadata=sanitize_value(budget_metadata or {}),
            details=sanitize_value(details or {}),
        )
        self._events.append(record)
        return record

    @property
    def events(self) -> list[TraceEventRecord]:
        return list(self._events)

    def to_list(self) -> list[dict[str, Any]]:
        return [event.to_dict() for event in self._events]
