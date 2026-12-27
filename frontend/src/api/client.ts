import type {
  ApiErrorEnvelope,
  ChunkTextResult,
  CostEstimateResult,
  DivergenceReportResult,
  HealthResponse,
  MetaResponse,
  RunDetailResponse,
  RunListResponse,
  SafeTruncateResult,
  SubmissionStatusResponse,
  TaskRunResponse,
  TokenCountResult,
} from '../types/api';

const configuredBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/$/, '');
const BASE_URL =
  configuredBaseUrl || (import.meta.env.PROD ? '' : 'http://localhost:8000');

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly category: string;
  public readonly retryable: boolean;
  public readonly runId: string | null;
  public readonly details: Record<string, unknown>;

  constructor(status: number, envelope: ApiErrorEnvelope) {
    super(envelope.error.message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = envelope.error.code;
    this.category = envelope.error.category;
    this.retryable = envelope.error.retryable;
    this.runId = envelope.run_id;
    this.details = envelope.error.details || {};
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let envelope: ApiErrorEnvelope | null = null;
    try {
      const parsed = await res.json();
      if (parsed && typeof parsed === 'object' && 'error' in parsed) {
        envelope = parsed as ApiErrorEnvelope;
      }
    } catch {
      // fallback below
    }
    if (!envelope) {
      envelope = {
        error: {
          code: `http_${res.status}`,
          category: 'http',
          message: `Request failed with HTTP ${res.status}.`,
          retryable: false,
          details: {},
        },
        run_id: null,
      };
    }
    throw new ApiClientError(res.status, envelope);
  }

  return (await res.json()) as T;
}

export const api = {
  baseUrl: BASE_URL,
  health: () => request<HealthResponse>('/api/v1/health'),
  meta: () => request<MetaResponse>('/api/v1/meta'),
  submissionStatus: () => request<SubmissionStatusResponse>('/api/v1/submission-status'),
  listRuns: (params?: { task_type?: string; status?: string; limit?: number }) => {
    const query = new URLSearchParams();
    if (params?.task_type) query.set('task_type', params.task_type);
    if (params?.status) query.set('status', params.status);
    if (params?.limit) query.set('limit', String(params.limit));
    const qs = query.toString();
    return request<RunListResponse>(`/api/v1/runs${qs ? `?${qs}` : ''}`);
  },
  getRun: (runId: string) => request<RunDetailResponse>(`/api/v1/runs/${encodeURIComponent(runId)}`),
  deleteRun: (runId: string) =>
    request<{ deleted: boolean; run_id: string | null }>(`/api/v1/runs/${encodeURIComponent(runId)}`, {
      method: 'DELETE',
    }),
  runTokenCount: (body: {
    text: string;
    encoding_name: string;
    include_all_encodings: boolean;
    compare_with_provider: boolean;
    provider_model?: string;
    max_input_tokens_budget?: number;
  }) =>
    request<TaskRunResponse<TokenCountResult>>('/api/v1/tasks/token-count', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  runCostEstimate: (body: { model: string; input_tokens: number; output_tokens: number }) =>
    request<TaskRunResponse<CostEstimateResult>>('/api/v1/tasks/cost-estimate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  runSafeTruncate: (body: { text: string; max_tokens: number; encoding_name: string }) =>
    request<TaskRunResponse<SafeTruncateResult>>('/api/v1/tasks/safe-truncate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  runChunkText: (body: {
    use_fixture_50k: boolean;
    text?: string;
    encoding_name: string;
    chunk_size: number;
    overlap: number;
    include_chunk_previews: boolean;
  }) =>
    request<TaskRunResponse<ChunkTextResult>>('/api/v1/tasks/chunk-text', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  runDivergenceReport: (body: { encoding_name: string; compare_all_encodings: boolean }) =>
    request<TaskRunResponse<DivergenceReportResult>>('/api/v1/tasks/divergence-report', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
};
