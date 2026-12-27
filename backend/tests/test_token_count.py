"""Tests for Task 1: Token counts across three encodings and budget guardrails."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import BudgetExceededError, ValidationError
from app.core.tracing import TraceCollector
from app.services.token_count import run_token_count


@pytest.mark.parametrize("encoding_name", ["o200k_base", "cl100k_base", "p50k_base"])
def test_token_count_supports_three_encodings(encoding_name: str, test_settings: Settings) -> None:
    trace = TraceCollector()
    result = run_token_count(
        text="Tokenisation splits text into integer subword IDs.",
        encoding_name=encoding_name,
        include_all_encodings=False,
        settings=test_settings,
        trace=trace,
    )
    assert result["encoding"] == encoding_name
    assert result["token_count"] > 0
    assert result["is_local_estimate"] is True
    assert result["provider_comparison"]["executed"] is False
    assert result["provider_comparison"]["actual_usage"] is None
    assert trace.events[0].details["network_call_made"] is False


def test_token_count_empty_and_compare_all(test_settings: Settings) -> None:
    result = run_token_count(
        text="",
        encoding_name="o200k_base",
        include_all_encodings=True,
        settings=test_settings,
    )
    assert result["token_count"] == 0
    assert result["char_count"] == 0
    assert len(result["all_encodings_comparison"]) == 3


def test_token_count_rejects_invalid_encoding(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_token_count(text="hello", encoding_name="unknown_encoding", settings=test_settings)
    assert exc_info.value.code == "unsupported_encoding"
    assert exc_info.value.retryable is False


def test_token_count_blocks_pre_call_budget_exceeded(test_settings: Settings) -> None:
    with pytest.raises(BudgetExceededError) as exc_info:
        run_token_count(
            text="word " * 150,
            encoding_name="o200k_base",
            compare_with_provider=True,
            max_input_tokens_budget=20,
            settings=test_settings,
        )
    assert exc_info.value.code == "pre_call_budget_exceeded"
    assert exc_info.value.retryable is False
