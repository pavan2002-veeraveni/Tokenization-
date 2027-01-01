import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, ApiClientError } from '../api/client';
import type { MetaResponse } from '../types/api';
import {
  ChunkTextPanel,
  CostEstimatePanel,
  DivergenceReportPanel,
  SafeTruncatePanel,
  TokenCountPanel,
} from './TaskPanels';

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div data-testid="recharts-container">{children}</div>,
  BarChart: ({ children }: { children: React.ReactNode }) => <div data-testid="bar-chart">{children}</div>,
  Bar: () => null,
  CartesianGrid: () => null,
  Legend: () => null,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}));

const meta: MetaResponse = {
  version: '1.0.0',
  provider_configured: false,
  persist_raw_text: false,
  encodings: [
    { name: 'o200k_base', description: '200k', model_family: 'gpt-4o-mini' },
    { name: 'cl100k_base', description: '100k', model_family: 'gpt-4' },
    { name: 'p50k_base', description: '50k', model_family: 'davinci' },
  ],
  limits: {
    max_input_chars: 500000,
    max_input_bytes: 1000000,
    max_token_budget: 200000,
    max_cost_tokens: 100000000,
    max_chunk_size: 16384,
    max_chunks: 2000,
    max_fixture_words: 50000,
    provider_timeout_seconds: 10,
    provider_max_retries: 2,
    provider_max_input_tokens_budget: 4000,
  },
  pricing: {
    schema_version: '1.0.0',
    table_version: '2026-fixture-v1',
    currency: 'USD',
    unit: 'per_1m_tokens',
    disclaimer: 'Assessment fixture rates only.',
    models: {
      'gpt-4o-mini': {
        model_id: 'gpt-4o-mini',
        display_name: 'GPT-4o mini',
        input_usd_per_1m: 0.15,
        output_usd_per_1m: 0.6,
        default_encoding: 'o200k_base',
        price_type: 'assessment_fixture',
        source: 'starter brief',
        as_of: 'fixture',
      },
    },
  },
  tasks: [
    { task_type: 'token_count', title: '1. Token Counts', cli_command: 'python -m app.cli token-count', test_ref: 'test_token_count.py' },
  ],
};

