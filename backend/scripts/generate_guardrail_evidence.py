"""Generate sanitized guardrail-firing trace artifacts under ../traces/.

Uses offline httpx.MockTransport for provider failure scenarios (clearly tagged
`simulated_transport: true`) — never fabricates live API usage or secrets.

Run from backend/:
    .venv/Scripts/python.exe scripts/generate_guardrail_evidence.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings  # noqa: E402
from app.core.errors import AssessmentError  # noqa: E402
from app.core.tracing import TraceCollector  # noqa: E402
from app.providers.openai_adapter import OpenAIUsageAdapter  # noqa: E402
from app.services.agent_loop import run_budgeted_agent_loop  # noqa: E402
from app.services.chunking import run_chunk_text  # noqa: E402
from app.services.token_count import run_token_count  # noqa: E402

TRACES_DIR = BACKEND_ROOT.parent / "traces"


def _write(filename: str, payload: dict[str, Any]) -> None:
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    out = TRACES_DIR / filename
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out.relative_to(BACKEND_ROOT.parent).as_posix()}")


def _mock_settings() -> Settings:
    return Settings(
        openai_api_key="mock-not-a-real-key",
        provider_timeout_seconds=0.5,
        provider_max_retries=2,
        provider_backoff_base_seconds=0.05,
        provider_backoff_max_seconds=0.1,
        provider_max_input_tokens_budget=25,
    )


def main() -> int:
    # 1. Step limit / chunk cap guardrail
    t_limit = TraceCollector(run_id="guardrail-step-limit")
    tight = Settings(max_chunks=5, max_loop_iterations=10)
    try:
        run_chunk_text(use_fixture_50k=True, chunk_size=128, overlap=16, settings=tight, trace=t_limit)
    except AssessmentError as exc:
        t_limit.add(
            event_type="limit_enforced",
            component="services.chunking",
            details={"code": exc.code, "category": exc.category, "message": exc.message, "retryable": exc.retryable},
        )
        _write(
            "guardrail_step_limit.json",
            {"guardrail": "step_limit", "simulated_transport": False, "outcome": "halted_safely", "error": exc.to_payload(), "traces": t_limit.to_list()},
        )

    # 2. Per-call timeout firing (bounded retries exhausted)
    t_timeout = TraceCollector(run_id="guardrail-timeout")
    timeout_adapter = OpenAIUsageAdapter(
        settings=_mock_settings(),
        transport=httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("simulated read timeout", request=req))),
        sleep_fn=lambda _s: None,
    )
    try:
        timeout_adapter.count_usage(text="timeout probe", model="gpt-4o-mini", local_token_count=2, max_input_tokens_budget=25, trace=t_timeout)
    except AssessmentError as exc:
        _write(
            "guardrail_timeout.json",
            {"guardrail": "timeout", "simulated_transport": True, "outcome": "timed_out_after_bounded_retries", "error": exc.to_payload(), "traces": t_timeout.to_list()},
        )

    # 3. Capped exponential backoff retry on transient 503 (recovers on attempt 3)
    t_retry = TraceCollector(run_id="guardrail-retry")
    attempts = {"n": 0}
    backoff_delays: list[float] = []

    def _retry_handler(_req: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] < 3:
            return httpx.Response(503, json={"error": {"message": "simulated temporary overload"}})
        return httpx.Response(
            200,
            json={"model": "gpt-4o-mini", "usage": {"prompt_tokens": 9, "completion_tokens": 1, "total_tokens": 10}},
        )

    retry_adapter = OpenAIUsageAdapter(
        settings=_mock_settings(),
        transport=httpx.MockTransport(_retry_handler),
        sleep_fn=backoff_delays.append,
    )
    res_retry = run_token_count(
        text="retry backoff probe",
        encoding_name="o200k_base",
        compare_with_provider=True,
        settings=_mock_settings(),
        trace=t_retry,
        provider_adapter=retry_adapter,
    )
    _write(
        "guardrail_retry_backoff.json",
        {
            "guardrail": "retry_exponential_backoff",
            "simulated_transport": True,
            "outcome": "succeeded_after_retries",
            "attempts": attempts["n"],
            "backoff_delays_seconds": backoff_delays,
            "provider_comparison": res_retry["provider_comparison"],
            "traces": t_retry.to_list(),
        },
    )

    # 4. Pre-call token budget rejection (zero network calls made)
    t_budget = TraceCollector(run_id="guardrail-budget")
    try:
        run_token_count(
            text="oversized budget test " * 40,
            encoding_name="o200k_base",
            compare_with_provider=True,
            max_input_tokens_budget=20,
            settings=_mock_settings(),
            trace=t_budget,
        )
    except AssessmentError as exc:
        _write(
            "guardrail_budget_rejected.json",
            {"guardrail": "token_budget", "simulated_transport": False, "outcome": "rejected_before_network_call", "error": exc.to_payload(), "traces": t_budget.to_list()},
        )

    # 5. Output validation / quarantined inconsistent provider response
    t_quarantine = TraceCollector(run_id="guardrail-quarantine")
    bad_adapter = OpenAIUsageAdapter(
        settings=_mock_settings(),
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={"model": "gpt-4o-mini", "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 999}},
            )
        ),
        sleep_fn=lambda _s: None,
    )
    try:
        bad_adapter.count_usage(text="validation probe", model="gpt-4o-mini", local_token_count=2, max_input_tokens_budget=25, trace=t_quarantine)
    except AssessmentError as exc:
        _write(
            "guardrail_quarantined_response.json",
            {"guardrail": "output_validation_quarantine", "simulated_transport": True, "outcome": "quarantined_invalid_payload", "error": exc.to_payload(), "traces": t_quarantine.to_list()},
        )

    # 6. Stretch Task: Token-budgeted agent loop trace showing behavior changing dynamically
    t_agent = TraceCollector(run_id="stretch-agent-loop")
    agent_result = run_budgeted_agent_loop(
        goal="Summarize multi-step technical evidence within strict token and USD budgets.",
        steps=[
            "Step 1 fits cleanly inside budget.",
            "Step 2 is intentionally long enough to exceed the single-step token budget so the agent must truncate cleanly on token boundaries before spending tokens on the model call. " * 2,
            "Step 3 simulates a huge document that exceeds three times the per-step token window, forcing the agent to switch from truncation to overlapping token-bounded chunking automatically. " * 6,
            "Step 4 should halt before execution because the cumulative USD budget cap is already exhausted.",
        ],
        encoding_name="o200k_base",
        model="gpt-4o-mini",
        per_step_token_budget=32,
        expected_output_tokens_per_step=20,
        total_usd_budget=0.00005,
        max_steps=5,
        trace=t_agent,
    )
    _write(
        "06_stretch_agent_loop.json",
        {
            "run_id": "stretch-agent-loop",
            "task_type": "agent_loop",
            "is_stretch_task": True,
            "result_summary": agent_result,
            "traces": t_agent.to_list(),
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
