"""Task 1: Local token counting with optional provider usage comparison."""

from __future__ import annotations

import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.errors import BudgetExceededError, ValidationError
from app.core.tracing import TraceCollector
from app.providers.openai_adapter import OpenAIUsageAdapter
from app.services.tokenizer import (
    DEFAULT_ENCODING,
    SUPPORTED_ENCODINGS,
    encode_text,
    validate_encoding_name,
    validate_text_input,
)

MAX_PREVIEW_TOKENS = 64


def run_token_count(
    *,
    text: str,
    encoding_name: str = DEFAULT_ENCODING,
    include_all_encodings: bool = False,
    compare_with_provider: bool = False,
    provider_model: str | None = None,
    max_input_tokens_budget: int | None = None,
    settings: Settings | None = None,
    trace: TraceCollector | None = None,
    provider_adapter: OpenAIUsageAdapter | None = None,
) -> dict[str, Any]:
    """Count tokens locally with tiktoken and optionally compare with provider usage.

    Local token counts are always computed offline with no network call.
    Provider usage is ONLY populated when compare_with_provider=True and a real
    provider call succeeds and passes response validation.
    """
    cfg = settings or get_settings()
    collector = trace or TraceCollector()
    start = time.perf_counter()

    validated_encoding = validate_encoding_name(encoding_name)
    validated_text = validate_text_input(
        text,
        max_chars=cfg.max_input_chars,
        max_bytes=cfg.max_input_bytes,
        allow_empty=True,
    )

    budget_limit = (
        max_input_tokens_budget
        if max_input_tokens_budget is not None
        else cfg.provider_max_input_tokens_budget
    )
    if not isinstance(budget_limit, int) or isinstance(budget_limit, bool) or budget_limit < 1:
        raise ValidationError(
            "max_input_tokens_budget must be a positive integer.",
            code="invalid_budget",
        )
    if budget_limit > cfg.max_token_budget:
        raise ValidationError(
            f"max_input_tokens_budget ({budget_limit}) exceeds system cap ({cfg.max_token_budget}).",
            code="budget_cap_exceeded",
        )

    enc_start = time.perf_counter()
    tokens = encode_text(validated_text, validated_encoding)
    enc_ms = (time.perf_counter() - enc_start) * 1000.0

    char_count = len(validated_text)
    byte_count = len(validated_text.encode("utf-8"))
    word_count = len(validated_text.split()) if validated_text.strip() else 0
    token_count = len(tokens)

    collector.add(
        event_type="local_token_count",
        component="services.token_count",
        duration_ms=enc_ms,
        budget_metadata={
            "max_input_tokens_budget": budget_limit,
            "local_token_count": token_count,
            "within_budget": token_count <= budget_limit,
        },
        details={
            "encoding": validated_encoding,
            "char_count": char_count,
            "byte_count": byte_count,
            "word_count": word_count,
            "token_count": token_count,
            "network_call_made": False,
        },
    )

    all_encodings_comparison: list[dict[str, Any]] = []
    if include_all_encodings:
        cmp_start = time.perf_counter()
        for name in SUPPORTED_ENCODINGS:
            t_list = tokens if name == validated_encoding else encode_text(validated_text, name)
            all_encodings_comparison.append(
                {
                    "encoding": name,
                    "token_count": len(t_list),
                    "chars_per_token": round(char_count / len(t_list), 4) if t_list else None,
                    "tokens_per_char": round(len(t_list) / char_count, 4) if char_count else 0.0,
                }
            )
        collector.add(
            event_type="multi_encoding_comparison",
            component="services.token_count",
            duration_ms=(time.perf_counter() - cmp_start) * 1000.0,
            details={"encodings_compared": list(SUPPORTED_ENCODINGS.keys())},
        )

    provider_comparison: dict[str, Any] = {
        "requested": compare_with_provider,
        "executed": False,
        "source": None,
        "model": None,
        "status": "skipped",
        "reason": "Local-only run (compare_with_provider=False).",
        "actual_usage": None,
        "delta_prompt_tokens": None,
    }

    if compare_with_provider:
        # Enforce pre-call token budget BEFORE making any network request (never retry).
        if token_count > budget_limit:
            collector.add(
                event_type="budget_rejected",
                component="services.token_count",
                budget_metadata={
                    "max_input_tokens_budget": budget_limit,
                    "local_token_count": token_count,
                    "within_budget": False,
                },
                details={"reason": "Pre-call input token budget exceeded; provider call blocked."},
            )
            raise BudgetExceededError(
                f"Input token count ({token_count}) exceeds pre-call budget ({budget_limit}). Provider call blocked.",
                code="pre_call_budget_exceeded",
                details={"token_count": token_count, "max_input_tokens_budget": budget_limit},
            )

        target_model = (provider_model or cfg.openai_default_model).strip()
        if not target_model:
            raise ValidationError("provider_model must be non-empty when comparing with provider.")

        adapter = provider_adapter or OpenAIUsageAdapter(settings=cfg)
        provider_result = adapter.count_usage(
            text=validated_text,
            model=target_model,
            local_token_count=token_count,
            max_input_tokens_budget=budget_limit,
            trace=collector,
        )
        actual_prompt_tokens = provider_result["actual_usage"]["prompt_tokens"]
        provider_comparison = {
            "requested": True,
            "executed": True,
            "source": "provider_api_usage",
            "model": provider_result["model"],
            "status": "succeeded",
            "reason": "Actual token usage reported by provider API response.",
            "actual_usage": provider_result["actual_usage"],
            "delta_prompt_tokens": actual_prompt_tokens - token_count,
            "attempts": provider_result["attempts"],
            "note": (
                "Chat API usage includes provider-side message framing tokens, so "
                "provider prompt_tokens may exceed raw local text token count."
            ),
        }

    total_ms = (time.perf_counter() - start) * 1000.0
    return {
        "task_type": "token_count",
        "encoding": validated_encoding,
        "measurement_label": "Local estimate (tiktoken offline BPE count)",
        "is_local_estimate": True,
        "char_count": char_count,
        "byte_count": byte_count,
        "word_count": word_count,
        "token_count": token_count,
        "chars_per_token": round(char_count / token_count, 4) if token_count else None,
        "tokens_per_char": round(token_count / char_count, 4) if char_count else 0.0,
        "token_ids_preview": tokens[:MAX_PREVIEW_TOKENS],
        "token_ids_preview_truncated": len(tokens) > MAX_PREVIEW_TOKENS,
        "all_encodings_comparison": all_encodings_comparison,
        "provider_comparison": provider_comparison,
        "budget": {
            "max_input_tokens_budget": budget_limit,
            "within_budget": token_count <= budget_limit,
        },
        "duration_ms": round(total_ms, 3),
    }
