"""Comprehensive tests for Task 3: Token-boundary safe truncation and edge cases."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import ValidationError
from app.services.safe_truncate import _is_valid_unicode, run_safe_truncate
from app.services.tokenizer import encode_text


def test_safe_truncate_respects_budget_and_unicode(test_settings: Settings) -> None:
    text = "Hello world 🚀 नमस्ते दुनिया टोकनाइजेशन सुरक्षित रूप से काम करता है!"
    result = run_safe_truncate(text=text, max_tokens=10, encoding_name="o200k_base", settings=test_settings)
    assert result["within_budget"] is True
    assert result["unicode_valid"] is True
    assert result["output_token_count"] <= 10
    assert result["was_truncated"] is True
    assert len(encode_text(result["truncated_text"], "o200k_base")) <= 10
    result["truncated_text"].encode("utf-8", errors="strict")


def test_safe_truncate_below_equal_and_plus_one_budget(test_settings: Settings) -> None:
    text = "Agents budget tokens carefully before sending prompts to any language model."
    exact = len(encode_text(text, "o200k_base"))

    # Below budget (max_tokens > exact) — preserved verbatim
    below = run_safe_truncate(text=text, max_tokens=exact + 5, encoding_name="o200k_base", settings=test_settings)
    assert below["truncated_text"] == text
    assert below["was_truncated"] is False
    assert below["output_token_count"] == exact

    # Equal to budget — preserved verbatim
    eq = run_safe_truncate(text=text, max_tokens=exact, encoding_name="o200k_base", settings=test_settings)
    assert eq["truncated_text"] == text
    assert eq["was_truncated"] is False
    assert eq["output_token_count"] == exact

    # Exceeds budget by exactly 1 token
    one_over = run_safe_truncate(text=text, max_tokens=exact - 1, encoding_name="o200k_base", settings=test_settings)
    assert one_over["was_truncated"] is True
    assert one_over["within_budget"] is True
    assert one_over["output_token_count"] <= exact - 1
    assert one_over["unicode_valid"] is True


@pytest.mark.parametrize(
    "sample",
    [
        "టోకనైజేషన్ ఏ భాషలోని పాఠ్యాన్నైనా చిన్న సంఖ్యాत्मक భాగాలుగా విభజిస్తుంది.",  # Telugu
        "टोकनाइजेशन किसी भी भाषा के पाठ को छोटे संख्यात्मक टुकड़ों में विभाजित करता है।",  # Hindi
        "🚀🔥💡🎉🌟" * 10,  # Emoji sequence
        "<div><span>HTML content &amp; tags</span></div>\n\t\"json\": [1, 2, 3]",
        "def add(a: int, b: int) -> int:\n    return a + b\n" * 10,
        "word " * 500,  # Large input
    ],
)
@pytest.mark.parametrize("encoding_name", ["o200k_base", "cl100k_base", "p50k_base"])
def test_safe_truncate_multilingual_and_large_inputs(
    sample: str, encoding_name: str, test_settings: Settings
) -> None:
    res = run_safe_truncate(text=sample, max_tokens=15, encoding_name=encoding_name, settings=test_settings)
    assert res["within_budget"] is True
    assert res["unicode_valid"] is True
    assert res["output_token_count"] <= 15
    assert len(encode_text(res["truncated_text"], encoding_name)) == res["output_token_count"]


def test_safe_truncate_roundtrip_adjustment_loop(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise the rare BPE boundary upward-merge adjustment safeguard."""
    import app.services.safe_truncate as st_mod

    orig_encode = st_mod.encode_text
    calls = {"count": 0}

    def tricky_encode(text: str, encoding_name: str) -> list[int]:
        tokens = orig_encode(text, encoding_name)
        calls["count"] += 1
        # First call encodes original text; second call simulates BPE merge inflating count by +1.
        if calls["count"] == 2:
            return tokens + [0]
        return tokens

    monkeypatch.setattr(st_mod, "encode_text", tricky_encode)
    res = run_safe_truncate(
        text="One two three four five six seven eight nine ten",
        max_tokens=5,
        encoding_name="o200k_base",
        settings=test_settings,
    )
    assert res["roundtrip_adjustment_steps"] >= 1
    assert res["within_budget"] is True
    assert res["output_token_count"] <= 5


def test_is_valid_unicode_rejects_unpaired_surrogate() -> None:
    assert _is_valid_unicode("valid 🚀") is True
    assert _is_valid_unicode("\ud800") is False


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


@pytest.mark.parametrize("bad_max", [True, 1.5, "10"])
def test_safe_truncate_rejects_non_int_budget(bad_max, test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(text="hello", max_tokens=bad_max, encoding_name="o200k_base", settings=test_settings)  # type: ignore[arg-type]
    assert exc_info.value.code == "invalid_max_tokens"


def test_safe_truncate_rejects_negative_budget(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(text="hello", max_tokens=-1, encoding_name="o200k_base", settings=test_settings)
    assert exc_info.value.code == "negative_max_tokens"


def test_safe_truncate_rejects_over_cap_budget(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(
            text="hello",
            max_tokens=test_settings.max_token_budget + 1,
            encoding_name="o200k_base",
            settings=test_settings,
        )
    assert exc_info.value.code == "max_tokens_cap_exceeded"


def test_safe_truncate_rejects_invalid_encoding(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_safe_truncate(text="hello", max_tokens=5, encoding_name="bad_enc", settings=test_settings)
    assert exc_info.value.code == "unsupported_encoding"