describe('TaskPanels', () => {
  it('runs TokenCountPanel and displays counts, encoding comparison, and token IDs', async () => {
    const user = userEvent.setup();
    const onDone = vi.fn();
    vi.spyOn(api, 'runTokenCount').mockResolvedValueOnce({
      run_id: 'r1',
      task_type: 'token_count',
      status: 'succeeded',
      result: {
        task_type: 'token_count',
        encoding: 'o200k_base',
        measurement_label: 'Local estimate (tiktoken offline BPE count)',
        is_local_estimate: true,
        char_count: 11,
        byte_count: 11,
        word_count: 2,
        token_count: 2,
        chars_per_token: 5.5,
        tokens_per_char: 0.1818,
        token_ids_preview: [1, 2],
        token_ids_preview_truncated: false,
        all_encodings_comparison: [{ encoding: 'o200k_base', token_count: 2, chars_per_token: 5.5, tokens_per_char: 0.1818 }],
        provider_comparison: { requested: false, executed: false, source: null, model: null, status: 'skipped', reason: 'Local-only run.', actual_usage: null, delta_prompt_tokens: null },
        budget: { max_input_tokens_budget: 4000, within_budget: true },
        duration_ms: 1.5,
      },
      traces: [],
    });

    render(<TokenCountPanel meta={meta} onRunComplete={onDone} />);
    await user.click(screen.getByRole('button', { name: /Run Token Count/i }));
    await waitFor(() => expect(screen.getByText('Local estimate (tiktoken offline BPE count)')).toBeInTheDocument());
    expect(screen.getByText('[1,2]')).toBeInTheDocument();
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it('surfaces backend ApiClientError on TokenCountPanel failure', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'runTokenCount').mockRejectedValueOnce(
      new ApiClientError(400, {
        error: { code: 'pre_call_budget_exceeded', category: 'budget', message: 'Budget exceeded', retryable: false, details: {} },
        run_id: 'err-run-1',
      }),
    );

    render(<TokenCountPanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Run Token Count/i }));
    await waitFor(() => expect(screen.getByText(/pre_call_budget_exceeded/)).toBeInTheDocument());
    expect(screen.getByText(/Recorded failed run ID: err-run-1/)).toBeInTheDocument();
  });

  it('runs CostEstimatePanel and displays estimated USD breakdown', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'runCostEstimate').mockResolvedValueOnce({
      run_id: 'r2',
      task_type: 'cost_estimate',
      status: 'succeeded',
      result: {
        task_type: 'cost_estimate',
        is_estimate: true,
        label: 'Estimated USD (local calculation)',
        currency: 'USD',
        model: 'gpt-4o-mini',
        model_display_name: 'GPT-4o mini',
        default_encoding: 'o200k_base',
        input_tokens: 10000,
        output_tokens: 2500,
        total_tokens: 12500,
        rates: { input_usd_per_1m: 0.15, output_usd_per_1m: 0.6, price_type: 'assessment_fixture', source: 'brief', as_of: 'fixture' },
        estimated_input_usd: 0.0015,
        estimated_output_usd: 0.0015,
        estimated_total_usd: 0.003,
        pricing_table_version: '2026-fixture-v1',
        disclaimer: 'Fixture only.',
        duration_ms: 0.2,
      },
      traces: [],
    });

    render(<CostEstimatePanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Estimate Cost/i }));
    await waitFor(() => expect(screen.getByText('$0.003000')).toBeInTheDocument());
  });

  it('runs SafeTruncatePanel and displays decoded output & validation badges', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'runSafeTruncate').mockResolvedValueOnce({
      run_id: 'r3',
      task_type: 'safe_truncate',
      status: 'succeeded',
      result: {
        task_type: 'safe_truncate',
        encoding: 'o200k_base',
        max_tokens: 12,
        original_char_count: 50,
        original_token_count: 20,
        output_char_count: 25,
        output_token_count: 12,
        was_truncated: true,
        within_budget: true,
        unicode_valid: true,
        roundtrip_adjustment_steps: 0,
        truncated_text: 'Safe truncation encodes 🚀',
        note: 'token boundaries',
        duration_ms: 2.0,
      },
      traces: [],
    });

    render(<SafeTruncatePanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Run Safe Truncate/i }));
    await waitFor(() => expect(screen.getByText('Within Budget')).toBeInTheDocument());
    expect(screen.getByText('Valid Unicode')).toBeInTheDocument();
    expect(screen.getByText('Safe truncation encodes 🚀')).toBeInTheDocument();
  });

  it('runs ChunkTextPanel (including toggling custom input) and renders chart', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'runChunkText').mockResolvedValueOnce({
      run_id: 'r4',
      task_type: 'chunk_text',
      status: 'succeeded',
      result: {
        task_type: 'chunk_text',
        encoding: 'o200k_base',
        source_kind: 'custom_input',
        source_sha256_prefix: 'abcdef0123456789',
        raw_text_persisted: false,
        chunk_size: 512,
        overlap: 64,
        step_size: 448,
        total_words: 100,
        total_chars: 600,
        total_tokens: 120,
        chunk_count: 1,
        min_chunk_tokens: 120,
        max_chunk_tokens: 120,
        avg_chunk_tokens: 120,
        all_within_cap: true,
        roundtrip_trims: 0,
        chunks: [{ index: 0, start_token: 0, end_token: 120, token_count: 120, char_count: 600, within_cap: true }],
        chunks_list_truncated: false,
        total_chunks_verified: 1,
        duration_ms: 4.1,
      },
      traces: [],
    });

    render(<ChunkTextPanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('checkbox'));
    await user.type(screen.getByRole('textbox'), 'Custom chunking text');
    await user.click(screen.getByRole('button', { name: /Run Chunking Verification/i }));
    await waitFor(() => expect(screen.getByText(/All 1 chunks ≤ 512/)).toBeInTheDocument());
    expect(screen.getByTestId('bar-chart')).toBeInTheDocument();
  });

  it('runs DivergenceReportPanel and displays chart and explanation', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'runDivergenceReport').mockResolvedValueOnce({
      run_id: 'r5',
      task_type: 'divergence_report',
      status: 'succeeded',
      result: {
        task_type: 'divergence_report',
        encoding: 'o200k_base',
        measurements: [
          { sample_id: 'english', label: 'English Prose', script: 'Latin', description: '', encoding: 'o200k_base', char_count: 242, byte_count: 242, word_count: 37, token_count: 41, chars_per_token: 5.902, tokens_per_char: 0.1694, bytes_per_token: 5.902, tokens_per_word: 1.1, sample_text: 'English text' },
        ],
        chart_series: [{ sample_id: 'english', label: 'English Prose', characters: 242, utf8_bytes: 242, tokens: 41, chars_per_token: 5.902, tokens_per_char: 0.1694 }],
        encoding_matrix: [],
        explanation: 'Hindi uses more tokens per character than English.',
        sample_disclosure: 'Fixed versioned constants.',
        duration_ms: 5.0,
      },
      traces: [],
    });

    render(<DivergenceReportPanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Generate Divergence Report/i }));
    await waitFor(() => expect(screen.getByText(/Hindi uses more tokens per character/i)).toBeInTheDocument());
    expect(screen.getByTestId('bar-chart')).toBeInTheDocument();
  });

  it('sends raw float input to backend without silent Math.trunc coercion and shows errors for Tasks 2-5', async () => {
    const user = userEvent.setup();
    const costSpy = vi.spyOn(api, 'runCostEstimate').mockRejectedValueOnce(
      new ApiClientError(422, {
        error: { code: 'request_validation_failed', category: 'validation', message: 'Input must be integer', retryable: false, details: {} },
        run_id: null,
      }),
    );

    const { unmount } = render(<CostEstimatePanel meta={meta} onRunComplete={vi.fn()} />);
    const inputs = screen.getAllByRole('spinbutton');
    await user.clear(inputs[0]);
    await user.type(inputs[0], '10.5');
    await user.click(screen.getByRole('button', { name: /Estimate Cost/i }));
    await waitFor(() => expect(screen.getByText(/Input must be integer/i)).toBeInTheDocument());
    expect(costSpy).toHaveBeenCalledWith(expect.objectContaining({ input_tokens: 10.5 }));
    unmount();

    vi.spyOn(api, 'runSafeTruncate').mockRejectedValueOnce(new Error('network error'));
    const { unmount: u2 } = render(<SafeTruncatePanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Run Safe Truncate/i }));
    await waitFor(() => expect(screen.getByText(/Unexpected error calling backend/i)).toBeInTheDocument());
    u2();

    vi.spyOn(api, 'runChunkText').mockRejectedValueOnce(new Error('chunk fail'));
    const { unmount: u3 } = render(<ChunkTextPanel meta={meta} onRunComplete={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: /Run Chunking Verification/i }));
    await waitFor(() => expect(screen.getByText(/Unexpected error calling backend/i)).toBeInTheDocument());
    u3();

    vi.spyOn(api, 'runDivergenceReport').mockRejectedValueOnce(new Error('div fail'));
    render(<DivergenceReportPanel meta={meta} onRunComplete={vi.fn()} />);
    await user.selectOptions(screen.getByRole('combobox'), 'cl100k_base');
    await user.click(screen.getByRole('button', { name: /Generate Divergence Report/i }));
    await waitFor(() => expect(screen.getByText(/Unexpected error calling backend/i)).toBeInTheDocument());
  });
});
