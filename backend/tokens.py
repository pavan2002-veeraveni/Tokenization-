"""Reference-compatible facade matching the Topic 1 starter (`tokens.py`) API.

Delegates directly to the authoritative modules in `app.services.*` so there is
no duplicate implementation. Run directly from `backend/`:

    python tokens.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Allow running `python tokens.py` directly from backend/ without installing as a package.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from app.core.config import get_settings  # noqa: E402
from app.services.chunking import run_chunk_text  # noqa: E402
from app.services.cost_estimate import run_cost_estimate  # noqa: E402
from app.services.pricing import load_pricing_table  # noqa: E402
from app.services.safe_truncate import run_safe_truncate  # noqa: E402
from app.services.token_count import run_token_count  # noqa: E402
from app.services.tokenizer import DEFAULT_ENCODING, get_tiktoken_encoding  # noqa: E402

ENC = get_tiktoken_encoding(DEFAULT_ENCODING)
_PRICING_TABLE = load_pricing_table(get_settings().pricing_table_path)
PRICES: dict[str, tuple[float, float]] = {
    model_id: (entry["input_usd_per_1m"] / 1_000_000, entry["output_usd_per_1m"] / 1_000_000)
    for model_id, entry in _PRICING_TABLE["models"].items()
}


def count_tokens(text: str, enc: Any = None, encoding_name: str = DEFAULT_ENCODING) -> int:
    """Count tokens locally using tiktoken (supports named encoding or Encoding object)."""
    resolved = enc.name if enc is not None and hasattr(enc, "name") else encoding_name
    return int(run_token_count(text=text, encoding_name=resolved)["token_count"])


def estimate_cost(
    model: str,
    prompt: str,
    expected_output_tokens: int,
    *,
    encoding_name: str = DEFAULT_ENCODING,
) -> float:
    """Estimate USD cost from a prompt string and expected output tokens."""
    prompt_tokens = count_tokens(prompt, encoding_name=encoding_name)
    result = run_cost_estimate(
        model=model,
        input_tokens=prompt_tokens,
        output_tokens=expected_output_tokens,
        pricing_table=_PRICING_TABLE,
    )
    return float(result["estimated_total_usd"])


def truncate_to_budget(
    text: str,
    budget: int,
    enc: Any = None,
    encoding_name: str = DEFAULT_ENCODING,
) -> str:
    """Truncate text strictly on token boundaries so re-encoded tokens <= budget."""
    resolved = enc.name if enc is not None and hasattr(enc, "name") else encoding_name
    return str(run_safe_truncate(text=text, max_tokens=budget, encoding_name=resolved)["truncated_text"])


def chunk(
    text: str,
    size: int = 800,
    overlap: int = 80,
    enc: Any = None,
    encoding_name: str = DEFAULT_ENCODING,
) -> dict[str, Any]:
    """Split text into overlapping token-bounded chunks and return verified stats."""
    resolved = enc.name if enc is not None and hasattr(enc, "name") else encoding_name
    return run_chunk_text(
        text=text,
        use_fixture_50k=False,
        encoding_name=resolved,
        chunk_size=size,
        overlap=overlap,
        include_chunk_previews=True,
    )


if __name__ == "__main__":
    sample = "Agents budget tokens before they spend them."
    output = {
        "sample": sample,
        "encoding": DEFAULT_ENCODING,
        "token_count": count_tokens(sample),
        "estimated_cost_usd_gpt_4o_mini_200_out": estimate_cost("gpt-4o-mini", sample, 200),
        "truncated_to_5_tokens": truncate_to_budget(sample, 5),
        "chunk_summary": {
            k: v
            for k, v in chunk(sample * 20, size=64, overlap=16).items()
            if k != "chunks"
        },
        "note": "Prices are assessment fixture values, not live vendor quotes.",
    }
    print(json.dumps(output, indent=2))
