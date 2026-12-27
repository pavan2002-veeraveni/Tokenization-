"""Tests for the Stretch Task: token-budgeted agent loop."""

from __future__ import annotations

import pytest

from app.core.errors import ValidationError
from app.core.tracing import TraceCollector
from app.services.agent_loop import run_budgeted_agent_loop


def test_agent_loop_changes_behavior_from_tokens_and_usd_budget() -> None:
    trace = TraceCollector()
    res = run_budgeted_agent_loop(
        goal="Evaluate multi-step token budgeting.",
        steps=[
            "Short step fits.",
            "Medium step exceeding single window budget so truncation triggers safely on token boundaries. " * 4,
            "Huge document exceeding three times the window forcing overlapping token-bounded chunking automatically. " * 6,
            "Fourth step should halt once cumulative USD budget is exhausted.",
        ],
        per_step_token_budget=32,
        expected_output_tokens_per_step=20,
        total_usd_budget=0.00005,
        max_steps=5,
        trace=trace,
    )
    assert res["behavior_changed_count"] >= 2
    assert "send_full" in res["actions_taken"]
    assert "truncate_to_budget" in res["actions_taken"]
    assert "chunk_and_select_first" in res["actions_taken"]
    assert "halt_budget_exceeded" in res["actions_taken"]
    assert res["halted_reason"] is not None
    assert any(e.event_type == "agent_budget_halt" for e in trace.events)


def test_agent_loop_enforces_step_limit() -> None:
    trace = TraceCollector()
    res = run_budgeted_agent_loop(
        goal="Test step limit cap.",
        steps=["step one", "step two", "step three"],
        per_step_token_budget=32,
        expected_output_tokens_per_step=1,
        total_usd_budget=1.0,
        max_steps=2,
        trace=trace,
    )
    assert res["steps_executed"] == 2
    assert "Step limit reached" in (res["halted_reason"] or "")
    assert any(e.event_type == "agent_step_limit_reached" for e in trace.events)


def test_agent_loop_rejects_empty_goal() -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_budgeted_agent_loop(goal="", steps=["hello"])
    assert exc_info.value.code == "invalid_goal"
