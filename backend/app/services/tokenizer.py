"""Shared tiktoken encoding loader and input validation helpers."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import tiktoken

from app.core.errors import EncodingUnavailableError, ValidationError

SUPPORTED_ENCODINGS: dict[str, dict[str, str]] = {
    "o200k_base": {
        "name": "o200k_base",
        "description": "200k-token BPE vocabulary used by newer GPT-4o / o-series model families.",
        "model_family": "gpt-4o, gpt-4o-mini (reference)",
    },
    "cl100k_base": {
        "name": "cl100k_base",
        "description": "100k-token BPE vocabulary used by GPT-4, GPT-3.5-turbo, and embedding models.",
        "model_family": "gpt-4, gpt-3.5-turbo (reference)",
    },
    "p50k_base": {
        "name": "p50k_base",
        "description": "50k-token BPE vocabulary used by earlier code and text-davinci-003 models.",
        "model_family": "code-davinci-002, text-davinci-003 (reference)",
    },
}

DEFAULT_ENCODING = "o200k_base"


def list_supported_encodings() -> list[dict[str, str]]:
    """Return metadata for all supported named encodings."""
    return [dict(meta) for meta in SUPPORTED_ENCODINGS.values()]


def validate_encoding_name(encoding_name: str) -> str:
    """Validate encoding name against the explicit supported allowlist."""
    if not isinstance(encoding_name, str) or not encoding_name.strip():
        raise ValidationError(
            "Encoding name must be a non-empty string.",
            code="invalid_encoding",
            details={"supported_encodings": list(SUPPORTED_ENCODINGS.keys())},
        )
    normalized = encoding_name.strip()
    if normalized not in SUPPORTED_ENCODINGS:
        raise ValidationError(
            f"Unsupported encoding '{normalized}'. Choose one of: {', '.join(SUPPORTED_ENCODINGS.keys())}.",
            code="unsupported_encoding",
            details={"encoding": normalized, "supported_encodings": list(SUPPORTED_ENCODINGS.keys())},
        )
    return normalized


@lru_cache(maxsize=8)
def get_tiktoken_encoding(encoding_name: str) -> Any:
    """Load and cache a validated tiktoken encoding."""
    validated = validate_encoding_name(encoding_name)
    try:
        return tiktoken.get_encoding(validated)
    except Exception as exc:  # pragma: no cover - depends on offline cache / network failure
        raise EncodingUnavailableError(
            f"Unable to load tiktoken encoding '{validated}'. Ensure the BPE vocabulary is cached locally.",
            details={"encoding": validated, "error_type": type(exc).__name__},
        ) from exc


def validate_text_input(
    text: Any,
    *,
    max_chars: int = 500_000,
    max_bytes: int = 1_000_000,
    allow_empty: bool = True,
    field_name: str = "text",
) -> str:
    """Validate text type and bounded character/UTF-8 byte limits."""
    if not isinstance(text, str):
        raise ValidationError(f"'{field_name}' must be a string.", code="invalid_text_type")
    if not allow_empty and len(text) == 0:
        raise ValidationError(f"'{field_name}' must not be empty.", code="empty_input")
    if len(text) > max_chars:
        raise ValidationError(
            f"'{field_name}' length ({len(text)} chars) exceeds maximum allowed ({max_chars} chars).",
            code="input_too_large",
            details={"char_count": len(text), "max_chars": max_chars},
        )
    byte_len = len(text.encode("utf-8"))
    if byte_len > max_bytes:
        raise ValidationError(
            f"'{field_name}' UTF-8 size ({byte_len} bytes) exceeds maximum allowed ({max_bytes} bytes).",
            code="input_bytes_exceeded",
            details={"byte_count": byte_len, "max_bytes": max_bytes},
        )
    return text


def encode_text(text: str, encoding_name: str) -> list[int]:
    """Encode text using a validated tiktoken encoding."""
    enc = get_tiktoken_encoding(encoding_name)
    return enc.encode(text, disallowed_special=())


def decode_tokens(tokens: list[int], encoding_name: str) -> str:
    """Decode validated non-negative token IDs back to valid Unicode text."""
    enc = get_tiktoken_encoding(encoding_name)
    if not isinstance(tokens, (list, tuple)):
        raise ValidationError(
            "'tokens' must be a list or tuple of non-negative integers.",
            code="invalid_tokens",
            details={"received_type": type(tokens).__name__},
        )
    for idx, token_id in enumerate(tokens):
        if isinstance(token_id, bool) or not isinstance(token_id, int) or token_id < 0:
            raise ValidationError(
                f"Token ID at index {idx} must be a non-negative integer (got {token_id!r}).",
                code="invalid_token_id",
                details={"index": idx, "value_type": type(token_id).__name__},
            )
    try:
        return enc.decode(tokens)
    except (KeyError, OverflowError, ValueError) as exc:
        raise ValidationError(
            f"Unable to decode token ID sequence for encoding '{enc.name}': {exc}",
            code="invalid_token_id",
            details={"encoding": enc.name, "error_type": type(exc).__name__},
        ) from exc
