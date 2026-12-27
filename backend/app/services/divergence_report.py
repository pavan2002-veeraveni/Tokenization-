"""Task 5: Reproducible English, source code, and non-Latin divergence report."""

from __future__ import annotations

import time
from typing import Any

from app.core.tracing import TraceCollector
from app.services.tokenizer import (
    DEFAULT_ENCODING,
    SUPPORTED_ENCODINGS,
    encode_text,
    validate_encoding_name,
)

# Fully disclosed, reproducible benchmark samples measured by Task 5.
REPORT_SAMPLES: dict[str, dict[str, str]] = {
    "english": {
        "label": "English Prose",
        "script": "Latin",
        "description": "Representative technical English paragraph with standard spacing and punctuation.",
        "text": (
            "Large language models do not read characters or words directly; they process integer tokens "
            "produced by a subword tokenizer. Common English words typically merge into single tokens, "
            "making prose efficient for both context budgets and latency."
        ),
    },
    "source_code": {
        "label": "Python Source Code",
        "script": "Latin + Symbols",
        "description": "Representative typed Python function with indentation, operators, and snake_case identifiers.",
        "text": (
            "from dataclasses import dataclass\n\n"
            "@dataclass(frozen=True)\n"
            "class BudgetCheck:\n"
            "    token_count: int\n"
            "    max_tokens: int\n\n"
            "def within_budget(check: BudgetCheck) -> bool:\n"
            "    if check.max_tokens < 0:\n"
            "        raise ValueError('max_tokens must be >= 0')\n"
            "    return check.token_count <= check.max_tokens\n"
        ),
    },
    "non_latin": {
        "label": "Hindi (Devanagari)",
        "script": "Devanagari",
        "description": "Representative non-Latin Hindi prose illustrating multi-byte UTF-8 and subword fragmentation.",
        "text": (
            "टोकनाइजेशन किसी भी भाषा के पाठ को छोटे संख्यात्मक टुकड़ों में विभाजित करता है। "
            "अंग्रेजी की तुलना में देवनागरी जैसी गैर-लैटिन लिपियों में अक्सर प्रत्येक अक्षर के लिए "
            "अधिक टोकन लगते हैं, जिससे लागत और संदर्भ सीमा दोनों प्रभावित होती हैं।"
        ),
    },
}


def _measure_sample(sample_id: str, meta: dict[str, str], encoding_name: str) -> dict[str, Any]:
    text = meta["text"]
    tokens = encode_text(text, encoding_name)
    char_count = len(text)
    byte_count = len(text.encode("utf-8"))
    word_count = len(text.split())
    token_count = len(tokens)
    return {
        "sample_id": sample_id,
        "label": meta["label"],
        "script": meta["script"],
        "description": meta["description"],
        "encoding": encoding_name,
        "char_count": char_count,
        "byte_count": byte_count,
        "word_count": word_count,
        "token_count": token_count,
        "chars_per_token": round(char_count / token_count, 3) if token_count else 0.0,
        "tokens_per_char": round(token_count / char_count, 4) if char_count else 0.0,
        "bytes_per_token": round(byte_count / token_count, 3) if token_count else 0.0,
        "tokens_per_word": round(token_count / word_count, 3) if word_count else 0.0,
        "sample_text": text,
    }


def _build_explanation(measurements: list[dict[str, Any]], encoding_name: str) -> str:
    by_id = {m["sample_id"]: m for m in measurements}
    eng = by_id["english"]
    code = by_id["source_code"]
    non_latin = by_id["non_latin"]

    ratio_non_latin_vs_eng = (
        round(non_latin["tokens_per_char"] / eng["tokens_per_char"], 2)
        if eng["tokens_per_char"]
        else 0.0
    )
    ratio_code_vs_eng = (
        round(code["tokens_per_char"] / eng["tokens_per_char"], 2)
        if eng["tokens_per_char"]
        else 0.0
    )
    return (
        f"Under {encoding_name}, English prose averages {eng['chars_per_token']} characters/token "
        f"({eng['token_count']} tokens for {eng['char_count']} chars), while Python source code averages "
        f"{code['chars_per_token']} characters/token ({code['token_count']} tokens for {code['char_count']} chars, "
        f"{ratio_code_vs_eng}x the tokens/char of English) due to indentation, punctuation, and snake_case identifiers. "
        f"The Hindi (Devanagari) sample averages {non_latin['chars_per_token']} characters/token "
        f"({non_latin['token_count']} tokens for {non_latin['char_count']} chars and {non_latin['byte_count']} UTF-8 bytes — "
        f"{ratio_non_latin_vs_eng}x the tokens/char of English). This divergence shows why character-based heuristics "
        "systematically misestimate context budgets and costs for code and non-Latin scripts."
    )


def run_divergence_report(
    *,
    encoding_name: str = DEFAULT_ENCODING,
    compare_all_encodings: bool = True,
    trace: TraceCollector | None = None,
) -> dict[str, Any]:
    """Produce reproducible char-vs-token divergence measurements, chart data, and explanation."""
    collector = trace or TraceCollector()
    start = time.perf_counter()

    validated_encoding = validate_encoding_name(encoding_name)
    measurements = [
        _measure_sample(sample_id, meta, validated_encoding)
        for sample_id, meta in REPORT_SAMPLES.items()
    ]
    explanation = _build_explanation(measurements, validated_encoding)

    encoding_matrix: list[dict[str, Any]] = []
    if compare_all_encodings:
        for enc_name in SUPPORTED_ENCODINGS:
            for sample_id, meta in REPORT_SAMPLES.items():
                m = _measure_sample(sample_id, meta, enc_name)
                encoding_matrix.append(
                    {
                        "encoding": enc_name,
                        "sample_id": sample_id,
                        "label": meta["label"],
                        "char_count": m["char_count"],
                        "byte_count": m["byte_count"],
                        "token_count": m["token_count"],
                        "chars_per_token": m["chars_per_token"],
                        "tokens_per_char": m["tokens_per_char"],
                    }
                )

    chart_series = [
        {
            "sample_id": m["sample_id"],
            "label": m["label"],
            "characters": m["char_count"],
            "utf8_bytes": m["byte_count"],
            "tokens": m["token_count"],
            "chars_per_token": m["chars_per_token"],
            "tokens_per_char": m["tokens_per_char"],
        }
        for m in measurements
    ]

    duration_ms = (time.perf_counter() - start) * 1000.0
    collector.add(
        event_type="divergence_report_generated",
        component="services.divergence_report",
        duration_ms=duration_ms,
        details={
            "encoding": validated_encoding,
            "samples_measured": list(REPORT_SAMPLES.keys()),
            "encodings_in_matrix": list(SUPPORTED_ENCODINGS.keys()) if compare_all_encodings else [validated_encoding],
            "network_call_made": False,
        },
    )

    return {
        "task_type": "divergence_report",
        "encoding": validated_encoding,
        "measurements": measurements,
        "chart_series": chart_series,
        "encoding_matrix": encoding_matrix,
        "explanation": explanation,
        "sample_disclosure": (
            "All three sample texts (English prose, Python source code, Hindi Devanagari) are fixed, "
            "versioned constants in backend/app/services/divergence_report.py and returned verbatim "
            "in the `measurements[].sample_text` field."
        ),
        "duration_ms": round(duration_ms, 3),
    }
