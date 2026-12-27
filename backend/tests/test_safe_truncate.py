"""Tests for Task 3: Token-boundary safe truncation and edge cases."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import ValidationError
from app.services.safe_truncate import run_safe_truncate
from app.services.tokenizer import encode_text


def test_safe_truncate_respects_budget_and_unicode(test_settings: Settings) -> None:
    text = "Hello world 🚀 नमस्ते दुनिया टोकनाइजेशन सुरक्षित रूप से काम करता है!"
    result = run_safe_truncate(text=text, max_tokens=10, encoding_name="o200k_base", settings=test_settings)
    assert result["within_budget"] is True
    assert result["unicode_valid"] is True
    assert result["output_token_count"] <= 10
    assert result["was_truncated"] is True
    assert len(encode_text(result["truncated_text"], "o200k_base")) <= 10
    # Valid UTF-8 round-trip
    result["truncated_text"].encode("utf-8", errors="strict")


def test_safe_truncate_zero_budget(test_settings: Settings) -> None:
    result = run_safe_truncate(text="Some text here", max_tokens=0, encoding_name="cl100k_base", settings=test_settings)
    assert result["truncated_text"] == ""
    assert result["output_token_count"] == 0
    assert result["was_truncated"] is True
    assert result["within_budget"] is True


def test_safe_truncate_empty_input(test_settings: Settings) -> None:
    result = run_safe_truncate(text="", max_tokens=12, encoding_name="p50k_base", settings=test_settings)
    assert result["truncated_text"] == ""
    assert result["original_token_count"] == 0
    assert result["output_token_count"] == 0
    assert result["was_truncated"] is False


def test_safe_truncate_rejects_negative_budget(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(text="hello", max_tokens=-1, encoding_name="o200k_base", settings=test_settings)
    assert exc_info.value.code == "negative_max_tokens"


def test_safe_truncate_rejects_invalid_encoding(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(text="hello", max_tokens=5, encoding_name="bad_enc", settings=test_settings)
    assert exc_info.value.code == "unsupported_encoding"
