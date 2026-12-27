"""Utilities to sanitize traces, errors, logs, and persisted metadata."""

from __future__ import annotations

import hashlib
import re
from typing import Any

REDACTED = "[REDACTED]"

SENSITIVE_KEY_SUBSTRINGS = (
    "api_key",
    "apikey",
    "authorization",
    "auth_header",
    "bearer",
    "cookie",
    "credential",
    "password",
    "secret",
    "set-cookie",
    "x-api-key",
    "access_token",
    "refresh_token",
    "private_key",
)

SECRET_VALUE_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{8,}\b", re.IGNORECASE),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)(api[_-]?key|password|secret|authorization)\s*[:=]\s*['\"]?[^\s,'\";]{6,}"),
)


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower().replace("-", "_")
    if lowered in ("token_count", "input_tokens", "output_tokens", "prompt_tokens", "completion_tokens", "total_tokens", "max_tokens", "tokens"):
        return False
    return any(sub.replace("-", "_") in lowered for sub in SENSITIVE_KEY_SUBSTRINGS)


def sanitize_text(value: str, *, max_length: int = 500) -> str:
    """Scrub secret-like substrings and bound message length."""
    cleaned = value
    for pattern in SECRET_VALUE_PATTERNS:
        cleaned = pattern.sub(REDACTED, cleaned)
    if len(cleaned) > max_length:
        return f"{cleaned[:max_length]}...[truncated {len(cleaned) - max_length} chars]"
    return cleaned


def sanitize_value(value: Any, *, max_str_length: int = 500, depth: int = 0) -> Any:
    """Recursively sanitize dictionaries, lists, and strings for safe persistence."""
    if depth > 6:
        return "[max_depth_reached]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return sanitize_text(value, max_length=max_str_length)
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if is_sensitive_key(key_str):
                result[key_str] = REDACTED
            else:
                result[key_str] = sanitize_value(v, max_str_length=max_str_length, depth=depth + 1)
        return result
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, max_str_length=max_str_length, depth=depth + 1) for item in list(value)[:100]]
    return sanitize_text(str(value), max_length=max_str_length)


def summarize_text_safely(text: str, *, label: str = "input_text") -> dict[str, Any]:
    """Return non-PII, non-raw structural metadata describing text."""
    encoded = text.encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()[:16]
    return {
        "label": label,
        "char_count": len(text),
        "byte_count": len(encoded),
        "word_count": len(text.split()) if text.strip() else 0,
        "sha256_prefix": digest,
        "raw_text_persisted": False,
    }
