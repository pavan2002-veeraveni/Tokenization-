"""Tests for Task 2: Validated USD cost estimation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.errors import ValidationError
from app.services.cost_estimate import run_cost_estimate
from app.services.pricing import load_pricing_table


def test_cost_estimate_starter_fixture(test_settings: Settings) -> None:
    result = run_cost_estimate(
        model="gpt-4o-mini",
        input_tokens=1_000_000,
        output_tokens=500_000,
        settings=test_settings,
    )
    assert result["is_estimate"] is True
    assert result["currency"] == "USD"
    assert result["estimated_input_usd"] == pytest.approx(0.15)
    assert result["estimated_output_usd"] == pytest.approx(0.30)
    assert result["estimated_total_usd"] == pytest.approx(0.45)
    assert "Estimated USD" in result["label"]
    assert result["rates"]["price_type"] == "assessment_fixture"


def test_cost_estimate_zero_tokens_allowed(test_settings: Settings) -> None:
    result = run_cost_estimate(model="gpt-4o-mini", input_tokens=0, output_tokens=0, settings=test_settings)
    assert result["estimated_total_usd"] == 0.0


def test_cost_estimate_rejects_unknown_model(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_cost_estimate(model="nonexistent-model-xyz", input_tokens=100, output_tokens=50, settings=test_settings)
    assert exc_info.value.code == "unknown_model"


@pytest.mark.parametrize("bad_in,bad_out", [(-1, 10), (10, -5), (True, 10), (10, 1.5)])
def test_cost_estimate_rejects_invalid_values(bad_in, bad_out, test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        run_cost_estimate(
            model="gpt-4o-mini",
            input_tokens=bad_in,  # type: ignore[arg-type]
            output_tokens=bad_out,  # type: ignore[arg-type]
            settings=test_settings,
        )


def test_pricing_table_rejects_negative_rate(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad_pricing.json"
    bad_file.write_text(
        json.dumps({"models": {"m1": {"input_usd_per_1m": -0.1, "output_usd_per_1m": 0.5}}}),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError) as exc_info:
        load_pricing_table(bad_file)
    assert exc_info.value.code == "invalid_pricing_table"
