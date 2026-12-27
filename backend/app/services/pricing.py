"""Validated, versioned model pricing table loader."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from app.core.errors import ValidationError


def _validate_positive_or_zero_rate(value: Any, *, field_name: str, model_id: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(
            f"Pricing rate '{field_name}' for model '{model_id}' must be a numeric value.",
            code="invalid_pricing_table",
        )
    fval = float(value)
    if not math.isfinite(fval) or fval < 0:
        raise ValidationError(
            f"Pricing rate '{field_name}' for model '{model_id}' must be finite and non-negative.",
            code="invalid_pricing_table",
        )
    return fval


def load_pricing_table(path: str | Path) -> dict[str, Any]:
    """Load and strictly validate the configured JSON pricing table."""
    file_path = Path(path)
    if not file_path.exists():
        raise ValidationError(
            f"Pricing table file not found: {file_path.name}",
            code="pricing_table_missing",
        )
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"Pricing table JSON is malformed: {exc.msg}",
            code="invalid_pricing_table",
        ) from exc

    if not isinstance(raw, dict):
        raise ValidationError("Pricing table root must be a JSON object.", code="invalid_pricing_table")

    models = raw.get("models")
    if not isinstance(models, dict) or not models:
        raise ValidationError(
            "Pricing table must define a non-empty 'models' object.",
            code="invalid_pricing_table",
        )

    validated_models: dict[str, dict[str, Any]] = {}
    for model_id, entry in models.items():
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValidationError("Model ID in pricing table must be a non-empty string.", code="invalid_pricing_table")
        if not isinstance(entry, dict):
            raise ValidationError(f"Pricing entry for '{model_id}' must be an object.", code="invalid_pricing_table")
        validated_models[model_id] = {
            "model_id": model_id,
            "display_name": str(entry.get("display_name", model_id)),
            "input_usd_per_1m": _validate_positive_or_zero_rate(
                entry.get("input_usd_per_1m"), field_name="input_usd_per_1m", model_id=model_id
            ),
            "output_usd_per_1m": _validate_positive_or_zero_rate(
                entry.get("output_usd_per_1m"), field_name="output_usd_per_1m", model_id=model_id
            ),
            "default_encoding": str(entry.get("default_encoding", "o200k_base")),
            "price_type": str(entry.get("price_type", "configured")),
            "source": str(entry.get("source", "User-configured pricing table")),
            "as_of": str(entry.get("as_of", "unspecified")),
        }

    return {
        "schema_version": str(raw.get("schema_version", "1.0.0")),
        "table_version": str(raw.get("table_version", "custom")),
        "currency": str(raw.get("currency", "USD")),
        "unit": str(raw.get("unit", "per_1m_tokens")),
        "disclaimer": str(
            raw.get(
                "disclaimer",
                "Configured fixture rates for local cost estimation; verify current vendor billing before production use.",
            )
        ),
        "models": validated_models,
    }
