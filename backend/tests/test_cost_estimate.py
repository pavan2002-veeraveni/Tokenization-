"""Comprehensive tests for Task 2: Validated USD cost estimation and pricing table loader."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.errors import ValidationError
from app.services.cost_estimate import run_cost_estimate
from app.services.pricing import load_pricing_table


@pytest.mark.parametrize(
    "model,in_tok,out_tok,exp_in,exp_out,exp_total",
    [
        ("gpt-4o-mini", 1_000_000, 500_000, 0.15, 0.30, 0.45),
        ("gpt-4o", 1_000_000, 1_000_000, 2.50, 10.00, 12.50),
        ("gpt-3.5-turbo", 500_000, 500_000, 0.25, 0.75, 1.00),
    ],
)
def test_cost_estimate_all_configured_models(
    model: str, in_tok: int, out_tok: int, exp_in: float, exp_out: float, exp_total: float, test_settings: Settings
) -> None:
    result = run_cost_estimate(model=model, input_tokens=in_tok, output_tokens=out_tok, settings=test_settings)
    assert result["is_estimate"] is True
    assert result["currency"] == "USD"
    assert result["estimated_input_usd"] == pytest.approx(exp_in)
    assert result["estimated_output_usd"] == pytest.approx(exp_out)
    assert result["estimated_total_usd"] == pytest.approx(exp_total)
    assert "Estimated USD" in result["label"]


def test_cost_estimate_zero_tokens_allowed(test_settings: Settings) -> None:
    result = run_cost_estimate(model="gpt-4o-mini", input_tokens=0, output_tokens=0, settings=test_settings)
    assert result["estimated_total_usd"] == 0.0


def test_cost_estimate_rejects_blank_or_unknown_model(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_blank:
        run_cost_estimate(model="   ", input_tokens=10, output_tokens=10, settings=test_settings)
    assert exc_blank.value.code == "invalid_model"

    with pytest.raises(ValidationError) as exc_unknown:
        run_cost_estimate(model="nonexistent-model-xyz", input_tokens=100, output_tokens=50, settings=test_settings)
    assert exc_unknown.value.code == "unknown_model"


@pytest.mark.parametrize("bad_in,bad_out", [(-1, 10), (10, -5), (True, 10), (10, 1.5), ("10", 0)])
def test_cost_estimate_rejects_invalid_values(bad_in, bad_out, test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        run_cost_estimate(
            model="gpt-4o-mini",
            input_tokens=bad_in,  # type: ignore[arg-type]
            output_tokens=bad_out,  # type: ignore[arg-type]
            settings=test_settings,
        )


def test_cost_estimate_rejects_over_cap_tokens(test_settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_cost_estimate(
            model="gpt-4o-mini",
            input_tokens=test_settings.max_cost_tokens + 1,
            output_tokens=0,
            settings=test_settings,
        )
    assert exc_info.value.code == "token_count_cap_exceeded"


def test_pricing_table_missing_and_malformed(tmp_path: Path) -> None:
    with pytest.raises(ValidationError) as exc_missing:
        load_pricing_table(tmp_path / "does_not_exist.json")
    assert exc_missing.value.code == "pricing_table_missing"

    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValidationError) as exc_malformed:
        load_pricing_table(malformed)
    assert exc_malformed.value.code == "invalid_pricing_table"


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"models": {}},
        {"models": {"   ": {"input_usd_per_1m": 0.1, "output_usd_per_1m": 0.2}}},
        {"models": {"m1": "not-an-object"}},
        {"models": {"m1": {"input_usd_per_1m": -0.1, "output_usd_per_1m": 0.5}}},
        {"models": {"m1": {"input_usd_per_1m": True, "output_usd_per_1m": 0.5}}},
        {"models": {"m1": {"input_usd_per_1m": "0.1", "output_usd_per_1m": 0.5}}},
    ],
)
def test_pricing_table_rejects_invalid_schemas_and_rates(payload, tmp_path: Path) -> None:
    bad_file = tmp_path / "bad_pricing.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValidationError) as exc_info:
        load_pricing_table(bad_file)
    assert exc_info.value.code == "invalid_pricing_table"


def test_pricing_table_rejects_non_finite_rate(tmp_path: Path) -> None:
    bad_file = tmp_path / "inf_pricing.json"
    bad_file.write_text('{"models":{"m1":{"input_usd_per_1m":1e999,"output_usd_per_1m":0.1}}}', encoding="utf-8")
    with pytest.raises(ValidationError) as exc_info:
        load_pricing_table(bad_file)
    assert exc_info.value.code == "invalid_pricing_table"
