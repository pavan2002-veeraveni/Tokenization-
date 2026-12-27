"""Optional OpenAI-compatible usage adapter with timeouts, retries, and response quarantine."""

from __future__ import annotations

import time
from typing import Any, Callable

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import (
    BudgetExceededError,
    ProviderAuthError,
    ProviderNotConfiguredError,
    ProviderResponseQuarantinedError,
    ProviderTimeoutError,
    ProviderTransientError,
)
from app.core.sanitization import sanitize_value
from app.core.tracing import TraceCollector

TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}


def _validate_non_negative_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ProviderResponseQuarantinedError(
            f"Provider usage field '{field}' is missing or invalid; response quarantined.",
            details={"invalid_field": field, "received_type": type(value).__name__},
        )
    return value


def validate_provider_usage_payload(payload: Any) -> dict[str, int]:
    """Validate provider API JSON before exposing usage counts."""
    if not isinstance(payload, dict):
        raise ProviderResponseQuarantinedError(
            "Provider response body is not a JSON object; response quarantined.",
            details={"received_type": type(payload).__name__},
        )
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        raise ProviderResponseQuarantinedError(
            "Provider response is missing a valid 'usage' object; response quarantined.",
            details={"top_level_keys": sorted(str(k) for k in payload.keys())[:20]},
        )

    prompt_tokens = _validate_non_negative_int(usage.get("prompt_tokens"), "prompt_tokens")
    completion_tokens = _validate_non_negative_int(usage.get("completion_tokens"), "completion_tokens")
    total_tokens = _validate_non_negative_int(usage.get("total_tokens"), "total_tokens")

    if total_tokens != prompt_tokens + completion_tokens:
        raise ProviderResponseQuarantinedError(
            "Provider usage totals are inconsistent (total_tokens != prompt_tokens + completion_tokens); response quarantined.",
            details={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            },
        )

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


