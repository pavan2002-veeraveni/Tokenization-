import type { TraceEventItem } from '../types/api';

interface TraceViewerProps {
  traces: TraceEventItem[];
  runId?: string | null;
}

function getTone(eventType: string): 'ok' | 'warn' | 'fail' {
  if (eventType.includes('fail') || eventType.includes('quarantin') || eventType.includes('reject')) {
    return 'fail';
  }
  if (eventType.includes('retry') || eventType.includes('timeout') || eventType.includes('transient')) {
    return 'warn';
  }
  return 'ok';
}

export function TraceViewer({ traces, runId }: TraceViewerProps) {
  if (!traces.length) {
    return <div className="empty-state">No trace events recorded yet. Run a task to inspect its sanitized structured trace.</div>;
  }

  return (
    <div>
      {runId && (
        <div style={{ marginBottom: 10, fontSize: 12, color: 'var(--text-soft)' }}>
          Run ID: <span className="mono">{runId}</span>
        </div>
      )}
      <div className="trace-list">
        {traces.map((ev) => {
          const tone = getTone(ev.event_type);
          return (
            <div key={ev.sequence} className={`trace-item ${tone === 'warn' ? 'warn' : tone === 'fail' ? 'fail' : ''}`}>
              <div className="trace-head">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <span className="badge mono">#{ev.sequence}</span>
                  <strong className="mono" style={{ fontSize: 12.5 }}>
                    {ev.event_type}
                  </strong>
                  <span className="badge indigo">{ev.component}</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  {ev.duration_ms !== null && <span className="badge mono">{ev.duration_ms.toFixed(2)} ms</span>}
                  {ev.retry_count > 0 && <span className="badge warn">retries: {ev.retry_count}</span>}
                  {ev.timeout_ms !== null && <span className="badge">timeout: {ev.timeout_ms} ms</span>}
                  <span style={{ fontSize: 11, color: 'var(--text-soft)' }} className="mono">
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </span>
                </div>
              </div>
              {(Object.keys(ev.budget_metadata || {}).length > 0 || Object.keys(ev.details || {}).length > 0) && (
                <div className="grid-2" style={{ marginTop: 8, gap: 8 }}>
                  {Object.keys(ev.budget_metadata || {}).length > 0 && (
                    <div>
                      <div className="kpi-label" style={{ marginBottom: 3 }}>
                        Budget Metadata
                      </div>
                      <pre className="code-block">{JSON.stringify(ev.budget_metadata, null, 2)}</pre>
                    </div>
                  )}
                  {Object.keys(ev.details || {}).length > 0 && (
                    <div>
                      <div className="kpi-label" style={{ marginBottom: 3 }}>
                        Sanitized Details
                      </div>
                      <pre className="code-block">{JSON.stringify(ev.details, null, 2)}</pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
