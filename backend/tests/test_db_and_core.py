"""Unit tests for config, tracing, errors, DB session lifecycle, repositories, and orchestrator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.core.config import Settings, get_settings
from app.core.errors import EncodingUnavailableError, NotFoundError
from app.core.tracing import TraceCollector
from app.db.repositories import (
    create_run,
    delete_run,
    get_run_detail,
    get_run_traces,
    purge_old_runs,
)
from app.db.session import get_db, get_session_factory, init_db, reset_engine
from app.services.orchestrator import execute_tracked_run


def test_settings_validators_and_properties() -> None:
    s = Settings(
        pricing_table_path="app/config/pricing.json",
        cors_origins="http://a.test, http://b.test , ",
        openai_api_key="   ",
    )
    assert Path(s.pricing_table_path).is_absolute()
    assert s.cors_origin_list == ["http://a.test", "http://b.test"]
    assert s.provider_configured is False


def test_encoding_unavailable_error_shape() -> None:
    err = EncodingUnavailableError("missing cache", details={"encoding": "o200k_base"})
    assert err.http_status == 503
    assert err.to_payload()["error"]["code"] == "encoding_unavailable"


def test_trace_collector_enforces_max_events_cap() -> None:
    collector = TraceCollector(max_events=2)
    assert collector.add(event_type="e1", component="c") is not None
    assert collector.add(event_type="e2", component="c") is not None
    assert collector.add(event_type="e3", component="c") is None
    assert len(collector.events) == 2


def test_db_session_repositories_purge_and_unexpected_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "repo_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    reset_engine()
    try:
        init_db()
        gen = get_db()
        db = next(gen)
        try:
            old_run = create_run(db, task_type="token_count", input_summary={}, implementation_version="1.0.0")
            old_run_id = old_run.id
            old_run.created_at = datetime.now(timezone.utc) - timedelta(days=60)
            db.commit()

            recent_run = create_run(db, task_type="token_count", input_summary={}, implementation_version="1.0.0")
            recent_run_id = recent_run.id
            assert purge_old_runs(db, older_than_days=30) == 1
            assert get_run_detail(db, recent_run_id).id == recent_run_id
            with pytest.raises(NotFoundError):
                get_run_detail(db, old_run_id)
            with pytest.raises(NotFoundError):
                get_run_traces(db, "missing")
            with pytest.raises(NotFoundError):
                delete_run(db, "missing")

            # Unexpected internal exception must be recorded cleanly and re-raised
            def boom(_collector: TraceCollector):
                raise RuntimeError("boom")

            with pytest.raises(RuntimeError, match="boom"):
                execute_tracked_run(
                    db=db,
                    task_type="token_count",
                    input_summary={},
                    config_snapshot={},
                    encoding_name="o200k_base",
                    operation=boom,
                )
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
        with get_session_factory()() as db2:
            assert db2 is not None
    finally:
        reset_engine()
        get_settings.cache_clear()


def test_health_endpoint_degraded_when_db_raises(api_client, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy.orm import Session

    def failing_execute(self, *args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(Session, "execute", failing_execute)
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "degraded"
    assert resp.json()["database"]["connected"] is False
