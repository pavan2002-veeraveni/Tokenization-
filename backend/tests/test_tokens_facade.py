"""Tests verifying starter-compatible backend/tokens.py facade."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import tokens  # noqa: E402
from app.core.errors import ValidationError  # noqa: E402


def test_tokens_facade_starter_functions() -> None:
    sample = "Agents budget tokens before they spend them."
    n = tokens.count_tokens(sample)
    assert n > 0
    assert tokens.count_tokens(sample, enc=tokens.ENC) == n
    cost = tokens.estimate_cost("gpt-4o-mini", sample, 200)
    assert cost > 0
    short = tokens.truncate_to_budget(sample, 4, enc=tokens.ENC)
    assert tokens.count_tokens(short) <= 4
    chunked = tokens.chunk(sample * 15, size=64, overlap=16, enc=tokens.ENC)
    assert chunked["all_within_cap"] is True
    assert chunked["chunk_count"] >= 2


def test_tokens_facade_rejects_unknown_model() -> None:
    with pytest.raises(ValidationError):
        tokens.estimate_cost("unknown-model", "hello", 10)


def test_tokens_facade_script_entrypoint(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_path(str(BACKEND_ROOT / "tokens.py"), run_name="__main__")
    out = capsys.readouterr().out
    assert '"token_count": 8' in out
