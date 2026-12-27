"""Tests for Task 5: Divergence report across English, source code, and non-Latin script."""

from __future__ import annotations

import pytest

from app.core.errors import ValidationError
from app.services.divergence_report import (
    REPORT_SAMPLES,
    render_divergence_ascii,
    render_divergence_svg,
    run_divergence_report,
)


def test_divergence_report_measures_all_three_samples() -> None:
    result = run_divergence_report(encoding_name="cl100k_base", compare_all_encodings=True)
    assert result["encoding"] == "cl100k_base"
    assert len(result["measurements"]) == 3
    ids = {m["sample_id"] for m in result["measurements"]}
    assert ids == {"english", "source_code", "non_latin"}
    assert len(result["chart_series"]) == 3
    assert len(result["encoding_matrix"]) == 9  # 3 encodings x 3 samples
    assert "cl100k_base" in result["explanation"]
    svg = render_divergence_svg(result)
    assert "<svg" in svg and "</svg>" in svg
    assert "Hindi (Devanagari)" in svg
    ascii_chart = render_divergence_ascii(result)
    assert "Python Source Code" in ascii_chart
    # Verify exact disclosed sample text matches constants
    for m in result["measurements"]:
        assert m["sample_text"] == REPORT_SAMPLES[m["sample_id"]]["text"]
        assert m["char_count"] == len(m["sample_text"])
        assert m["token_count"] > 0


def test_divergence_report_rejects_invalid_encoding() -> None:
    with pytest.raises(ValidationError) as exc_info:
        run_divergence_report(encoding_name="not_a_real_encoding")
    assert exc_info.value.code == "unsupported_encoding"
