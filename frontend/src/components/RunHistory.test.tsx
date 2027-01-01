import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, ApiClientError } from '../api/client';
import { RunHistory } from './RunHistory';

describe('RunHistory', () => {
  it('loads, filters, inspects (including failed run), and deletes runs', async () => {
    const user = userEvent.setup();
    const listSpy = vi.spyOn(api, 'listRuns').mockResolvedValue({
      items: [
        {
          id: 'run-12345678-abcd',
          task_type: 'token_count',
          status: 'succeeded',
          started_at: '2027-01-01T00:00:00Z',
          finished_at: '2027-01-01T00:00:01Z',
          duration_ms: 12.4,
          input_summary: { char_count: 10 },
          implementation_version: '1.0.0',
          encoding_name: 'o200k_base',
          error_category: null,
          error_message: null,
          token_count: 3,
          character_count: 10,
          estimated_cost_usd: 0.000012,
        },
        {
          id: 'run-failed00-abcd',
          task_type: 'cost_estimate',
          status: 'failed',
          started_at: '2027-01-01T00:00:00Z',
          finished_at: '2027-01-01T00:00:01Z',
          duration_ms: null,
          input_summary: {},
          implementation_version: '1.0.0',
          encoding_name: null,
          error_category: 'validation',
          error_message: 'Unknown model',
          token_count: null,
          character_count: null,
          estimated_cost_usd: null,
        },
      ],
      total: 2,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(api, 'getRun').mockResolvedValueOnce({
      run: {
        id: 'run-failed00-abcd',
        task_type: 'cost_estimate',
        status: 'failed',
        started_at: '2027-01-01T00:00:00Z',
        finished_at: '2027-01-01T00:00:01Z',
        duration_ms: 1.0,
        input_summary: { model: 'bad' },
        implementation_version: '1.0.0',
        encoding_name: null,
        error_category: 'validation',
        error_message: 'Unknown model',
        token_count: null,
        character_count: null,
        estimated_cost_usd: null,
      },
      result_json: null,
      config_snapshot: {},
      traces: [],
    });
    const deleteSpy = vi.spyOn(api, 'deleteRun').mockResolvedValue({ deleted: true, run_id: 'run-failed00-abcd' });

    render(<RunHistory />);
    await waitFor(() => expect(screen.getByText(/run-1234…/)).toBeInTheDocument());
    expect(screen.getByText('validation')).toBeInTheDocument();

    // Filter controls
    const selects = screen.getAllByRole('combobox');
    await user.selectOptions(selects[0], 'cost_estimate');
    await user.selectOptions(selects[1], 'failed');
    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith({ task_type: 'cost_estimate', status: 'failed', limit: 50 }),
    );

    // Refresh button
    await user.click(screen.getByRole('button', { name: /Refresh/i }));

    // Inspect failed run
    const inspectButtons = screen.getAllByRole('button', { name: /Inspect/i });
    await user.click(inspectButtons[1]);
    await waitFor(() => expect(screen.getByText(/No result \(failed run\)/i)).toBeInTheDocument());

    // Delete inspected run clears inspection panel
    const deleteButtons = screen.getAllByRole('button').filter((b) => b.className.includes('btn-danger'));
    await user.click(deleteButtons[1]);
    await waitFor(() => expect(deleteSpy).toHaveBeenCalledWith('run-failed00-abcd'));
  });

  it('displays API error when loading, inspecting, or deleting fails', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'listRuns').mockRejectedValueOnce(
      new ApiClientError(500, {
        error: { code: 'db_error', category: 'internal', message: 'Database unavailable', retryable: false, details: {} },
        run_id: null,
      }),
    );

    render(<RunHistory />);
    await waitFor(() => expect(screen.getByText('Database unavailable')).toBeInTheDocument());

    vi.spyOn(api, 'listRuns').mockResolvedValueOnce({
      items: [
        {
          id: 'run-err-1',
          task_type: 'token_count',
          status: 'running',
          started_at: '2027-01-01T00:00:00Z',
          finished_at: null,
          duration_ms: null,
          input_summary: {},
          implementation_version: '1.0.0',
          encoding_name: 'o200k_base',
          error_category: null,
          error_message: null,
          token_count: null,
          character_count: null,
          estimated_cost_usd: null,
        },
      ],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(api, 'getRun').mockRejectedValueOnce(new Error('network fail'));
    vi.spyOn(api, 'deleteRun').mockRejectedValueOnce(new Error('delete fail'));

    await user.click(screen.getByRole('button', { name: /Refresh/i }));
    await waitFor(() => expect(screen.getByText(/run-err-/)).toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: /Inspect/i }));
    await waitFor(() => expect(screen.getByText('Failed to inspect run.')).toBeInTheDocument());

    const deleteBtn = screen.getAllByRole('button').find((b) => b.className.includes('btn-danger'))!;
    await user.click(deleteBtn);
    await waitFor(() => expect(screen.getByText('Failed to delete run.')).toBeInTheDocument());
  });
});