class OpenAIUsageAdapter:
    """Minimal HTTP adapter calling /chat/completions strictly to inspect actual usage tokens."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._transport = transport
        self._sleep = sleep_fn or time.sleep

    def _compute_backoff(self, attempt_index: int) -> float:
        raw = self.settings.provider_backoff_base_seconds * (2 ** attempt_index)
        return min(raw, self.settings.provider_backoff_max_seconds)

    def count_usage(
        self,
        *,
        text: str,
        model: str,
        local_token_count: int,
        max_input_tokens_budget: int,
        trace: TraceCollector | None = None,
    ) -> dict[str, Any]:
        """Make a bounded, retried, validated call to read actual provider-reported usage."""
        collector = trace or TraceCollector()

        if not self.settings.provider_configured:
            raise ProviderNotConfiguredError()

        if local_token_count > max_input_tokens_budget:
            raise BudgetExceededError(
                f"Local token count ({local_token_count}) exceeds provider budget ({max_input_tokens_budget}).",
                code="pre_call_budget_exceeded",
            )

        url = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": text}],
            "max_tokens": min(1, self.settings.provider_max_output_tokens),
            "temperature": 0,
        }
        timeout_seconds = self.settings.provider_timeout_seconds
        timeout_ms = int(timeout_seconds * 1000)
        max_retries = self.settings.provider_max_retries
        max_attempts = 1 + max_retries

        last_error: Exception | None = None

        with httpx.Client(transport=self._transport, timeout=timeout_seconds) as client:
            for attempt in range(max_attempts):
                attempt_start = time.perf_counter()
                try:
                    response = client.post(url, headers=headers, json=payload)
                except httpx.TimeoutException as exc:
                    elapsed_ms = (time.perf_counter() - attempt_start) * 1000.0
                    last_error = ProviderTimeoutError(
                        f"Provider request timed out after {timeout_seconds}s.",
                        details={"attempt": attempt + 1, "timeout_seconds": timeout_seconds},
                    )
                    collector.add(
                        event_type="provider_timeout",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"attempt": attempt + 1, "max_attempts": max_attempts, "model": model},
                    )
                    if attempt < max_retries:
                        backoff = self._compute_backoff(attempt)
                        collector.add(
                            event_type="provider_retry_scheduled",
                            component="providers.openai_adapter",
                            retry_count=attempt + 1,
                            timeout_ms=timeout_ms,
                            details={"backoff_seconds": backoff, "reason": "timeout"},
                        )
                        self._sleep(backoff)
                        continue
                    raise last_error from exc
                except httpx.RequestError as exc:
                    elapsed_ms = (time.perf_counter() - attempt_start) * 1000.0
                    last_error = ProviderTransientError(
                        f"Transient network error contacting provider: {type(exc).__name__}.",
                        details={"attempt": attempt + 1},
                    )
                    collector.add(
                        event_type="provider_network_error",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"error_type": type(exc).__name__, "attempt": attempt + 1},
                    )
                    if attempt < max_retries:
                        backoff = self._compute_backoff(attempt)
                        self._sleep(backoff)
                        continue
                    raise last_error from exc

                elapsed_ms = (time.perf_counter() - attempt_start) * 1000.0

                if response.status_code in (401, 403):
                    collector.add(
                        event_type="provider_auth_failed",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"status_code": response.status_code, "retryable": False},
                    )
                    raise ProviderAuthError(
                        f"Provider authentication failed (HTTP {response.status_code}). Check OPENAI_API_KEY.",
                        details={"status_code": response.status_code},
                    )

                if response.status_code in TRANSIENT_STATUS_CODES:
                    last_error = ProviderTransientError(
                        f"Provider returned transient HTTP {response.status_code}.",
                        details={"status_code": response.status_code, "attempt": attempt + 1},
                    )
                    collector.add(
                        event_type="provider_transient_http",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"status_code": response.status_code, "attempt": attempt + 1},
                    )
                    if attempt < max_retries:
                        backoff = self._compute_backoff(attempt)
                        collector.add(
                            event_type="provider_retry_scheduled",
                            component="providers.openai_adapter",
                            retry_count=attempt + 1,
                            timeout_ms=timeout_ms,
                            details={"backoff_seconds": backoff, "status_code": response.status_code},
                        )
                        self._sleep(backoff)
                        continue
                    raise last_error

                if response.status_code >= 400:
                    collector.add(
                        event_type="provider_client_error",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"status_code": response.status_code, "retryable": False},
                    )
                    raise ProviderResponseQuarantinedError(
                        f"Provider rejected request with HTTP {response.status_code}.",
                        details={"status_code": response.status_code},
                    )

                try:
                    body = response.json()
                except ValueError as exc:
                    collector.add(
                        event_type="provider_response_quarantined",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details={"reason": "invalid_json", "status_code": response.status_code},
                    )
                    raise ProviderResponseQuarantinedError(
                        "Provider returned non-JSON payload; response quarantined.",
                        details={"status_code": response.status_code},
                    ) from exc

                try:
                    actual_usage = validate_provider_usage_payload(body)
                except ProviderResponseQuarantinedError as exc:
                    collector.add(
                        event_type="provider_response_quarantined",
                        component="providers.openai_adapter",
                        duration_ms=elapsed_ms,
                        retry_count=attempt,
                        timeout_ms=timeout_ms,
                        details=sanitize_value(
                            {
                                "reason": "invalid_usage_schema",
                                "message": exc.message,
                                "validation_details": exc.details,
                            }
                        ),
                    )
                    raise

                collector.add(
                    event_type="provider_usage_received",
                    component="providers.openai_adapter",
                    duration_ms=elapsed_ms,
                    retry_count=attempt,
                    timeout_ms=timeout_ms,
                    budget_metadata={
                        "max_input_tokens_budget": max_input_tokens_budget,
                        "local_token_count": local_token_count,
                        "provider_prompt_tokens": actual_usage["prompt_tokens"],
                    },
                    details={
                        "model": str(body.get("model", model)),
                        "status_code": response.status_code,
                        "attempts": attempt + 1,
                        "actual_usage": actual_usage,
                    },
                )
                return {
                    "model": str(body.get("model", model)),
                    "actual_usage": actual_usage,
                    "attempts": attempt + 1,
                }

        raise last_error or ProviderTransientError("Provider call failed after bounded retries.")
