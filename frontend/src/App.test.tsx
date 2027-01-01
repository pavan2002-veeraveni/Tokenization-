import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api } from './api/client';
import { App } from './App';

describe('App', () => {
  it('loads system status and navigates across all 7 dashboard tabs', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'health').mockResolvedValue({
      status: 'ok',
      version: '1.0.0',
      environment: 'test',
      database: { connected: true, dialect: 'sqlite' },
      provider_configured: false,
      persist_raw_text: false,
    });
    vi.spyOn(api, 'meta').mockResolvedValue({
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
      pricing: { schema_version: '1.0.0', table_version: '2026-fixture-v1', currency: 'USD', unit: 'per_1m_tokens', disclaimer: 'Fixture.', models: {} },
      tasks: [],
    });
    vi.spyOn(api, 'submissionStatus').mockResolvedValue({
      completed_items: 7,
      total_items: 7,
      checklist: [],
      tasks: [],
      trace_files: [],
    });
    vi.spyOn(api, 'listRuns').mockResolvedValue({ items: [], total: 0, limit: 50, offset: 0 });

    render(<App />);
    await waitFor(() => expect(screen.getByText('API: v1.0.0')).toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: /Refresh Status/i }));
    await user.click(screen.getByRole('button', { name: /1\. Token Counts/i }));
    expect(screen.getByRole('heading', { name: /Task 1 — Token Counts/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /2\. Cost Estimate/i }));
    expect(screen.getByRole('heading', { name: /Task 2 — Cost Estimate/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /3\. Safe Truncation/i }));
    expect(screen.getByRole('heading', { name: /Task 3 — Safe Truncation/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /4\. Overlapping Chunks/i }));
    expect(screen.getByRole('heading', { name: /Task 4 — Overlapping Chunks/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /5\. Divergence Report/i }));
    expect(screen.getByRole('heading', { name: /Task 5 — Divergence Report/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Run History & Traces/i }));
    await waitFor(() => expect(screen.getByText(/No matching runs found/i)).toBeInTheDocument());
  });

  it('shows unreachable API footer when backend fails', async () => {
    vi.spyOn(api, 'health').mockRejectedValueOnce(new Error('network down'));
    vi.spyOn(api, 'meta').mockRejectedValueOnce(new Error('network down'));
    vi.spyOn(api, 'submissionStatus').mockRejectedValueOnce(new Error('network down'));

    render(<App />);
    await waitFor(() => expect(screen.getByText('API: unreachable')).toBeInTheDocument());
  });
});
