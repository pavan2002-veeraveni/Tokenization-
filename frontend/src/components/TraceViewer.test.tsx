import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { TraceViewer } from './TraceViewer';

describe('TraceViewer', () => {
  it('renders empty state when there are no trace events', () => {
    render(<TraceViewer traces={[]} />);
    expect(screen.getByText(/No trace events recorded yet/i)).toBeInTheDocument();
  });

  it('renders ok, warn, and fail trace events with metadata badges', () => {
    render(
      <TraceViewer
        runId="run-abc-123"
        traces={[
          {
            sequence: 1,
            timestamp: '2027-01-01T00:00:00Z',
            event_type: 'local_token_count',
            component: 'services.token_count',
            duration_ms: 1.25,
            retry_count: 0,
            timeout_ms: null,
            budget_metadata: { within_budget: true },
            details: { token_count: 8 },
          },
          {
            sequence: 2,
            timestamp: '2027-01-01T00:00:01Z',
            event_type: 'provider_retry_scheduled',
            component: 'providers.openai_adapter',
            duration_ms: null,
            retry_count: 1,
            timeout_ms: 500,
            budget_metadata: {},
            details: { backoff_seconds: 0.1 },
          },
          {
            sequence: 3,
            timestamp: '2027-01-01T00:00:02Z',
            event_type: 'provider_response_quarantined',
            component: 'providers.openai_adapter',
            duration_ms: 2.5,
            retry_count: 0,
            timeout_ms: 500,
            budget_metadata: {},
            details: { reason: 'bad_sum' },
          },
        ]}
      />,
    );

    expect(screen.getByText(/run-abc-123/)).toBeInTheDocument();
    expect(screen.getByText('local_token_count')).toBeInTheDocument();
    expect(screen.getByText('provider_retry_scheduled')).toBeInTheDocument();
    expect(screen.getByText('provider_response_quarantined')).toBeInTheDocument();
    expect(screen.getByText(/retries: 1/i)).toBeInTheDocument();
    expect(screen.getAllByText(/timeout: 500 ms/i)).toHaveLength(2);
    expect(screen.getByText('Budget Metadata')).toBeInTheDocument();
    expect(screen.getAllByText('Sanitized Details')).toHaveLength(3);
  });
});
