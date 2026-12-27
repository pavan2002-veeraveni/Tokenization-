"""Domain exception types with stable error codes and HTTP status mappings."""

from __future__ import annotations

from typing import Any


class AssessmentError(Exception):
    """Base structured error returned cleanly across CLI and HTTP boundaries."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "assessment_error",
        category: str = "internal",
        http_status: int = 400,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.category = category
        self.http_status = http_status
        self.retryable = retryable
        self.details = details or {}

    def to_payload(self, *, run_id: str | None = None) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "category": self.category,
                "message": self.message,
                "retryable": self.retryable,
                "details": self.details,
            },
            "run_id": run_id,
        }


class ValidationError(AssessmentError):
    """Deterministic validation error — must never be retried."""

    def __init__(self, message: str, *, code: str = "invalid_input", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code=code,
            category="validation",
            http_status=422,
            retryable=False,
            details=details,
        )


class BudgetExceededError(AssessmentError):
    """Token, size, chunk, or iteration budget failure — must never be retried."""

    def __init__(self, message: str, *, code: str = "budget_exceeded", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code=code,
            category="budget",
            http_status=400,
            retryable=False,
            details=details,
        )


class EncodingUnavailableError(AssessmentError):
    """Raised when a requested tiktoken encoding cannot be loaded."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="encoding_unavailable",
            category="dependency",
            http_status=503,
            retryable=False,
            details=details,
        )


class ProviderNotConfiguredError(AssessmentError):
    """Raised when optional provider comparison is requested without credentials."""

    def __init__(self, message: str = "Provider comparison requires OPENAI_API_KEY in backend environment.") -> None:
        super().__init__(
            message,
            code="provider_not_configured",
            category="configuration",
            http_status=400,
            retryable=False,
        )


class ProviderTransientError(AssessmentError):
    """Transient network/rate-limit/5xx error eligible for capped exponential backoff."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "provider_transient_error",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            category="provider_transient",
            http_status=502,
            retryable=True,
            details=details,
        )


class ProviderTimeoutError(ProviderTransientError):
    """Per-call timeout waiting for provider response."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code="provider_timeout", details=details)
        self.http_status = 504


class ProviderResponseQuarantinedError(AssessmentError):
    """Raised when a provider response fails schema validation and is quarantined."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="provider_response_quarantined",
            category="provider_invalid_response",
            http_status=502,
            retryable=False,
            details=details,
        )


class ProviderAuthError(AssessmentError):
    """Deterministic 401/403 authentication error — do not retry."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="provider_auth_error",
            category="provider_auth",
            http_status=502,
            retryable=False,
            details=details,
        )


class NotFoundError(AssessmentError):
    """Raised when a persisted run or resource is not found."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="not_found",
            category="not_found",
            http_status=404,
            retryable=False,
            details=details,
        )
