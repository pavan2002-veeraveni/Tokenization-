"""First-class CLI runner for all five Tokenisation Assessment tasks.

Examples:
    python -m app.cli token-count --text "Hello world" --encoding o200k_base --compare-all
    python -m app.cli cost-estimate --model gpt-4o-mini --input-tokens 10000 --output-tokens 2500
    python -m app.cli safe-truncate --text "Hello world" --max-tokens 3 --encoding cl100k_base
    python -m app.cli chunk-text --use-fixture-50k --chunk-size 512 --overlap 64
    python -m app.cli divergence-report --encoding o200k_base --compare-all
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import AssessmentError
from app.core.sanitization import summarize_text_safely
from app.core.tracing import TraceCollector
from app.db.repositories import purge_old_runs
from app.db.session import get_session_factory, init_db
from app.services.agent_loop import run_budgeted_agent_loop
from app.services.chunking import run_chunk_text
from app.services.cost_estimate import run_cost_estimate
from app.services.divergence_report import render_divergence_ascii, render_divergence_svg, run_divergence_report
from app.services.orchestrator import execute_tracked_run
from app.services.pricing import load_pricing_table
from app.services.safe_truncate import run_safe_truncate
from app.services.token_count import run_token_count


def _emit(payload: dict[str, Any], *, trace_out: str | None = None, trace_events: list[dict[str, Any]] | None = None, run_id: str | None = None) -> None:
    if trace_out and trace_events is not None:
        out_path = Path(trace_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "run_id": run_id,
            "task_type": payload.get("task_type"),
            "result_summary": {
                k: v
                for k, v in payload.items()
                if k not in ("truncated_text", "measurements", "encoding_matrix", "chunks")
            },
            "traces": trace_events,
        }
        out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _run_with_optional_persistence(
    *,
    task_type: str,
    persist: bool,
    input_summary: dict[str, Any],
    config_snapshot: dict[str, Any],
    encoding_name: str | None,
    operation: Any,
) -> tuple[str | None, dict[str, Any], list[dict[str, Any]]]:
    settings = get_settings()
    if persist:
        init_db()
        with get_session_factory()() as db:
            run_id, result, traces = execute_tracked_run(
                db=db,
                task_type=task_type,
                input_summary=input_summary,
                config_snapshot=config_snapshot,
                encoding_name=encoding_name,
                operation=operation,
                settings=settings,
            )
            return run_id, result, traces
    collector = TraceCollector()
    collector.add(event_type="cli_run_started", component="app.cli", details={"task_type": task_type})
    result = operation(collector)
    collector.add(event_type="cli_run_succeeded", component="app.cli", details={"task_type": task_type})
    return None, result, collector.to_list()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Tokenisation Assessment Platform CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    # Task 1
    p_count = sub.add_parser("token-count", help="Task 1: Count tokens locally with tiktoken")
    p_count.add_argument("--text", required=True, help="Input text to tokenize")
    p_count.add_argument("--encoding", default="o200k_base", help="Encoding: o200k_base, cl100k_base, or p50k_base")
    p_count.add_argument("--compare-all", action="store_true", help="Compare all three supported encodings")
    p_count.add_argument("--compare-with-provider", action="store_true", help="Optional real API call (needs OPENAI_API_KEY)")
    p_count.add_argument("--provider-model", default=None, help="Optional provider model ID")
    p_count.add_argument("--max-budget", type=int, default=None, help="Pre-call input token budget")
    p_count.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_count.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Task 2
    p_cost = sub.add_parser("cost-estimate", help="Task 2: Estimate USD cost from pricing fixture table")
    p_cost.add_argument("--model", required=True, help="Model ID in pricing table (e.g. gpt-4o-mini)")
    p_cost.add_argument("--input-tokens", type=int, required=True, help="Non-negative input token count")
    p_cost.add_argument("--output-tokens", type=int, required=True, help="Non-negative output token count")
    p_cost.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_cost.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Task 3
    p_trunc = sub.add_parser("safe-truncate", help="Task 3: Truncate text safely on token boundaries")
    p_trunc.add_argument("--text", required=True, help="Input text to truncate")
    p_trunc.add_argument("--max-tokens", type=int, required=True, help="Token budget (>= 0)")
    p_trunc.add_argument("--encoding", default="o200k_base", help="Encoding name")
    p_trunc.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_trunc.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Task 4
    p_chunk = sub.add_parser("chunk-text", help="Task 4: Split fixture or text into overlapping token-bounded chunks")
    p_chunk.add_argument("--use-fixture-50k", action="store_true", help="Use deterministic 50,000-word fixture")
    p_chunk.add_argument("--text", default=None, help="Custom text (if not using fixture)")
    p_chunk.add_argument("--encoding", default="o200k_base", help="Encoding name")
    p_chunk.add_argument("--chunk-size", type=int, default=512, help="Positive max tokens per chunk")
    p_chunk.add_argument("--overlap", type=int, default=64, help="Non-negative overlap (< chunk_size)")
    p_chunk.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_chunk.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Task 5
    p_rep = sub.add_parser("divergence-report", help="Task 5: Measure English, code, and non-Latin divergence")
    p_rep.add_argument("--encoding", default="o200k_base", help="Primary encoding name")
    p_rep.add_argument("--compare-all", action="store_true", help="Include matrix across all supported encodings")
    p_rep.add_argument("--chart-out", default=None, help="Write static SVG chart to path")
    p_rep.add_argument("--ascii-chart", action="store_true", help="Print ASCII bar chart to stderr alongside JSON")
    p_rep.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_rep.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Stretch Task: Token-budgeted agent loop
    p_agent = sub.add_parser("agent-loop", help="Stretch: Run token-budgeted agent loop demo")
    p_agent.add_argument("--encoding", default="o200k_base", help="Encoding name")
    p_agent.add_argument("--model", default="gpt-4o-mini", help="Pricing fixture model")
    p_agent.add_argument("--step-budget", type=int, default=32, help="Per-step token budget")
    p_agent.add_argument("--total-usd-budget", type=float, default=0.00005, help="Cumulative USD cap")
    p_agent.add_argument("--max-steps", type=int, default=5, help="Hard step limit")
    p_agent.add_argument("--persist", action="store_true", help="Persist run and sanitized trace in DB")
    p_agent.add_argument("--trace-out", default=None, help="Write sanitized structured trace JSON to path")

    # Retention maintenance
    p_purge = sub.add_parser("purge-runs", help="Delete persisted runs older than N days")
    p_purge.add_argument("--older-than-days", type=int, required=True, help="Age threshold in days")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = get_settings()

    try:
        if args.command == "token-count":
            run_id, result, traces = _run_with_optional_persistence(
                task_type="token_count",
                persist=args.persist,
                input_summary={**summarize_text_safely(args.text), "encoding_name": args.encoding},
                config_snapshot={"encoding_name": args.encoding, "compare_with_provider": args.compare_with_provider},
                encoding_name=args.encoding,
                operation=lambda c: run_token_count(
                    text=args.text,
                    encoding_name=args.encoding,
                    include_all_encodings=args.compare_all,
                    compare_with_provider=args.compare_with_provider,
                    provider_model=args.provider_model,
                    max_input_tokens_budget=args.max_budget,
                    settings=settings,
                    trace=c,
                ),
            )
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "cost-estimate":
            pricing = load_pricing_table(settings.pricing_table_path)
            run_id, result, traces = _run_with_optional_persistence(
                task_type="cost_estimate",
                persist=args.persist,
                input_summary={"model": args.model, "input_tokens": args.input_tokens, "output_tokens": args.output_tokens},
                config_snapshot={"pricing_table_version": pricing["table_version"], "model": args.model},
                encoding_name=None,
                operation=lambda c: run_cost_estimate(
                    model=args.model,
                    input_tokens=args.input_tokens,
                    output_tokens=args.output_tokens,
                    pricing_table=pricing,
                    settings=settings,
                    trace=c,
                ),
            )
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "safe-truncate":
            run_id, result, traces = _run_with_optional_persistence(
                task_type="safe_truncate",
                persist=args.persist,
                input_summary={**summarize_text_safely(args.text), "max_tokens": args.max_tokens, "encoding_name": args.encoding},
                config_snapshot={"encoding_name": args.encoding, "max_tokens": args.max_tokens},
                encoding_name=args.encoding,
                operation=lambda c: run_safe_truncate(
                    text=args.text,
                    max_tokens=args.max_tokens,
                    encoding_name=args.encoding,
                    settings=settings,
                    trace=c,
                ),
            )
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "chunk-text":
            use_fixture = bool(args.use_fixture_50k or args.text is None)
            run_id, result, traces = _run_with_optional_persistence(
                task_type="chunk_text",
                persist=args.persist,
                input_summary={
                    "source_kind": "synthetic_50000_word_fixture" if use_fixture else "custom_input",
                    "chunk_size": args.chunk_size,
                    "overlap": args.overlap,
                    "encoding_name": args.encoding,
                },
                config_snapshot={"use_fixture_50k": use_fixture, "chunk_size": args.chunk_size, "overlap": args.overlap},
                encoding_name=args.encoding,
                operation=lambda c: run_chunk_text(
                    text=args.text,
                    use_fixture_50k=use_fixture,
                    encoding_name=args.encoding,
                    chunk_size=args.chunk_size,
                    overlap=args.overlap,
                    settings=settings,
                    trace=c,
                ),
            )
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "divergence-report":
            run_id, result, traces = _run_with_optional_persistence(
                task_type="divergence_report",
                persist=args.persist,
                input_summary={"encoding_name": args.encoding, "compare_all": args.compare_all},
                config_snapshot={"encoding_name": args.encoding, "compare_all": args.compare_all},
                encoding_name=args.encoding,
                operation=lambda c: run_divergence_report(
                    encoding_name=args.encoding,
                    compare_all_encodings=args.compare_all,
                    trace=c,
                ),
            )
            if args.chart_out:
                chart_path = Path(args.chart_out)
                chart_path.parent.mkdir(parents=True, exist_ok=True)
                chart_path.write_text(render_divergence_svg(result), encoding="utf-8")
            if args.ascii_chart:
                print(render_divergence_ascii(result), file=sys.stderr)
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "agent-loop":
            demo_steps = [
                "Step 1 fits cleanly inside budget.",
                "Step 2 exceeds the single-step token budget so the agent must truncate safely on token boundaries before spending tokens. " * 2,
                "Step 3 simulates a large document that exceeds three times the per-step budget, forcing overlapping token-bounded chunking. " * 6,
                "Step 4 should halt before execution once the cumulative USD cap is reached.",
            ]
            run_id, result, traces = _run_with_optional_persistence(
                task_type="agent_loop",
                persist=args.persist,
                input_summary={"planned_steps": len(demo_steps), "step_budget": args.step_budget, "total_usd_budget": args.total_usd_budget},
                config_snapshot={"encoding_name": args.encoding, "model": args.model, "max_steps": args.max_steps},
                encoding_name=args.encoding,
                operation=lambda c: run_budgeted_agent_loop(
                    goal="Execute multi-step goal within strict token and USD budgets.",
                    steps=demo_steps,
                    encoding_name=args.encoding,
                    model=args.model,
                    per_step_token_budget=args.step_budget,
                    total_usd_budget=args.total_usd_budget,
                    max_steps=args.max_steps,
                    settings=settings,
                    trace=c,
                ),
            )
            _emit(result, trace_out=args.trace_out, trace_events=traces, run_id=run_id)
            return 0

        if args.command == "purge-runs":
            init_db()
            with get_session_factory()() as db:
                deleted = purge_old_runs(db, older_than_days=args.older_than_days)
            print(json.dumps({"deleted_runs": deleted, "older_than_days": args.older_than_days}, indent=2))
            return 0

    except AssessmentError as exc:
        print(json.dumps(exc.to_payload(run_id=getattr(exc, "run_id", None)), indent=2), file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
