"""Task 2: Validated USD input/output cost estimation from configurable price table."""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any

from app.core.config import Settings, get_settings
from app.core.errors import ValidationError
from app.core.tracing import TraceCollector
from app.services.pricing import load_pricing_table

ONE_MILLION = Decimal("1000000")


def _validate_token_count(value: Any, *, field_name: str, max_tokens: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(
            f"'{field_name}' must be an integer.",
            code="invalid_token_count",
            details={"field": field_name},
        )
    if value < 0:
        raise ValidationError(
            f"'{field_name}' must be non-negative (got {value}).",
            code="negative_token_count",
            details={"field": field_name, "value": value},
        )
    if value > max_tokens:
        raise ValidationError(
            f"'{field_name}' ({value}) exceeds maximum allowed ({max_tokens}).",
            code="token_count_cap_exceeded",
            details={"field": field_name, "value": value, "max_allowed": max_tokens},
        )
    return value


def run_cost_estimate(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    pricing_table: dict[str, Any] | None = None,
    settings: Settings | None = None,
    trace: TraceCollector | None = None,
) -> dict[str, Any]:
    """Estimate input, output, and total USD cost using Decimal arithmetic."""
    cfg = settings or get_settings()
    collector = trace or TraceCollector()
    start = time.perf_counter()

    table = pricing_table if pricing_table is not None else load_pricing_table(cfg.pricing_table_path)
    if not isinstance(model, str) or not model.strip():
        raise ValidationError(
            "Model name must be a non-empty string.",
            code="invalid_model",
            details={"available_models": list(table["models"].keys())},
        )

    model_id = model.strip()
    model_entry = table["models"].get(model_id)
    if model_entry is None:
        raise ValidationError(
            f"Unknown model '{model_id}'. Available models: {', '.join(table['models'].keys())}.",
            code="unknown_model",
            details={"model": model_id, "available_models": list(table["models"].keys())},
        )

    in_tokens = _validate_token_count(input_tokens, field_name="input_tokens", max_tokens=cfg.max_cost_tokens)
    out_tokens = _validate_token_count(output_tokens, field_name="output_tokens", max_tokens=cfg.max_cost_tokens)

    input_rate = Decimal(str(model_entry["input_usd_per_1m"]))
    output_rate = Decimal(str(model_entry["output_usd_per_1m"]))

    input_cost = (Decimal(in_tokens) * input_rate) / ONE_MILLION
    output_cost = (Decimal(out_tokens) * output_rate) / ONE_MILLION
    total_cost = input_cost + output_cost

    duration_ms = (time.perf_counter() - start) * 1000.0
    collector.add(
        event_type="cost_estimated",
        component="services.cost_estimate",
        duration_ms=duration_ms,
        budget_metadata={
            "max_cost_tokens": cfg.max_cost_tokens,
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
        },
        details={
            "model": model_id,
            "pricing_table_version": table["table_version"],
            "price_type": model_entry["price_type"],
            "is_estimate": True,
            "estimated_total_usd": round(float(total_cost), 8),
            "network_call_made": False,
        },
    )

    return {
        "task_type": "cost_estimate",
        "is_estimate": True,
        "label": "Estimated USD (local calculation — not billed provider usage)",
        "currency": table["currency"],
        "model": model_id,
        "model_display_name": model_entry["display_name"],
        "default_encoding": model_entry["default_encoding"],
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "total_tokens": in_tokens + out_tokens,
        "rates": {
            "input_usd_per_1m": model_entry["input_usd_per_1m"],
            "output_usd_per_1m": model_entry["output_usd_per_1m"],
            "price_type": model_entry["price_type"],
            "source": model_entry["source"],
            "as_of": model_entry["as_of"],
        },
        "estimated_input_usd": round(float(input_cost), 8),
        "estimated_output_usd": round(float(output_cost), 8),
        "estimated_total_usd": round(float(total_cost), 8),
        "pricing_table_version": table["table_version"],
        "disclaimer": table["disclaimer"],
        "duration_ms": round(duration_ms, 3),
    }
