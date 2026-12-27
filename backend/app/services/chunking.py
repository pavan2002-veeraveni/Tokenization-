"""Task 4: Configurable overlapping token-bounded chunking with a 50,000-word fixture."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.errors import BudgetExceededError, ValidationError
from app.core.tracing import TraceCollector
from app.services.tokenizer import (
    DEFAULT_ENCODING,
    decode_tokens,
    encode_text,
    validate_encoding_name,
    validate_text_input,
)

# Deterministic vocabulary segments used to synthesize a realistic 50,000-word fixture
_FIXTURE_SENTENCES = (
    "Tokenisation converts raw Unicode text into integer sequences mapped to a fixed BPE vocabulary.",
    "Bounded token windows protect inference budgets and prevent unexpected context window overflows.",
    "Overlapping chunks retain semantic continuity across section boundaries during retrieval indexing.",
    "Developers should measure characters bytes and tokens separately across scripts and source code.",
    "Structured trace events record duration retries timeouts and budget decisions without exposing secrets.",
    "Deterministic tests verify encoding invariants chunk ceilings and safe truncation edge cases offline.",
    "Cost estimation multiplies validated token counts against explicit versioned fixture pricing tables.",
    "Graceful degradation ensures core local workflows remain reliable even when external APIs fail.",
    "PostgreSQL stores sanitized run metadata while keeping raw documents out of persistent history.",
    "Clear separation between HTTP routes domain algorithms and storage simplifies maintenance.",
)


def generate_50k_fixture(word_count: int = 50_000) -> str:
    """Generate a reproducible synthetic fixture containing exactly `word_count` words."""
    if word_count < 1:
        raise ValidationError("word_count must be positive.", code="invalid_fixture_size")

    words: list[str] = []
    sentence_idx = 0
    section_num = 1
    while len(words) < word_count:
        sentence = _FIXTURE_SENTENCES[sentence_idx % len(_FIXTURE_SENTENCES)]
        sentence_words = sentence.split()
        if sentence_idx % 20 == 0:
            words.extend([f"Section-{section_num:04d}:"])
            section_num += 1
        words.extend(sentence_words)
        sentence_idx += 1

    return " ".join(words[:word_count])


def run_chunk_text(
    *,
    text: str | None = None,
    use_fixture_50k: bool = True,
    encoding_name: str = DEFAULT_ENCODING,
    chunk_size: int = 512,
    overlap: int = 64,
    include_chunk_previews: bool = False,
    settings: Settings | None = None,
    trace: TraceCollector | None = None,
) -> dict[str, Any]:
    """Split input text (or the 50,000-word synthetic fixture) into token-bounded overlapping chunks.

    Guarantees every emitted chunk re-encodes to <= chunk_size tokens.
    Does not include or persist full raw fixture text in the result payload.
    """
    cfg = settings or get_settings()
    collector = trace or TraceCollector()
    start = time.perf_counter()

    validated_encoding = validate_encoding_name(encoding_name)

    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1:
        raise ValidationError(
            f"chunk_size must be a positive integer (got {chunk_size!r}).",
            code="invalid_chunk_size",
        )
    if chunk_size > cfg.max_chunk_size:
        raise ValidationError(
            f"chunk_size ({chunk_size}) exceeds maximum allowed ({cfg.max_chunk_size}).",
            code="chunk_size_cap_exceeded",
            details={"chunk_size": chunk_size, "max_chunk_size": cfg.max_chunk_size},
        )
    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise ValidationError(
            f"overlap must be a non-negative integer (got {overlap!r}).",
            code="invalid_overlap",
        )
    if overlap >= chunk_size:
        raise ValidationError(
            f"overlap ({overlap}) must be strictly smaller than chunk_size ({chunk_size}).",
            code="overlap_not_smaller_than_chunk_size",
            details={"chunk_size": chunk_size, "overlap": overlap},
        )

    if use_fixture_50k:
        source_text = generate_50k_fixture(cfg.max_fixture_words)
        source_kind = f"synthetic_{cfg.max_fixture_words}_word_fixture"
    else:
        if text is None:
            raise ValidationError("Provide 'text' when use_fixture_50k is false.", code="missing_text")
        source_text = validate_text_input(
            text,
            max_chars=cfg.max_input_chars,
            max_bytes=cfg.max_input_bytes,
            allow_empty=True,
        )
        source_kind = "custom_input"

    total_chars = len(source_text)
    total_words = len(source_text.split()) if source_text.strip() else 0
    sha256_prefix = hashlib.sha256(source_text.encode("utf-8")).hexdigest()[:16]

    tokens = encode_text(source_text, validated_encoding) if source_text else []
    total_tokens = len(tokens)
    step = chunk_size - overlap

    estimated_chunks = 0 if total_tokens == 0 else ((max(0, total_tokens - 1) // step) + 1)
    if estimated_chunks > cfg.max_chunks:
        raise BudgetExceededError(
            f"Configuration would produce ~{estimated_chunks} chunks, exceeding max_chunks ({cfg.max_chunks}). "
            "Increase chunk_size or reduce overlap.",
            code="max_chunks_exceeded",
            details={"estimated_chunks": estimated_chunks, "max_chunks": cfg.max_chunks},
        )

    chunk_stats: list[dict[str, Any]] = []
    chunk_token_counts: list[int] = []
    roundtrip_trims = 0
    iterations = 0
    pos = 0
    chunk_index = 0

    while pos < total_tokens:
        iterations += 1
        if iterations > cfg.max_loop_iterations or chunk_index >= cfg.max_chunks:
            raise BudgetExceededError(
                f"Chunking loop halted at safety cap ({cfg.max_chunks} chunks).",
                code="chunk_loop_limit_exceeded",
            )

        end = min(pos + chunk_size, total_tokens)
        slice_tokens = tokens[pos:end]
        decoded = decode_tokens(slice_tokens, validated_encoding)
        reencoded_count = len(encode_text(decoded, validated_encoding))

        # Rare BPE round-trip safeguard: trim back if decoded re-encoding exceeds chunk_size.
        while reencoded_count > chunk_size and len(slice_tokens) > 1:
            slice_tokens = slice_tokens[:-1]
            decoded = decode_tokens(slice_tokens, validated_encoding)
            reencoded_count = len(encode_text(decoded, validated_encoding))
            roundtrip_trims += 1

        chunk_token_counts.append(reencoded_count)
        entry: dict[str, Any] = {
            "index": chunk_index,
            "start_token": pos,
            "end_token": pos + len(slice_tokens),
            "token_count": reencoded_count,
            "char_count": len(decoded),
            "within_cap": reencoded_count <= chunk_size,
        }
        if include_chunk_previews and chunk_index < 20:
            entry["preview"] = decoded[:120]
        chunk_stats.append(entry)

        if pos + chunk_size >= total_tokens:
            break
        pos += step
        chunk_index += 1

    all_within_cap = all(item["within_cap"] for item in chunk_stats)
    min_tokens = min(chunk_token_counts) if chunk_token_counts else 0
    max_tokens_observed = max(chunk_token_counts) if chunk_token_counts else 0
    avg_tokens = round(sum(chunk_token_counts) / len(chunk_token_counts), 2) if chunk_token_counts else 0.0
    duration_ms = (time.perf_counter() - start) * 1000.0

    collector.add(
        event_type="chunking_completed",
        component="services.chunking",
        duration_ms=duration_ms,
        budget_metadata={
            "chunk_size_cap": chunk_size,
            "overlap": overlap,
            "max_chunks": cfg.max_chunks,
            "chunk_count": len(chunk_stats),
            "all_within_cap": all_within_cap,
        },
        details={
            "encoding": validated_encoding,
            "source_kind": source_kind,
            "total_words": total_words,
            "total_chars": total_chars,
            "total_tokens": total_tokens,
            "step_size": step,
            "min_chunk_tokens": min_tokens,
            "max_chunk_tokens": max_tokens_observed,
            "roundtrip_trims": roundtrip_trims,
            "raw_fixture_persisted": False,
            "network_call_made": False,
        },
    )

    # Keep returned per-chunk table compact (first 100 + last 5) if huge, while keeping full histogram & stats
    MAX_RETURNED_ITEMS = 120
    returned_chunks = (
        chunk_stats
        if len(chunk_stats) <= MAX_RETURNED_ITEMS
        else chunk_stats[:100] + chunk_stats[-20:]
    )

    return {
        "task_type": "chunk_text",
        "encoding": validated_encoding,
        "source_kind": source_kind,
        "source_sha256_prefix": sha256_prefix,
        "raw_text_persisted": False,
        "chunk_size": chunk_size,
        "overlap": overlap,
        "step_size": step,
        "total_words": total_words,
        "total_chars": total_chars,
        "total_tokens": total_tokens,
        "chunk_count": len(chunk_stats),
        "min_chunk_tokens": min_tokens,
        "max_chunk_tokens": max_tokens_observed,
        "avg_chunk_tokens": avg_tokens,
        "all_within_cap": all_within_cap,
        "roundtrip_trims": roundtrip_trims,
        "chunks": returned_chunks,
        "chunks_list_truncated": len(chunk_stats) > MAX_RETURNED_ITEMS,
        "total_chunks_verified": len(chunk_stats),
        "duration_ms": round(duration_ms, 3),
    }
