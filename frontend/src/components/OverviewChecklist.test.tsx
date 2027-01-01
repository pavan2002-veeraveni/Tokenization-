import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { OverviewChecklist } from './OverviewChecklist';
import type { HealthResponse, MetaResponse, SubmissionStatusResponse } from '../types/api';

const mockHealth: HealthResponse = {
  status: 'ok',
  version: '1.0.0',
  environment: 'test',
  database: { connected: true, dialect: 'sqlite' },
  provider_configured: false,
  persist_raw_text: false,
};

const mockMeta: MetaResponse = {
  version: '1.0.0',
  provider_configured: false,
  persist_raw_text: false,
  encodings: [{ name: 'o200k_base', description: '200k', model_family: 'gpt-4o-mini' }],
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
    disclaimer: 'Fixture rates only.',
    models: {},
  },
  tasks: [],
};

const mockSubmission: SubmissionStatusResponse = {
  completed_items: 7,
  total_items: 7,
  checklist: [{ id: 'tests', label: 'Automated test suite', ok: true, detail: 'backend/tests/' }],
  tasks: [
    {
      task_type: 'token_count',
      succeeded_runs: 2,
      failed_runs: 1,
      latest_run_id: 'r1',
      latest_status: 'succeeded',
      latest_at: '2027-01-01T00:00:00Z',
    },
  ],
  trace_files: ['01_token_count.json'],
};

describe('OverviewChecklist', () => {
  it('renders offline state safely when backend data is unavailable', () => {
    render(
      <OverviewChecklist
        health={null}
        meta={null}
        submission={null}
        onRefresh={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    expect(screen.getByText('Offline')).toBeInTheDocument();
    expect(screen.getByText(/Unable to load submission status/i)).toBeInTheDocument();
    expect(screen.getByText(/Metadata unavailable/i)).toBeInTheDocument();
  });

  it('renders connected KPIs, checklist, task matrix, guardrails, and callbacks', async () => {
    const user = userEvent.setup();
    const onRefresh = vi.fn();
    const onNavigate = vi.fn();
    render(
      <OverviewChecklist
        health={mockHealth}
        meta={mockMeta}
        submission={mockSubmission}
        onRefresh={onRefresh}
        onNavigate={onNavigate}
      />,
    );

    expect(screen.getByText('Connected')).toBeInTheDocument();
    expect(screen.getByText('7/7')).toBeInTheDocument();
    expect(screen.getByText('Automated test suite')).toBeInTheDocument();
    expect(screen.getByText('01_token_count.json')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Refresh Status/i }));
    expect(onRefresh).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: /Task 1 — Token Counts/i }));
    expect(onNavigate).toHaveBeenCalledWith('token_count');
  });
});
