"""Stretch Task: Token-budgeted agent loop demonstrating live budget-driven behavior.

Shows the agent inspecting token counts and estimated USD BEFORE each step and
changing its execution path dynamically:
1. Context fits within budget -> send full context directly.
2. Context exceeds step budget -> safely truncate on token boundaries (Task 3).
3. Document far exceeds single window -> switch to overlapping chunking (Task 4).
4. Cumulative USD/token budget would be exceeded -> halt cleanly (never overspend).
5. Step limit cap reached -> terminate deterministically with explicit limit log.
"""

from __future__ import annotations

import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.errors import ValidationError
from app.core.tracing import TraceCollector
from app.services.chunking import run_chunk_text
from app.services.cost_estimate import run_cost_estimate
from app.services.safe_truncate import run_safe_truncate
from app.services.token_count import run_token_count
from app.services.tokenizer import DEFAULT_ENCODING, validate_encoding_name


def run_budgeted_agent_loop(
    *,
    goal: str,
    steps: list[str],
    encoding_name: str = DEFAULT_ENCODING,
    model: str = "gpt-4o-mini",
    per_step_token_budget: int = 40,
    expected_output_tokens_per_step: int = 25,
    total_usd_budget: float = 0.0001,
    max_steps: int = 5,
    chunk_threshold_multiplier: int = 3,
    settings: Settings | None = None,
    trace: TraceCollector | None = None,
) -> dict[str, Any]:
    """Execute a deterministic offline agent goal loop governed by token and USD budgets."""
    cfg = settings or get_settings()
    collector = trace or TraceCollector()
    start = time.perf_counter()

    validated_encoding = validate_encoding_name(encoding_name)
    if not isinstance(goal, str) or not goal.strip():
        raise ValidationError("goal must be a non-empty string.", code="invalid_goal")
    if not isinstance(steps, list) or not steps:
        raise ValidationError("steps must be a non-empty list of step context strings.", code="invalid_steps")
    if isinstance(per_step_token_budget, bool) or not isinstance(per_step_token_budget, int) or per_step_token_budget < 1:
        raise ValidationError("per_step_token_budget must be a positive integer.", code="invalid_budget")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1:
        raise ValidationError("max_steps must be a positive integer.", code="invalid_step_limit")
    if isinstance(total_usd_budget, bool) or not isinstance(total_usd_budget, (int, float)) or total_usd_budget < 0:
        raise ValidationError("total_usd_budget must be non-negative.", code="invalid_usd_budget")

    capped_max_steps = min(max_steps, cfg.max_loop_iterations)
    cumulative_tokens_sent = 0
    cumulative_est_usd = 0.0
    step_records: list[dict[str, Any]] = []
    actions_taken: list[str] = []
    halted_reason: str | None = None

    collector.add(
        event_type="agent_goal_started",
        component="services.agent_loop",
        budget_metadata={
            "per_step_token_budget": per_step_token_budget,
            "total_usd_budget": total_usd_budget,
            "max_steps": capped_max_steps,
        },
        details={
            "goal_char_count": len(goal),
            "planned_steps": len(steps),
            "encoding": validated_encoding,
            "model": model,
            "offline_simulation": True,
        },
    )

    for idx, raw_step_context in enumerate(steps, start=1):
        if idx > capped_max_steps:
            halted_reason = f"Step limit reached (max_steps={capped_max_steps})."
            collector.add(
                event_type="agent_step_limit_reached",
                component="services.agent_loop",
                budget_metadata={"step": idx, "max_steps": capped_max_steps},
                details={"message": halted_reason},
            )
            break

        step_start = time.perf_counter()
        raw_count = run_token_count(
            text=raw_step_context,
            encoding_name=validated_encoding,
            settings=cfg,
        )["token_count"]

        action = "send_full"
        prepared_tokens = raw_count
        chunk_count = 1
        was_truncated = False

        # Branch behavior dynamically based on measured token count!
        if raw_count > per_step_token_budget * chunk_threshold_multiplier:
            action = "chunk_and_select_first"
            chunk_res = run_chunk_text(
                text=raw_step_context,
                use_fixture_50k=False,
                encoding_name=validated_encoding,
                chunk_size=per_step_token_budget,
                overlap=max(1, min(8, per_step_token_budget // 4)) if per_step_token_budget > 1 else 0,
                settings=cfg,
            )
            chunk_count = chunk_res["chunk_count"]
            prepared_tokens = chunk_res["chunks"][0]["token_count"] if chunk_res["chunks"] else 0
            was_truncated = True
        elif raw_count > per_step_token_budget:
            action = "truncate_to_budget"
            trunc_res = run_safe_truncate(
                text=raw_step_context,
                max_tokens=per_step_token_budget,
                encoding_name=validated_encoding,
                settings=cfg,
            )
            prepared_tokens = trunc_res["output_token_count"]
            was_truncated = trunc_res["was_truncated"]

        cost_res = run_cost_estimate(
            model=model,
            input_tokens=prepared_tokens,
            output_tokens=expected_output_tokens_per_step,
            settings=cfg,
        )
        step_est_usd = float(cost_res["estimated_total_usd"])

        if cumulative_est_usd + step_est_usd > float(total_usd_budget):
            halted_reason = (
                f"USD budget cap reached before step {idx} "
                f"(projected ${cumulative_est_usd + step_est_usd:.8f} > ${float(total_usd_budget):.8f})."
            )
            action = "halt_budget_exceeded"
            actions_taken.append(action)
            step_records.append(
                {
                    "step": idx,
                    "original_tokens": raw_count,
                    "prepared_tokens": prepared_tokens,
                    "action": action,
                    "was_truncated": was_truncated,
                    "chunk_count": chunk_count,
                    "estimated_step_usd": step_est_usd,
                    "executed": False,
                }
            )
            collector.add(
                event_type="agent_budget_halt",
                component="services.agent_loop",
                duration_ms=(time.perf_counter() - step_start) * 1000.0,
                budget_metadata={
                    "step": idx,
                    "cumulative_est_usd": round(cumulative_est_usd, 8),
                    "projected_est_usd": round(cumulative_est_usd + step_est_usd, 8),
                    "total_usd_budget": float(total_usd_budget),
                },
                details={"action": action, "reason": halted_reason},
            )
            break

        cumulative_tokens_sent += prepared_tokens
        cumulative_est_usd += step_est_usd
        actions_taken.append(action)
        step_records.append(
            {
                "step": idx,
                "original_tokens": raw_count,
                "prepared_tokens": prepared_tokens,
                "action": action,
                "was_truncated": was_truncated,
                "chunk_count": chunk_count,
                "estimated_step_usd": step_est_usd,
                "executed": True,
            }
        )
        collector.add(
            event_type="agent_step_planned",
            component="services.agent_loop",
            duration_ms=(time.perf_counter() - step_start) * 1000.0,
            budget_metadata={
                "step": idx,
                "per_step_token_budget": per_step_token_budget,
                "original_tokens": raw_count,
                "prepared_tokens": prepared_tokens,
                "within_step_budget": prepared_tokens <= per_step_token_budget,
                "cumulative_est_usd": round(cumulative_est_usd, 8),
            },
            details={
                "action": action,
                "chunk_count": chunk_count,
                "was_truncated": was_truncated,
                "estimated_step_usd": step_est_usd,
                "behavior_changed": action != "send_full",
            },
        )

    duration_ms = (time.perf_counter() - start) * 1000.0
    return {
        "task_type": "agent_loop",
        "is_stretch_task": True,
        "offline_simulation": True,
        "encoding": validated_encoding,
        "model": model,
        "per_step_token_budget": per_step_token_budget,
        "total_usd_budget": float(total_usd_budget),
        "max_steps": capped_max_steps,
        "steps_planned": len(steps),
        "steps_executed": sum(1 for s in step_records if s["executed"]),
        "cumulative_tokens_sent": cumulative_tokens_sent,
        "cumulative_estimated_usd": round(cumulative_est_usd, 8),
        "behavior_changed_count": sum(1 for a in actions_taken if a != "send_full"),
        "actions_taken": actions_taken,
        "halted_reason": halted_reason,
        "steps": step_records,
        "duration_ms": round(duration_ms, 3),
    }
