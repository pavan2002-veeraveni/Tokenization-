"""Typed Pydantic request and response schemas for the versioned HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TokenCountRequest(StrictRequest):
    text: str = Field(default="", description="Text to count locally with tiktoken.")
    encoding_name: str = Field(default="o200k_base", description="Named tiktoken encoding.")
    include_all_encodings: bool = Field(default=True, description="Also compare all three supported encodings.")
    compare_with_provider: bool = Field(
        default=False,
        description="Optional real provider API call (requires backend OPENAI_API_KEY).",
    )
    provider_model: str | None = Field(default=None, description="Optional provider model ID.")
    max_input_tokens_budget: int | None = Field(
        default=None,
        ge=1,
        description="Pre-call input token budget limit.",
    )


class CostEstimateRequest(StrictRequest):
    model: str = Field(..., min_length=1, description="Model ID present in the configured pricing table.")
    input_tokens: int = Field(..., strict=True, description="Non-negative integer input token count.")
    output_tokens: int = Field(..., strict=True, description="Non-negative integer output token count.")


class SafeTruncateRequest(StrictRequest):
    text: str = Field(default="", description="Text to truncate on token boundaries.")
    max_tokens: int = Field(..., strict=True, description="Token budget (>= 0).")
    encoding_name: str = Field(default="o200k_base", description="Named tiktoken encoding.")


class ChunkTextRequest(StrictRequest):
    use_fixture_50k: bool = Field(default=True, description="Use deterministic 50,000-word synthetic fixture.")
    text: str | None = Field(default=None, description="Custom text when use_fixture_50k=false.")
    encoding_name: str = Field(default="o200k_base", description="Named tiktoken encoding.")
    chunk_size: int = Field(default=512, strict=True, description="Positive max tokens per chunk.")
    overlap: int = Field(default=64, strict=True, description="Non-negative overlap (< chunk_size).")
    include_chunk_previews: bool = Field(default=False, description="Include short preview snippets (not persisted).")


class DivergenceReportRequest(StrictRequest):
    encoding_name: str = Field(default="o200k_base", description="Primary named tiktoken encoding.")
    compare_all_encodings: bool = Field(default=True, description="Include matrix across all supported encodings.")


class AgentLoopRequest(StrictRequest):
    goal: str = Field(..., min_length=1, description="Goal description for the token-budgeted agent loop.")
    steps: list[str] = Field(..., min_length=1, max_length=20, description="Ordered context payloads per step.")
    encoding_name: str = Field(default="o200k_base", description="Named tiktoken encoding.")
    model: str = Field(default="gpt-4o-mini", description="Configured pricing model ID.")
    per_step_token_budget: int = Field(default=40, strict=True, ge=1)
    expected_output_tokens_per_step: int = Field(default=25, strict=True, ge=0)
    total_usd_budget: float = Field(default=0.0001, ge=0.0)
    max_steps: int = Field(default=5, strict=True, ge=1, le=50)


class TraceEventSchema(BaseModel):
    sequence: int
    timestamp: str
    event_type: str
    component: str
    duration_ms: float | None = None
    retry_count: int = 0
    timeout_ms: int | None = None
    budget_metadata: dict[str, Any] = Field(default_factory=dict)
    details: dict[str, Any] = Field(default_factory=dict)


class TaskRunResponse(BaseModel):
    run_id: str
    task_type: str
    status: Literal["succeeded", "failed", "running", "queued"]
    result: dict[str, Any]
    traces: list[TraceEventSchema]


class RunSummarySchema(BaseModel):
    id: str
    task_type: str
    status: str
    started_at: str
    finished_at: str | None = None
    duration_ms: float | None = None
    input_summary: dict[str, Any]
    implementation_version: str
    encoding_name: str | None = None
    error_category: str | None = None
    error_message: str | None = None
    token_count: int | None = None
    character_count: int | None = None
    estimated_cost_usd: float | None = None


class RunListResponse(BaseModel):
    items: list[RunSummarySchema]
    total: int
    limit: int
    offset: int


class RunDetailResponse(BaseModel):
    run: RunSummarySchema
    result_json: dict[str, Any] | None = None
    config_snapshot: dict[str, Any] | None = None
    traces: list[TraceEventSchema]


class RunTracesResponse(BaseModel):
    run_id: str
    traces: list[TraceEventSchema]


class DeleteResponse(BaseModel):
    deleted: bool
    run_id: str | None = None
    deleted_count: int = 1
