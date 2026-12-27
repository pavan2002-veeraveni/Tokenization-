"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PRICING_PATH = BACKEND_ROOT / "app" / "config" / "pricing.json"
_IS_VERCEL = bool(os.environ.get("VERCEL"))
if _IS_VERCEL:
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", "/tmp/tiktoken-cache")
_DEFAULT_SQLITE_URL = (
    "sqlite:////tmp/tokenization_assessment.db"
    if _IS_VERCEL
    else f"sqlite:///{(BACKEND_ROOT / 'tokenization_assessment.db').as_posix()}"
)


class Settings(BaseSettings):
    """Runtime settings with safe local defaults and explicit guardrails."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Tokenisation Assessment Platform API"
    implementation_version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = _DEFAULT_SQLITE_URL

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Privacy / retention
    persist_raw_text: bool = False
    default_retention_days: int = Field(default=30, ge=1, le=3650)

    # Pricing table
    pricing_table_path: str = str(DEFAULT_PRICING_PATH)

    # Hard limits & guardrails
    max_input_chars: int = Field(default=500_000, ge=100, le=5_000_000)
    max_input_bytes: int = Field(default=1_000_000, ge=200, le=10_000_000)
    max_token_budget: int = Field(default=200_000, ge=1, le=1_000_000)
    max_cost_tokens: int = Field(default=100_000_000, ge=1, le=10_000_000_000)
    max_chunk_size: int = Field(default=16_384, ge=1, le=65_536)
    max_chunks: int = Field(default=2_000, ge=1, le=20_000)
    max_loop_iterations: int = Field(default=5_000, ge=10, le=50_000)
    max_fixture_words: int = Field(default=50_000, ge=10, le=100_000)

    # Optional provider settings (backend env only; never persisted or returned)
    openai_api_key: str | None = Field(default=None, repr=False)
    openai_base_url: str = "https://api.openai.com/v1"
    openai_default_model: str = "gpt-4o-mini"
    provider_timeout_seconds: float = Field(default=10.0, gt=0.1, le=60.0)
    provider_max_retries: int = Field(default=2, ge=0, le=5)
    provider_backoff_base_seconds: float = Field(default=0.5, ge=0.0, le=10.0)
    provider_backoff_max_seconds: float = Field(default=4.0, ge=0.1, le=30.0)
    provider_max_input_tokens_budget: int = Field(default=4_000, ge=1, le=100_000)
    provider_max_output_tokens: int = Field(default=32, ge=1, le=512)

    @field_validator("pricing_table_path", mode="after")
    @classmethod
    def resolve_pricing_path(cls, value: str) -> str:
        path = Path(value)
        if not path.is_absolute():
            return str((BACKEND_ROOT / path).resolve())
        return str(path)

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def provider_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
