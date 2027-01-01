"""Comprehensive offline tests for provider timeout, retries, network/client errors, quarantine, and sanitization."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import (
    BudgetExceededError,
    ProviderAuthError,
    ProviderNotConfiguredError,
    ProviderResponseQuarantinedError,
    ProviderTimeoutError,
    ProviderTransientError,
)
from app.core.sanitization import REDACTED, sanitize_text, sanitize_value, summarize_text_safely
from app.core.tracing import TraceCollector
from app.providers.openai_adapter import OpenAIUsageAdapter, validate_provider_usage_payload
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


def test_provider_adapter_enforces_budget_directly() -> None:
    adapter = OpenAIUsageAdapter(settings=_provider_settings())
    with pytest.raises(BudgetExceededError) as exc_info:
        adapter.count_usage(text="hi", model="gpt-4o-mini", local_token_count=500, max_input_tokens_budget=20)
    assert exc_info.value.code == "pre_call_budget_exceeded"


@pytest.mark.parametrize("status_code", [429, 500, 502, 503, 504])
def test_provider_retries_transient_http_then_succeeds(status_code: int) -> None:
    calls = {"count": 0}
    sleeps: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] < 3:
            return httpx.Response(status_code, json={"error": {"message": "transient"}})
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
    assert sleeps == [pytest.approx(0.1), pytest.approx(0.15)]
    assert res["provider_comparison"]["executed"] is True
    assert res["provider_comparison"]["actual_usage"]["prompt_tokens"] == 11
    assert any(e.event_type == "provider_retry_scheduled" for e in trace.events)


def test_provider_network_error_exhausts_retries() -> None:
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        raise httpx.ConnectError("connection refused", request=request)

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    trace = TraceCollector()
    with pytest.raises(ProviderTransientError):
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50, trace=trace)
    assert calls["count"] == 3
    assert sum(1 for e in trace.events if e.event_type == "provider_network_error") == 3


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
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50, trace=trace)
    assert calls["count"] == 3
    assert sum(1 for e in trace.events if e.event_type == "provider_timeout") == 3


@pytest.mark.parametrize("status_code", [401, 403])
def test_provider_auth_error_is_not_retried(status_code: int) -> None:
    calls = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(status_code, json={"error": {"message": "forbidden"}})

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(ProviderAuthError):
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50)
    assert calls["count"] == 1


@pytest.mark.parametrize("status_code", [400, 404])
def test_provider_non_retryable_client_error_quarantined(status_code: int) -> None:
    calls = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(status_code, json={"error": {"message": "bad request"}})

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    trace = TraceCollector()
    with pytest.raises(ProviderResponseQuarantinedError):
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50, trace=trace)
    assert calls["count"] == 1
    assert any(e.event_type == "provider_client_error" for e in trace.events)


def test_provider_non_json_response_is_quarantined() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>upstream error</html>", headers={"content-type": "text/html"})

    adapter = OpenAIUsageAdapter(
        settings=_provider_settings(),
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )
    trace = TraceCollector()
    with pytest.raises(ProviderResponseQuarantinedError):
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50, trace=trace)
    assert any(e.event_type == "provider_response_quarantined" for e in trace.events)


@pytest.mark.parametrize(
    "bad_body",
    [
        ["not-a-dict"],
        {"model": "gpt-4o-mini"},
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": "10", "completion_tokens": 1, "total_tokens": 11}},
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": True, "completion_tokens": 1, "total_tokens": 2}},
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 99}},
        {"model": "gpt-4o-mini", "usage": {"prompt_tokens": -1, "completion_tokens": 1, "total_tokens": 0}},
    ],
)
def test_provider_invalid_response_is_quarantined(bad_body) -> None:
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
        adapter.count_usage(text="hello", model="gpt-4o-mini", local_token_count=1, max_input_tokens_budget=50, trace=trace)
    assert calls["count"] == 1
    assert any(e.event_type == "provider_response_quarantined" for e in trace.events)


def test_validate_provider_usage_payload_direct_non_dict() -> None:
    with pytest.raises(ProviderResponseQuarantinedError):
        validate_provider_usage_payload("bad")


def test_sanitizer_redacts_secrets_depth_truncation_and_metadata() -> None:
    dirty = {
        "Authorization": "Bearer supersecretvalue12345",
        "openai_api_key": "sk-proj-1234567890abcdef123456",
        "note": "leaked sk-1234567890abcdef12345 and ghp_1234567890abcdefghij inside message",
        "token_count": 42,
        "deep": {"a": {"b": {"c": {"d": {"e": {"f": {"g": "too_deep"}}}}}}},
        "obj": object(),
        "many": list(range(150)),
    }
    clean = sanitize_value(dirty)
    assert clean["Authorization"] == REDACTED
    assert clean["openai_api_key"] == REDACTED
    assert "sk-1234567890abcdef12345" not in clean["note"]
    assert "ghp_1234567890abcdefghij" not in clean["note"]
    assert clean["token_count"] == 42
    assert len(clean["many"]) == 100
    assert "[max_depth_reached]" in str(clean["deep"])
    assert "truncated" in sanitize_text("x" * 600, max_length=100)

    summary = summarize_text_safely("   ", label="empty_ws")
    assert summary["word_count"] == 0
    assert summary["raw_text_persisted"] is False
