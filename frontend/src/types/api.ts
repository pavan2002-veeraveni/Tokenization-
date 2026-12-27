export interface ApiErrorEnvelope {
  error: {
    code: string;
    category: string;
    message: string;
    retryable: boolean;
    details: Record<string, unknown>;
  };
  run_id: string | null;
}

export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
  database: { connected: boolean; dialect: string };
  provider_configured: boolean;
  persist_raw_text: boolean;
}

export interface EncodingInfo {
  name: string;
  description: string;
  model_family: string;
}

export interface PricingModelInfo {
  model_id: string;
  display_name: string;
  input_usd_per_1m: number;
  output_usd_per_1m: number;
  default_encoding: string;
  price_type: string;
  source: string;
  as_of: string;
}

export interface TaskCatalogItem {
  task_type: string;
  title: string;
  cli_command: string;
  test_ref: string;
}

export interface MetaResponse {
  version: string;
  provider_configured: boolean;
  persist_raw_text: boolean;
  encodings: EncodingInfo[];
  limits: {
    max_input_chars: number;
    max_input_bytes: number;
    max_token_budget: number;
    max_cost_tokens: number;
    max_chunk_size: number;
    max_chunks: number;
    max_fixture_words: number;
    provider_timeout_seconds: number;
    provider_max_retries: number;
    provider_max_input_tokens_budget: number;
  };
  pricing: {
    schema_version: string;
    table_version: string;
    currency: string;
    unit: string;
    disclaimer: string;
    models: Record<string, PricingModelInfo>;
  };
  tasks: TaskCatalogItem[];
}

export interface TraceEventItem {
  sequence: number;
  timestamp: string;
  event_type: string;
  component: string;
  duration_ms: number | null;
  retry_count: number;
  timeout_ms: number | null;
  budget_metadata: Record<string, unknown>;
  details: Record<string, unknown>;
}

export interface TaskRunResponse<T = Record<string, unknown>> {
  run_id: string;
  task_type: string;
  status: 'succeeded' | 'failed' | 'running' | 'queued';
  result: T;
  traces: TraceEventItem[];
}

export interface RunSummary {
  id: string;
  task_type: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  input_summary: Record<string, unknown>;
  implementation_version: string;
  encoding_name: string | null;
  error_category: string | null;
  error_message: string | null;
  token_count: number | null;
  character_count: number | null;
  estimated_cost_usd: number | null;
}

export interface RunListResponse {
  items: RunSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface RunDetailResponse {
  run: RunSummary;
  result_json: Record<string, unknown> | null;
  config_snapshot: Record<string, unknown> | null;
  traces: TraceEventItem[];
}

export interface SubmissionChecklistItem {
  id: string;
  label: string;
  ok: boolean;
  detail: string;
  files?: string[];
}

export interface SubmissionTaskSummary {
  task_type: string;
  succeeded_runs: number;
  failed_runs: number;
  latest_run_id: string | null;
  latest_status: string | null;
  latest_at: string | null;
}

export interface SubmissionStatusResponse {
  checklist: SubmissionChecklistItem[];
  completed_items: number;
  total_items: number;
  tasks: SubmissionTaskSummary[];
  trace_files: string[];
}

export interface TokenCountResult {
  task_type: 'token_count';
  encoding: string;
  measurement_label: string;
  is_local_estimate: boolean;
  char_count: number;
  byte_count: number;
  word_count: number;
  token_count: number;
  chars_per_token: number | null;
  tokens_per_char: number;
  token_ids_preview: number[];
  token_ids_preview_truncated: boolean;
  all_encodings_comparison: Array<{
    encoding: string;
    token_count: number;
    chars_per_token: number | null;
    tokens_per_char: number;
  }>;
  provider_comparison: {
    requested: boolean;
    executed: boolean;
    source: string | null;
    model: string | null;
    status: string;
    reason: string;
    actual_usage: { prompt_tokens: number; completion_tokens: number; total_tokens: number } | null;
    delta_prompt_tokens: number | null;
    attempts?: number;
    note?: string;
  };
  budget: { max_input_tokens_budget: number; within_budget: boolean };
  duration_ms: number;
}

export interface CostEstimateResult {
  task_type: 'cost_estimate';
  is_estimate: boolean;
  label: string;
  currency: string;
  model: string;
  model_display_name: string;
  default_encoding: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  rates: {
    input_usd_per_1m: number;
    output_usd_per_1m: number;
    price_type: string;
    source: string;
    as_of: string;
  };
  estimated_input_usd: number;
  estimated_output_usd: number;
  estimated_total_usd: number;
  pricing_table_version: string;
  disclaimer: string;
  duration_ms: number;
}

export interface SafeTruncateResult {
  task_type: 'safe_truncate';
  encoding: string;
  max_tokens: number;
  original_char_count: number;
  original_token_count: number;
  output_char_count: number;
  output_token_count: number;
  was_truncated: boolean;
  within_budget: boolean;
  unicode_valid: boolean;
  roundtrip_adjustment_steps: number;
  truncated_text: string;
  note: string;
  duration_ms: number;
}

export interface ChunkTextResult {
  task_type: 'chunk_text';
  encoding: string;
  source_kind: string;
  source_sha256_prefix: string;
  raw_text_persisted: boolean;
  chunk_size: number;
  overlap: number;
  step_size: number;
  total_words: number;
  total_chars: number;
  total_tokens: number;
  chunk_count: number;
  min_chunk_tokens: number;
  max_chunk_tokens: number;
  avg_chunk_tokens: number;
  all_within_cap: boolean;
  roundtrip_trims: number;
  chunks: Array<{
    index: number;
    start_token: number;
    end_token: number;
    token_count: number;
    char_count: number;
    within_cap: boolean;
    preview?: string;
  }>;
  chunks_list_truncated: boolean;
  total_chunks_verified: number;
  duration_ms: number;
}

export interface DivergenceMeasurement {
  sample_id: string;
  label: string;
  script: string;
  description: string;
  encoding: string;
  char_count: number;
  byte_count: number;
  word_count: number;
  token_count: number;
  chars_per_token: number;
  tokens_per_char: number;
  bytes_per_token: number;
  tokens_per_word: number;
  sample_text: string;
}

export interface DivergenceReportResult {
  task_type: 'divergence_report';
  encoding: string;
  measurements: DivergenceMeasurement[];
  chart_series: Array<{
    sample_id: string;
    label: string;
    characters: number;
    utf8_bytes: number;
    tokens: number;
    chars_per_token: number;
    tokens_per_char: number;
  }>;
  encoding_matrix: Array<{
    encoding: string;
    sample_id: string;
    label: string;
    char_count: number;
    byte_count: number;
    token_count: number;
    chars_per_token: number;
    tokens_per_char: number;
  }>;
  explanation: string;
  sample_disclosure: string;
  duration_ms: number;
}
