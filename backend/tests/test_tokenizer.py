"""Comprehensive unit, correctness, Unicode, and negative tests for app.services.tokenizer."""

from __future__ import annotations

import pytest
import tiktoken

from app.core.errors import ValidationError
from app.services.tokenizer import (
    SUPPORTED_ENCODINGS,
    decode_tokens,
    encode_text,
    list_supported_encodings,
    validate_encoding_name,
    validate_text_input,
)

MULTILINGUAL_SAMPLES = [
    ("english", "Agents budget tokens before they spend them."),
    ("telugu", "టోకనైజేషన్ ఏ భాషలోని పాఠ్యాన్నైనా చిన్న సంఖ్యాत्मक భాగాలుగా విభజిస్తుంది."),
    ("hindi", "टोकनाइजेशन किसी भी भाषा के पाठ को छोटे संख्यात्मक टुकड़ों में विभाजित करता है।"),
    ("multilingual", "Hello नमस्ते తెలుగు 🚀 résumé naïve café"),
    ("whitespace_only", "   \t\n  \r\n "),
    ("single_char", "A"),
    ("repeated_chars", "a" * 500),
    ("newlines_tabs", "line1\nline2\r\n\tindented\t\tend"),
    ("special_chars", "!@#$%^&*()_+-=[]{}|;':\",./<>?~`"),
    ("html", "<div class=\"card\"><h1>Title &amp; Body</h1><p>100% safe</p></div>"),
    ("json", '{"model": "gpt-4o-mini", "tokens": [1, 2, 3], "ok": true, "nested": {"k": "v"}}'),
    ("python_code", "def f(x: int) -> int:\n    return x * 2  # double\n"),
    ("special_token_literal", "Before <|endoftext|> after <|fim_prefix|>"),
]


def test_list_supported_encodings_returns_defensive_copies() -> None:
    items = list_supported_encodings()
    assert [i["name"] for i in items] == ["o200k_base", "cl100k_base", "p50k_base"]
    items[0]["name"] = "mutated"
    assert list_supported_encodings()[0]["name"] == "o200k_base"


@pytest.mark.parametrize("raw_encoding", ["o200k_base", " cl100k_base ", "p50k_base"])
def test_validate_encoding_name_accepts_supported(raw_encoding: str) -> None:
    assert validate_encoding_name(raw_encoding) in SUPPORTED_ENCODINGS


@pytest.mark.parametrize("bad_encoding", ["", "   ", None, 123, "gpt2_fake", "o999k_base"])
def test_validate_encoding_name_rejects_invalid(bad_encoding) -> None:
    with pytest.raises(ValidationError) as exc_info:
        validate_encoding_name(bad_encoding)  # type: ignore[arg-type]
    assert exc_info.value.code in ("invalid_encoding", "unsupported_encoding")


def test_validate_text_input_edge_and_error_cases() -> None:
    assert validate_text_input("", allow_empty=True) == ""
    with pytest.raises(ValidationError) as exc_type:
        validate_text_input(12345)  # type: ignore[arg-type]
    assert exc_type.value.code == "invalid_text_type"

    with pytest.raises(ValidationError) as exc_none:
        validate_text_input(None)  # type: ignore[arg-type]
    assert exc_none.value.code == "invalid_text_type"

    with pytest.raises(ValidationError) as exc_empty:
        validate_text_input("", allow_empty=False)
    assert exc_empty.value.code == "empty_input"

    with pytest.raises(ValidationError) as exc_chars:
        validate_text_input("abcdef", max_chars=5)
    assert exc_chars.value.code == "input_too_large"

    # Multi-byte UTF-8: 4 Devanagari/emoji chars <= 10 chars, > 10 bytes
    with pytest.raises(ValidationError) as exc_bytes:
        validate_text_input("🚀" * 4, max_chars=10, max_bytes=12)
    assert exc_bytes.value.code == "input_bytes_exceeded"


@pytest.mark.parametrize("encoding_name", ["o200k_base", "cl100k_base", "p50k_base"])
@pytest.mark.parametrize("_label,sample", MULTILINGUAL_SAMPLES)
def test_encode_decode_roundtrip_and_reference_match(encoding_name: str, _label: str, sample: str) -> None:
    encoded = encode_text(sample, encoding_name)
    ref = tiktoken.get_encoding(encoding_name).encode(sample, disallowed_special=())
    assert encoded == ref
    # Determinism
    assert encode_text(sample, encoding_name) == encoded
    # Exact round-trip decode invariant
    assert decode_tokens(encoded, encoding_name) == sample


def test_different_encodings_use_distinct_vocabularies() -> None:
    hindi = "टोकनाइजेशन किसी भी भाषा के पाठ को छोटे संख्यात्मक टुकड़ों में विभाजित करता है।"
    o200k = encode_text(hindi, "o200k_base")
    cl100k = encode_text(hindi, "cl100k_base")
    p50k = encode_text(hindi, "p50k_base")
    assert len(o200k) < len(cl100k) < len(p50k)


def test_decode_tokens_empty_list() -> None:
    assert decode_tokens([], "o200k_base") == ""


@pytest.mark.parametrize(
    "bad_tokens",
    [
        [-1],
        [999_999_999],
        ["bad"],
        [True],
        [1.5],
        "not_a_list",
        None,
    ],
)
def test_decode_tokens_rejects_invalid_token_ids(bad_tokens) -> None:
    """Regression test for Defect #1: invalid token IDs must raise ValidationError, not raw exceptions."""
    with pytest.raises(ValidationError) as exc_info:
        decode_tokens(bad_tokens, "o200k_base")  # type: ignore[arg-type]
    assert exc_info.value.code in ("invalid_tokens", "invalid_token_id")
