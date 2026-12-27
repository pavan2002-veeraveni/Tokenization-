"""Task 3: Token-boundary safe truncation with round-trip budget validation."""

from __future__ import annotations

import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.errors import ValidationError
from app.core.tracing import TraceCollector
from app.services.tokenizer import (
    DEFAULT_ENCODING,
    decode_tokens,
    encode_text,
    validate_encoding_name,
    validate_text_input,
)


def _is_valid_unicode(text: str) -> bool:
    """Verify text encodes cleanly as UTF-8 with no surrogate code points."""
    try:
        text.encode("utf-8", errors="strict")
        return True
    except UnicodeEncodeError:
        return False


def run_safe_truncate(
    *,
    text: str,
    max_tokens: int,
    encoding_name: str = DEFAULT_ENCODING,
    settings: Settings | None = None,
    trace: TraceCollector | None = None,
) -> dict[str, Any]:
    """Truncate text strictly on token boundaries so re-encoded count <= max_tokens.

    Policy:
    - max_tokens < 0: raises ValidationError (deterministic, never retried).
    - max_tokens == 0: returns empty string "", output_tokens=0.
    - Empty input "": returns "", original_tokens=0, output_tokens=0, was_truncated=False.
    - Invalid encoding: raises ValidationError.
    - Never slices encoded UTF-8 bytes directly; slices token IDs and decodes via tiktoken.
    - Re-encodes decoded result and trims in a bounded loop if a BPE boundary merges upward.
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

    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
        raise ValidationError("max_tokens must be an integer.", code="invalid_max_tokens")
    if max_tokens < 0:
        raise ValidationError(
            f"max_tokens must be >= 0 (got {max_tokens}).",
            code="negative_max_tokens",
            details={"max_tokens": max_tokens},
        )
    if max_tokens > cfg.max_token_budget:
        raise ValidationError(
            f"max_tokens ({max_tokens}) exceeds system budget cap ({cfg.max_token_budget}).",
            code="max_tokens_cap_exceeded",
            details={"max_tokens": max_tokens, "max_token_budget": cfg.max_token_budget},
        )

    original_tokens = encode_text(validated_text, validated_encoding) if validated_text else []
    original_count = len(original_tokens)
    adjustment_steps = 0

    if max_tokens == 0 or original_count == 0:
        truncated_text = ""
        output_tokens: list[int] = []
        was_truncated = max_tokens == 0 and original_count > 0
    elif original_count <= max_tokens:
        truncated_text = validated_text
        output_tokens = original_tokens
        was_truncated = False
    else:
        slice_len = max_tokens
        truncated_text = ""
        output_tokens = []
        max_adjust = min(slice_len, cfg.max_loop_iterations)
        for _ in range(max_adjust + 1):
            candidate_tokens = original_tokens[:slice_len]
            candidate_text = decode_tokens(candidate_tokens, validated_encoding)
            reencoded = encode_text(candidate_text, validated_encoding)
            if len(reencoded) <= max_tokens:
                truncated_text = candidate_text
                output_tokens = reencoded
                break
            slice_len -= 1
            adjustment_steps += 1
        was_truncated = True

    unicode_valid = _is_valid_unicode(truncated_text)
    within_budget = len(output_tokens) <= max_tokens
    duration_ms = (time.perf_counter() - start) * 1000.0

    collector.add(
        event_type="safe_truncate_completed",
        component="services.safe_truncate",
        duration_ms=duration_ms,
        budget_metadata={
            "max_tokens": max_tokens,
            "original_tokens": original_count,
            "output_tokens": len(output_tokens),
            "within_budget": within_budget,
        },
        details={
            "encoding": validated_encoding,
            "was_truncated": was_truncated,
            "unicode_valid": unicode_valid,
            "roundtrip_adjustment_steps": adjustment_steps,
            "byte_sliced": False,
            "network_call_made": False,
        },
    )

    return {
        "task_type": "safe_truncate",
        "encoding": validated_encoding,
        "max_tokens": max_tokens,
        "original_char_count": len(validated_text),
        "original_token_count": original_count,
        "output_char_count": len(truncated_text),
        "output_token_count": len(output_tokens),
        "was_truncated": was_truncated,
        "within_budget": within_budget,
        "unicode_valid": unicode_valid,
        "roundtrip_adjustment_steps": adjustment_steps,
        "truncated_text": truncated_text,
        "note": (
            "Sliced strictly on BPE token boundaries and decoded via tiktoken. "
            "Valid UTF-8 Unicode is preserved without cutting bytes; token boundaries "
            "are not guaranteed to align with human word boundaries."
        ),
        "duration_ms": round(duration_ms, 3),
    }
