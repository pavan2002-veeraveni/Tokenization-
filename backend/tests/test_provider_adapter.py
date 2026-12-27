"""Mocked offline tests for provider timeout, capped retries, auth error, and invalid-response quarantine."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import (
    ProviderAuthError,
    ProviderNotConfiguredError,
    ProviderResponseQuarantinedError,
    ProviderTimeoutError,
)
from app.core.sanitization import REDACTED, sanitize_value
from app.core.tracing import TraceCollector
from app.providers.openai_adapter import OpenAIUsageAdapter
from app.services.token_count import run_token_count


def _provider_settings() -> Settings:
    return Settings(
        openai_api_key="sk-test-fake-key-1234567890abcdef",
        provider_timeout_seconds=0.5,
        provider_max_retries=2,
        provider_backoff_base_seconds=0.1,
        provider_backoff_max_seconds=0.15,
        provider_max_input_tokens_budget=200,
    )


def test_provider_not_configured_fails_without_network(test_settings: Settings) -> None:
    adapter = OpenAIUsageAdapter(settings=test_settings)
    with pytest.raises(ProviderNotConfiguredError):
        adapter.count_usage(text="hi", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50)


def test_provider_retries_transient_503_then_succeeds() -> None:
    calls = {"count": 0}
    sleeps: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] < 3:
            return httpx.Response(503, json={"error": {"message": "overloaded"}})
        return httpx.Response(
            200,
            json={
                "model": "gpt-4o-mini",
                "usage": {"prompt_tokens": 11, "completion_tokens": 1, "total_tokens": 12},
            },
        )

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=sleeps.append,
    )
    trace = TraceCollector()
    res = run_token_count(
        text="hello world",
        encoding_name="o200k_base",
        compare_with_provider=True,
        settings=_provider_settings(),
        trace=trace,
        provider_adapter=adapter,
    )
    assert calls["count"] == 3
    # Capped exponential backoff: 0.1, min(0.2, 0.15) = 0.15
    assert sleeps == [pytest.approx(0.1), pytest.approx(0.15)]
    assert res["provider_comparison"]["executed"] is True
    assert res["provider_comparison"]["actual_usage"]["prompt_tokens"] == 11
    assert any(e.event_type == "provider_retry_scheduled" for e in trace.events)


def test_provider_timeout_exhausts_bounded_retries() -> None:
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        raise httpx.ReadTimeout("timed out", request=request)

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    trace = TraceCollector()
    with pytest.raises(ProviderTimeoutError):
        adapter.count_usage(
            text="hello",
            model="gpt-4o-mini",
            local_token_count=1,
            max_input_tokens_budget=50,
            trace=trace,
        )
    assert calls["count"] == 3  # 1 initial + 2 retries
    assert sum(1 for e in trace.events if e.event_type == "provider_timeout") == 3


def test_provider_auth_error_is_not_retried() -> None:
    calls = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(401, json={"error": {"message": "invalid api key"}})

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(ProviderAuthError):
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50)
    assert calls["count"] == 1


@pytest.mark.parametrize(
    "bad_body",
    [
        {"model": "gpt-4o-mini"},  # missing usage
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": "10", "completion_tokens": 1, "total_tokens": 11}},  # wrong type
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 99}},  # inconsistent total
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": -1, "completion_tokens": 1, "total_tokens": 0}},  # negative
    ],
)
def test_provider_invalid_response_is_quarantined(bad_body: dict) -> None:
    calls = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(200, json=bad_body)

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    trace = TraceCollector()
    with pytest.raises(ProviderResponseQuarantinedError):
        adapter.count_usage(
            text="hello",
            model="gpt-4o-mini",
            local_token_count=1,
            max_input_tokens_budget=50,
            trace=trace,
        )
    assert calls["count"] == 1  # Never retry quarantined invalid payload
    assert any(e.event_type == "provider_response_quarantined" for e in trace.events)


def test_sanitizer_redacts_secrets_and_auth_headers() -> None:
    dirty = {
        "Authorization": "Bearer supersecretvalue12345",
        "openai_api_key": "sk-proj-1234567890abcdef123456",
        "note": "leaked sk-1234567890abcdef12345 inside message",
        "token_count": 42,
    }
    clean = sanitize_value(dirty)
    assert clean["Authorization"] == REDACTED
    assert clean["openai_api_key"] == REDACTED
    assert "sk-1234567890abcdef12345" not in clean["note"]
    assert clean["token_count"] == 42
