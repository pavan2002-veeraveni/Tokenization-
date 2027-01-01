"""Comprehensive tests for Task 4: Overlapping token-bounded chunking."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import BudgetExceededError, ValidationError
from app.services.chunking import generate_50k_fixture, run_chunk_text
from app.services.tokenizer import encode_text


def test_50k_fixture_word_count_is_exact_and_deterministic() -> None:
    fixture_a = generate_50k_fixture(50_000)
    fixture_b = generate_50k_fixture(50_000)
    assert len(fixture_a.split()) == 50_000
    assert fixture_a == fixture_b


def test_generate_fixture_rejects_non_positive_word_count() -> None:
    with pytest.raises(ValidationError) as exc_info:
        generate_50k_fixture(0)
    assert exc_info.value.code == "invalid_fixture_size"


def test_chunk_50k_fixture_all_chunks_within_cap(test_settings: Settings) -> None:
    result = run_chunk_text(
        use_fixture_50k=True,
        encoding_name="o200k_base",
        chunk_size=512,
        overlap=64,
        settings=test_settings,
    )
    assert result["total_words"] == 50_000
    assert result["all_within_cap"] is True
    assert result["max_chunk_tokens"] <= 512
    assert result["chunk_count"] > 100
    assert result["step_size"] == 448
    assert result["raw_text_persisted"] is False
    assert all(c["token_count"] <= 512 for c in result["chunks"])


def test_chunk_custom_empty_and_exact_boundary_and_previews(test_settings: Settings) -> None:
    empty_res = run_chunk_text(
        text="",
        use_fixture_50k=False,
        chunk_size=32,
        overlap=4,
        settings=test_settings,
    )
    assert empty_res["chunk_count"] == 0
    assert empty_res["chunks"] == []
    assert empty_res["all_within_cap"] is True

    sample = "Token boundary continuity across overlapping chunks in Telugu తెలుగు and Hindi हिंदी. " * 6
    toks = encode_text(sample, "o200k_base")
    exact_res = run_chunk_text(
        text=sample,
        use_fixture_50k=False,
        chunk_size=len(toks),
        overlap=0,
        include_chunk_previews=True,
        settings=test_settings,
    )
    assert exact_res["chunk_count"] == 1
    assert exact_res["chunks"][0]["token_count"] == len(toks)
    assert "preview" in exact_res["chunks"][0]

    # Overlap continuity: next chunk starts at previous start + (chunk_size - overlap)
    ov_res = run_chunk_text(
        text=sample,
        use_fixture_50k=False,
        chunk_size=32,
        overlap=8,
        include_chunk_previews=True,
        settings=test_settings,
    )
    assert ov_res["chunk_count"] >= 2
    assert ov_res["chunks"][1]["start_token"] == ov_res["chunks"][0]["start_token"] + 24
    assert ov_res["all_within_cap"] is True


def test_chunk_roundtrip_trim_safeguard(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise chunk round-trip safeguard when decoded text re-encodes above chunk_size."""
    import app.services.chunking as chunk_mod

    orig_encode = chunk_mod.encode_text
    calls = {"count": 0}

    def tricky_encode(text: str, encoding_name: str) -> list[int]:
        toks = orig_encode(text, encoding_name)
        calls["count"] += 1
        # Trigger a single +1 inflation on the first chunk's re-encode check.
        if calls["count"] == 2:
            return toks + [0]
        return toks

    monkeypatch.setattr(chunk_mod, "encode_text", tricky_encode)
    res = run_chunk_text(
        text="alpha beta gamma delta epsilon " * 12,
        use_fixture_50k=False,
        chunk_size=16,
        overlap=4,
        settings=test_settings,
    )
    assert res["roundtrip_trims"] >= 1
    assert res["all_within_cap"] is True


def test_chunk_missing_text_when_fixture_disabled(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_chunk_text(text=None, use_fixture_50k=False, chunk_size=32, overlap=4, settings=test_settings)
    assert exc_info.value.code == "missing_text"


@pytest.mark.parametrize("chunk_size,overlap", [(0, 0), (-10, 0), (100, -1), (100, 100), (100, 150), (True, 0), (16, True)])
def test_chunk_rejects_invalid_size_or_overlap(chunk_size, overlap, test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        run_chunk_text(
            text="sample text",
            use_fixture_50k=False,
            chunk_size=chunk_size,  # type: ignore[arg-type]
            overlap=overlap,  # type: ignore[arg-type]
            settings=test_settings,
        )


def test_chunk_rejects_size_above_system_cap(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_chunk_text(
            text="sample text",
            use_fixture_50k=False,
            chunk_size=test_settings.max_chunk_size + 1,
            overlap=0,
            settings=test_settings,
        )
    assert exc_info.value.code == "chunk_size_cap_exceeded"


def test_chunk_enforces_max_chunks_and_loop_limit_guardrails() -> None:
    tight = Settings(max_chunks=5)
    with pytest.raises(BudgetExceededError) as exc_info:
        run_chunk_text(
            use_fixture_50k=True,
            chunk_size=128,
            overlap=16,
            settings=tight,
        )
    assert exc_info.value.code == "max_chunks_exceeded"

    loop_tight = Settings(max_chunks=2000, max_loop_iterations=10)
    with pytest.raises(BudgetExceededError) as exc_loop:
        run_chunk_text(
            use_fixture_50k=True,
            chunk_size=512,
            overlap=64,
            settings=loop_tight,
        )
    assert exc_loop.value.code == "chunk_loop_limit_exceeded"
