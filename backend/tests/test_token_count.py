"""Tests for Task 1: Token counts across three encodings, scripts, edge cases, and budget guardrails."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import BudgetExceededError, ValidationError
from app.core.tracing import TraceCollector
from app.services.token_count import MAX_PREVIEW_TOKENS, run_token_count
from app.services.tokenizer import encode_text


@pytest.mark.parametrize("encoding_name", ["o200k_base", "cl100k_base", "p50k_base"])
def test_token_count_supports_three_encodings(encoding_name: str, test_settings: Settings) -> None:
    trace = TraceCollector()
    sample = "Tokenisation splits text into integer subword IDs."
    result = run_token_count(
        text=sample,
        encoding_name=encoding_name,
        include_all_encodings=False,
        settings=test_settings,
        trace=trace,
    )
    expected_ids = encode_text(sample, encoding_name)
    assert result["encoding"] == encoding_name
    assert result["token_count"] == len(expected_ids)
    assert result["token_ids_preview"] == expected_ids[:MAX_PREVIEW_TOKENS]
    assert result["is_local_estimate"] is True
    assert result["provider_comparison"]["executed"] is False
    assert result["provider_comparison"]["actual_usage"] is None
    assert trace.events[0].details["network_call_made"] is False


@pytest.mark.parametrize(
    "label,sample",
    [
        ("telugu", "టోకనైజేషన్ ఏ భాషలోని పాఠ్యాన్నైనా చిన్న సంఖ్యాत्मक భాగాలుగా విభజిస్తుంది."),
        ("hindi", "टोकनाइजेशन किसी भी भाषा के पाठ को छोटे संख्यात्मक टुकड़ों में विभाजित करता है।"),
        ("multilingual", "English + हिंदी + తెలుగు + 🚀"),
        ("whitespace_only", "   \t\n  "),
        ("single_char", "x"),
        ("repeated", "ab" * 200),
        ("html", "<section><p>Hello &amp; welcome</p></section>"),
        ("json", '{"key":"value","count":42}'),
        ("code", "for i in range(10):\n    print(i)\n"),
        ("special_token", "safe <|endoftext|> literal"),
    ],
)
def test_token_count_invariants_across_inputs(label: str, sample: str, test_settings: Settings) -> None:
    result = run_token_count(
        text=sample,
        encoding_name="o200k_base",
        include_all_encodings=True,
        settings=test_settings,
    )
    expected = encode_text(sample, "o200k_base")
    assert result["token_count"] == len(expected), label
    assert result["char_count"] == len(sample)
    assert result["byte_count"] == len(sample.encode("utf-8"))
    assert len(result["all_encodings_comparison"]) == 3
    if len(expected) > MAX_PREVIEW_TOKENS:
        assert result["token_ids_preview_truncated"] is True
        assert len(result["token_ids_preview"]) == MAX_PREVIEW_TOKENS
    else:
        assert result["token_ids_preview_truncated"] is False


def test_token_count_empty_and_compare_all(test_settings: Settings) -> None:
    result = run_token_count(
        text="",
        encoding_name="o200k_base",
        include_all_encodings=True,
        settings=test_settings,
    )
    assert result["token_count"] == 0
    assert result["char_count"] == 0
    assert result["word_count"] == 0
    assert result["chars_per_token"] is None
    assert result["tokens_per_char"] == 0.0
    assert len(result["all_encodings_comparison"]) == 3


def test_token_count_rejects_invalid_encoding(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_token_count(text="hello", encoding_name="unknown_encoding", settings=test_settings)
    assert exc_info.value.code == "unsupported_encoding"
    assert exc_info.value.retryable is False


@pytest.mark.parametrize("bad_budget", [0, -1, True, "10"])
def test_token_count_rejects_invalid_budget(bad_budget, test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_token_count(
            text="hello",
            max_input_tokens_budget=bad_budget,  # type: ignore[arg-type]
            settings=test_settings,
        )
    assert exc_info.value.code == "invalid_budget"


def test_token_count_rejects_budget_exceeding_system_cap(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_token_count(
            text="hello",
            max_input_tokens_budget=test_settings.max_token_budget + 1,
            settings=test_settings,
        )
    assert exc_info.value.code == "budget_cap_exceeded"


def test_token_count_rejects_blank_provider_model(test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        run_token_count(
            text="hello",
            compare_with_provider=True,
            provider_model="   ",
            max_input_tokens_budget=50,
            settings=test_settings,
        )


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
