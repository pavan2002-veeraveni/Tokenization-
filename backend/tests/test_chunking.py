"""Tests for Task 4: Overlapping token-bounded chunking on 50,000-word fixture."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.errors import BudgetExceededError, ValidationError
from app.services.chunking import generate_50k_fixture, run_chunk_text


def test_50k_fixture_word_count_is_exact_and_deterministic() -> None:
    fixture_a = generate_50k_fixture(50_000)
    fixture_b = generate_50k_fixture(50_000)
    assert len(fixture_a.split()) == 50_000
    assert fixture_a == fixture_b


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


@pytest.mark.parametrize("chunk_size,overlap", [(0, 0), (-10, 0), (100, -1), (100, 100), (100, 150)])
def test_chunk_rejects_invalid_size_or_overlap(chunk_size: int, overlap: int, test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        run_chunk_text(
            text="sample text",
            use_fixture_50k=False,
            chunk_size=chunk_size,
            overlap=overlap,
            settings=test_settings,
        )


def test_chunk_enforces_max_chunks_guardrail() -> None:
    tight = Settings(max_chunks=5)
    with pytest.raises(BudgetExceededError) as exc_info:
        run_chunk_text(
            use_fixture_50k=True,
            chunk_size=128,
            overlap=16,
            settings=tight,
        )
    assert exc_info.value.code == "max_chunks_exceeded"
